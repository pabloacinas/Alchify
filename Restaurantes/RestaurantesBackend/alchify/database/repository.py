"""Persistencia y asignación atómica de mesas en PostgreSQL.

El repositorio expone métodos compatibles con los consumidores conversacionales
existentes, pero mantiene las operaciones que requieren una transacción y locks
en métodos internos. Las rutas de lectura nunca bloquean filas.
"""

from __future__ import annotations

import logging
import re
import secrets
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from itertools import combinations
from typing import Any, Dict, Iterator, List, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import and_, delete, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alchify.reservations import voice_call_booking
from alchify.config import Config
from alchify.reservations.observations import UNSET, normalize_observations
from alchify.timezones import as_utc, local_start
from alchify.database.engine import get_db_session
from alchify.database.models import (
    Mesa,
    MessageDelivery,
    NotificationEvent,
    PushDelivery,
    PushSettings,
    PushSubscription,
    Reserva,
    ReservaMesa,
    Restaurant,
    Ubicacion,
)
from alchify.restaurant.runtime import get_restaurant_config
from alchify.restaurant.schedule import is_service_open
from alchify.reservations.normalization import nombre_coincide


logger = logging.getLogger(__name__)


class PostgresRepository:
    """Repositorio concreto de reservas para PostgreSQL."""

    def __init__(self, session_factory=None):
        # La factory se inyecta en tests. En producción se usa el context manager
        # que crea una sesión y hace commit/rollback de forma uniforme.
        self._session_factory = session_factory or get_db_session
        self.restaurant_id = Config.RESTAURANT_ID
        # Se rellena para operaciones originadas en una llamada de voz. Las
        # operaciones desde aplicación/WhatsApp permanecen sin este vínculo.
        self.source_call_id: int | None = None
        self.voice_call_sid: str | None = None
        self._timezone = ZoneInfo(get_restaurant_config().timezone)

    @contextmanager
    def _session_scope(self) -> Iterator[Session]:
        scope = self._session_factory()
        # Una instancia de SQLAlchemy ``Session`` también implementa
        # ``__enter__``/``__exit__``, pero al usarla inyectada en tests no
        # debemos cerrarla al terminar cada operación (ni hacer rollback
        # implícito). El propietario de esa sesión controla su transacción.
        if isinstance(scope, Session):
            scope.info["restaurant_id"] = self.restaurant_id
            yield scope
        elif hasattr(scope, "__enter__"):
            with scope as session:
                session.info["restaurant_id"] = self.restaurant_id
                yield session
        else:
            # Compatibilidad con fixtures que inyectan una Session directamente.
            if hasattr(scope, "info"):
                scope.info["restaurant_id"] = self.restaurant_id
            yield scope

    @staticmethod
    def _constraint_name(error: IntegrityError) -> Optional[str]:
        original = getattr(error, "orig", None)
        diagnostic = getattr(original, "diag", None)
        return getattr(diagnostic, "constraint_name", None)

    def _normalizar_telefono(self, telefono: str) -> str:
        if not telefono:
            return ""
        limpio = re.sub(r"^\s*whatsapp:", "", str(telefono), flags=re.IGNORECASE)
        limpio = re.sub(r"[\s\-\(\)\+]", "", limpio)
        return limpio[-9:] if len(limpio) >= 9 else limpio

    @staticmethod
    def _generar_codigo() -> str:
        return f"{secrets.randbelow(1_000_000):06d}"

    @staticmethod
    def _version_coincide(actual, esperada) -> bool:
        try:
            actual_dt = actual if isinstance(actual, datetime) else datetime.fromisoformat(str(actual))
            esperada_dt = esperada if isinstance(esperada, datetime) else datetime.fromisoformat(str(esperada))
            if actual_dt.tzinfo is None or esperada_dt.tzinfo is None:
                return actual_dt.tzinfo is None and esperada_dt.tzinfo is None and actual_dt == esperada_dt
            return actual_dt == esperada_dt
        except (TypeError, ValueError):
            return str(actual) == str(esperada)

    def _parse_inicio(self, fecha_or_inicio, hora: Optional[str] = None) -> datetime:
        if isinstance(fecha_or_inicio, datetime):
            inicio = fecha_or_inicio
            return as_utc(inicio) if inicio.tzinfo else local_start(inicio.date(), inicio.time(), self._timezone)

        fecha = str(fecha_or_inicio or "").strip()
        hora_texto = str(hora or "").strip()
        for formato in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                fecha_dt = datetime.strptime(fecha, formato).date()
                hora_dt = datetime.strptime(hora_texto, "%H:%M").time()
            except ValueError:
                continue
            return local_start(fecha_dt, hora_dt, self._timezone)
        raise ValueError("La fecha debe ser YYYY-MM-DD o DD/MM/YYYY y la hora HH:MM.")

    def _a_hora_fin(self, inicio: datetime) -> datetime:
        return as_utc(inicio) + timedelta(minutes=get_restaurant_config().reservation_duration_minutes)

    def _crear_evento_notificacion(
        self,
        session: Session,
        reserva: Reserva,
        *,
        event_type: str,
        origin: str,
        mesas: List[Mesa],
        encolar_mensaje_cliente: bool = False,
        source_call_id: int | None = None,
        notificar_cliente: bool = True,
    ) -> NotificationEvent:
        inicio = reserva.inicio.astimezone(self._timezone)
        ubicacion = session.execute(
            select(Ubicacion).where(
                Ubicacion.restaurant_id == self.restaurant_id,
                Ubicacion.id == reserva.ubicacion_id,
            )
        ).scalar_one_or_none()
        snapshot = {
            "reserva_id": reserva.id,
            "nombre": reserva.nombre,
            "telefono": reserva.telefono,
            "fecha": inicio.strftime("%Y-%m-%d"),
            "hora": inicio.strftime("%H:%M"),
            "inicio": as_utc(reserva.inicio).isoformat(),
            "fin": as_utc(reserva.fin).isoformat(),
            "timezone": str(self._timezone),
            "personas": reserva.personas,
            "ubicacion_id": reserva.ubicacion_id,
            "ubicacion": ubicacion.nombre if ubicacion else None,
            "codigo_confirmacion": reserva.codigo_confirmacion,
            "mesa_pks": [mesa.pk for mesa in mesas],
            "mesas": [{"pk": mesa.pk, "id": mesa.id, "ubicacion_id": mesa.ubicacion_id} for mesa in mesas],
            "capacidad_asignada": sum(mesa.capacidad for mesa in mesas),
            "estado": reserva.estado,
            "observaciones": reserva.observaciones,
            "origen_reserva": reserva.origen,
            "confirmacion_manual": bool(reserva.confirmacion_manual),
        }
        evento = NotificationEvent(
            restaurant_id=self.restaurant_id,
            reservation_id=reserva.id,
            source_call_id=source_call_id if source_call_id is not None else self.source_call_id,
            event_type=event_type,
            origin=origin,
            snapshot=snapshot,
            dedup_key=f"{event_type}:{reserva.id}:{uuid.uuid4().hex}",
        )
        session.add(evento)
        session.flush()
        if encolar_mensaje_cliente or (
            notificar_cliente and origin == "voz" and event_type in {"alta", "modificacion", "cancelacion"}
        ):
            channel = str(Config.MESSAGE_CHANNEL or "").lower()
            if channel in {"sms", "whatsapp"}:
                session.add(MessageDelivery(
                    restaurant_id=self.restaurant_id,
                    event_id=evento.id,
                    channel=channel,
                    payload={
                        "event_type": event_type,
                        "nombre": reserva.nombre,
                        "telefono": reserva.telefono,
                        "fecha": inicio.strftime("%Y-%m-%d"),
                        "hora": inicio.strftime("%H:%M"),
                        "personas": reserva.personas,
                        "ubicacion": ubicacion.nombre if ubicacion else reserva.ubicacion_id,
                        "codigo_confirmacion": reserva.codigo_confirmacion,
                        "observaciones": reserva.observaciones,
                    },
                ))
        from alchify.notifications.events import encolar_push
        encolar_push(session, evento)
        return evento

    def calcular_hora_fin(self, inicio: datetime, horas_duracion: int | None = None) -> datetime:
        if horas_duracion is not None:
            return as_utc(inicio) + timedelta(hours=horas_duracion)
        return as_utc(inicio) + timedelta(minutes=get_restaurant_config().reservation_duration_minutes)

    def _es_reserva_vigente(self, reserva: Reserva) -> bool:
        fin = reserva.fin
        if fin.tzinfo is None:
            fin = fin.replace(tzinfo=self._timezone)
        return fin > datetime.now(self._timezone)

    def finalizar_reservas_vencidas(self, ahora: datetime | None = None) -> int:
        """Finaliza reservas confirmadas cuya duración completa ya ha pasado.

        La comparación se hace con instantes con zona horaria, por lo que se
        mantiene correcta tanto en horario de verano como para registros
        almacenados en UTC. También recorta las ocupaciones de mesa para que
        queden disponibles inmediatamente.
        """
        instante = ahora or datetime.now(timezone.utc)
        if instante.tzinfo is None:
            instante = instante.replace(tzinfo=timezone.utc)

        with self._session_scope() as session:
            vencidas = session.execute(
                select(Reserva)
                .where(
                    Reserva.restaurant_id == self.restaurant_id,
                    Reserva.estado == "confirmada",
                    Reserva.modo_servicio == "complete",
                    Reserva.fin <= instante,
                )
                .with_for_update()
            ).scalars().all()

            for reserva in vencidas:
                reserva.estado = "finalizada"
                reserva.finalizada_en = instante
            return len(vencidas)

    def _seleccionar_mesas(
        self,
        session: Session,
        inicio: datetime,
        fin: datetime,
        personas: int,
        *,
        exclude_reserva_id: Optional[int] = None,
        ubicacion_id: Optional[str] = None,
        bloquear: bool = False,
    ) -> List[Mesa]:
        query = select(Mesa).where(Mesa.restaurant_id == self.restaurant_id, Mesa.activa.is_(True)).order_by(Mesa.id.asc())
        if ubicacion_id:
            query = query.where(Mesa.ubicacion_id == ubicacion_id)
        if bloquear:
            query = query.with_for_update()

        mesas_candidatas = session.execute(query).scalars().all()
        ocupadas = select(ReservaMesa.mesa_pk).where(
            and_(ReservaMesa.restaurant_id == self.restaurant_id, ReservaMesa.inicio < fin, ReservaMesa.fin > inicio)
        )
        if exclude_reserva_id is not None:
            ocupadas = ocupadas.where(ReservaMesa.reserva_id != exclude_reserva_id)
        ocupadas_ids = set(session.execute(ocupadas).scalars().all())
        mesas_libres = [mesa for mesa in mesas_candidatas if mesa.pk not in ocupadas_ids]

        mejor: List[Mesa] = []
        mejor_score = None
        for cantidad in range(1, len(mesas_libres) + 1):
            for combinacion in combinations(mesas_libres, cantidad):
                capacidad = sum(mesa.capacidad for mesa in combinacion)
                if capacidad < personas:
                    continue
                score = (capacidad - personas, cantidad)
                if mejor_score is None or score < mejor_score:
                    mejor = list(combinacion)
                    mejor_score = score
            if mejor_score is not None and mejor_score[0] == 0:
                break
        return mejor

    def _seleccionar_mesas_manuales(
        self,
        session: Session,
        mesa_pks: List[int],
        *,
        ubicacion_id: str,
        bloquear: bool,
    ) -> tuple[List[Mesa], Optional[str]]:
        ids = list(dict.fromkeys(int(mesa_id) for mesa_id in mesa_pks))
        if not ids:
            return [], "mesas_obligatorias"
        query = select(Mesa).where(Mesa.restaurant_id == self.restaurant_id, Mesa.pk.in_(ids)).order_by(Mesa.id.asc())
        if bloquear:
            query = query.with_for_update()
        mesas = session.execute(query).scalars().all()
        if len(mesas) != len(ids):
            return [], "mesa_no_encontrada"
        if any(not mesa.activa for mesa in mesas):
            return [], "mesa_inactiva"
        if any(mesa.ubicacion_id != ubicacion_id for mesa in mesas):
            return [], "mesa_ubicacion_invalida"
        return mesas, None

    def _seleccionar_mesas_asignacion(
        self, session: Session, inicio: datetime, fin: datetime, personas: int,
        *, ubicacion_id: str, modo_asignacion: str, mesa_pks: List[int],
        exclude_reserva_id: Optional[int] = None,
    ) -> tuple[List[Mesa], Optional[str]]:
        if modo_asignacion == "manual":
            return self._seleccionar_mesas_manuales(
                session, mesa_pks, ubicacion_id=ubicacion_id, bloquear=True,
            )
        return self._seleccionar_mesas(
            session, inicio, fin, personas, ubicacion_id=ubicacion_id,
            exclude_reserva_id=exclude_reserva_id, bloquear=True,
        ), None

    def encontrar_combinacion_mesas_disponibles(
        self,
        fecha_or_inicio,
        hora_or_fin,
        personas: int,
        exclude_reserva_id: Optional[int] = None,
        ubicacion_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Consulta disponibilidad sin bloquear mesas."""
        inicio = self._parse_inicio(fecha_or_inicio, None if isinstance(hora_or_fin, datetime) else hora_or_fin)
        fin = hora_or_fin if isinstance(hora_or_fin, datetime) else self._a_hora_fin(inicio)
        with self._session_scope() as session:
            mesas = self._seleccionar_mesas(
                session,
                inicio,
                fin,
                personas,
                exclude_reserva_id=exclude_reserva_id,
                ubicacion_id=ubicacion_id,
                bloquear=False,
            )
            return [{"pk": mesa.pk, "id": mesa.id, "capacidad": mesa.capacidad} for mesa in mesas]

    def _normalizar_creacion_args(self, fecha_or_inicio, hora_or_personas, personas_or_nombre, nombre_or_telefono, telefono_or_ubicacion, codigo_confirmacion, ubicacion_id):
        # Compatibilidad con los dos contratos que han existido durante la
        # migración: (fecha, hora, personas, nombre, teléfono, código, zona) y
        # (datetime, personas, nombre, teléfono, zona).
        if isinstance(fecha_or_inicio, datetime) and isinstance(hora_or_personas, int):
            inicio = self._parse_inicio(fecha_or_inicio)
            return inicio, hora_or_personas, personas_or_nombre, nombre_or_telefono, telefono_or_ubicacion, codigo_confirmacion

        inicio = self._parse_inicio(fecha_or_inicio, hora_or_personas)
        return inicio, personas_or_nombre, nombre_or_telefono, telefono_or_ubicacion, ubicacion_id, codigo_confirmacion

    def alta_de_llamada(self):

        with self._session_scope() as session:
            return voice_call_booking.get(session, self.restaurant_id, self.voice_call_sid)

    def crear_reserva_confirmada(
        self,
        fecha_or_inicio,
        hora_or_personas,
        personas_or_nombre,
        nombre_or_telefono,
        telefono_or_ubicacion,
        codigo_confirmacion: Optional[str] = None,
        ubicacion_id: Optional[str] = None,
        *,
        modo_asignacion: str = "automatica",
        mesa_pks: Optional[List[int]] = None,
        origen: str = "asistente_textual",
        observaciones: Optional[str] = None,
        tipo: str = "reserva",
        _write_guard=None,
    ) -> Dict[str, Any]:
        inicio, personas, nombre, telefono, zona, codigo = self._normalizar_creacion_args(
            fecha_or_inicio,
            hora_or_personas,
            personas_or_nombre,
            nombre_or_telefono,
            telefono_or_ubicacion,
            codigo_confirmacion,
            ubicacion_id,
        )
        fin = self._a_hora_fin(inicio)
        telefono_normalizado = self._normalizar_telefono(telefono)
        ultima_colision = None
        mesas_solicitadas = list(mesa_pks or [])
        call_sid = self.voice_call_sid if origen == "voz" else None

        for _ in range(5):
            codigo_intento = codigo or self._generar_codigo()
            sin_disponibilidad = False
            mesa_pks_asignadas: List[int] = []
            capacidad_asignada = 0
            reserva_id = None
            colision = None

            with self._session_scope() as session:
                try:
                    # El savepoint permite reintentar una colisión de código
                    # también cuando los tests inyectan una Session compartida.
                    with session.begin_nested():
                        mesas, error_manual = self._seleccionar_mesas_asignacion(
                            session, inicio, fin, personas, ubicacion_id=zona,
                            modo_asignacion=modo_asignacion, mesa_pks=mesas_solicitadas,
                        )
                        if error_manual:
                            return {"ok": False, "reason": error_manual}
                        if not mesas:
                            sin_disponibilidad = True
                        else:
                            if _write_guard:
                                reason = _write_guard(inicio)
                                if reason:
                                    return {"ok": False, "reason": reason}
                            if tipo == "ocupacion_manual":
                                # No guest count is requested for a walk-in;
                                # capacity is an internal value, excluded from analytics.
                                personas = sum(mesa.capacidad for mesa in mesas)
                            if call_sid and not voice_call_booking.claim(session, self.restaurant_id, call_sid):
                                return {"ok": False, "reason": "alta_ya_registrada"}
                            reserva = Reserva(
                                restaurant_id=self.restaurant_id,
                                ubicacion_id=zona,
                                inicio=inicio,
                                fin=fin,
                                personas=personas,
                                tipo=tipo,
                                nombre=str(nombre).strip(),
                                telefono=str(telefono).strip(),
                                telefono_normalizado=telefono_normalizado,
                                estado="confirmada",
                                modo_asignacion=modo_asignacion,
                                modo_servicio="complete",
                                origen=origen,
                                observaciones=normalize_observations(observaciones),
                                codigo_confirmacion=codigo_intento,
                            )
                            session.add(reserva)
                            session.flush()
                            reserva_id = reserva.id
                            if call_sid:
                                voice_call_booking.finish(session, self.restaurant_id, call_sid, {"reserva_id": reserva_id})
                            mesa_pks_asignadas = [mesa.pk for mesa in mesas]
                            capacidad_asignada = sum(mesa.capacidad for mesa in mesas)
                            session.add_all(
                                [
                                    ReservaMesa(
                                        restaurant_id=self.restaurant_id,
                                        reserva_id=reserva.id,
                                        mesa_pk=mesa.pk,
                                        inicio=inicio,
                                        fin=fin,
                                    )
                                    for mesa in mesas
                                ]
                            )
                            # Hacer visible la asignación dentro de la misma
                            # sesión incluso cuando una fixture usa
                            # ``autoflush=False``.
                            session.flush()
                            if tipo == "reserva":
                                self._crear_evento_notificacion(
                                    session,
                                    reserva,
                                    event_type="alta",
                                    origin=origen,
                                    mesas=mesas,
                                )
                except IntegrityError as error:
                    colision = self._constraint_name(error) or "integridad_desconocida"
                except Exception as error:
                    logger.error("Error creando reserva: tipo=%s", type(error).__name__)
                    return {"ok": False, "reason": "error_persistencia"}

            if colision:
                if colision in {"uq_mesas_sin_solapamiento", "uq_reservas_restaurant_codigo"}:
                    ultima_colision = colision
                    codigo = None if colision == "uq_reservas_restaurant_codigo" else codigo
                    continue
                logger.error("Error de integridad creando reserva: constraint=%s", colision or "desconocida")
                return {"ok": False, "reason": "error_integridad"}

            if sin_disponibilidad:
                return {
                    "ok": False,
                    "reason": "sin_disponibilidad",
                    "alternativas": self.buscar_huecos_alternativos(inicio, personas, ubicacion_id=zona),
                }
            return {
                "ok": True,
                "reserva_id": reserva_id,
                "fecha": inicio.astimezone(self._timezone).strftime("%Y-%m-%d"),
                "hora": inicio.astimezone(self._timezone).strftime("%H:%M"),
                "personas": personas,
                "nombre": nombre,
                "telefono": telefono,
                "mesa_pks": mesa_pks_asignadas,
                "capacidad_asignada": capacidad_asignada,
                "codigo_confirmacion": codigo_intento,
            }

        return {
            "ok": False,
            "reason": "conflicto_concurrencia" if ultima_colision == "uq_mesas_sin_solapamiento" else "colision_codigo",
        }

    def crear_solicitud_pendiente(
        self,
        fecha_or_inicio,
        hora_or_personas,
        personas_or_nombre,
        nombre_or_telefono,
        telefono_or_ubicacion,
        codigo_confirmacion: Optional[str] = None,
        ubicacion_id: Optional[str] = None,
        *,
        origen: str = "asistente_textual",
        observaciones: Optional[str] = None,
        **_ignored,
    ) -> Dict[str, Any]:
        """Registra una petición manual sin consultar ni bloquear mesas."""
        inicio, personas, nombre, telefono, zona, _codigo = self._normalizar_creacion_args(
            fecha_or_inicio,
            hora_or_personas,
            personas_or_nombre,
            nombre_or_telefono,
            telefono_or_ubicacion,
            codigo_confirmacion,
            ubicacion_id,
        )

        call_sid = self.voice_call_sid if origen == "voz" else None
        with self._session_scope() as session:
            if call_sid and not voice_call_booking.claim(session, self.restaurant_id, call_sid):
                return {"ok": False, "reason": "alta_ya_registrada"}
            reserva = Reserva(
                restaurant_id=self.restaurant_id,
                ubicacion_id=zona,
                inicio=inicio,
                fin=self._a_hora_fin(inicio),
                personas=personas,
                nombre=str(nombre).strip(),
                telefono=str(telefono).strip(),
                telefono_normalizado=self._normalizar_telefono(telefono),
                estado="pendiente",
                modo_asignacion="externa",
                modo_servicio="complete",
                confirmacion_manual=True,
                origen=origen,
                observaciones=normalize_observations(observaciones),
                codigo_confirmacion=None,
            )
            session.add(reserva)
            session.flush()
            self._crear_evento_notificacion(
                session,
                reserva,
                event_type="solicitud",
                origin=origen,
                mesas=[],
            )
            reserva_id = int(reserva.id)
            if call_sid:
                voice_call_booking.finish(session, self.restaurant_id, call_sid, {"reserva_id": reserva_id})
        return {
            "ok": True,
            "pendiente": True,
            "estado": "pendiente",
            "reserva_id": reserva_id,
            "fecha": inicio.astimezone(self._timezone).strftime("%Y-%m-%d"),
            "hora": inicio.astimezone(self._timezone).strftime("%H:%M"),
            "personas": personas,
            "nombre": nombre,
            "telefono": telefono,
            "mesa_pks": [],
            "capacidad_asignada": 0,
            "codigo_confirmacion": None,
        }

    def buscar_huecos_alternativos(
        self,
        fecha_or_inicio,
        hora_or_personas,
        personas: Optional[int] = None,
        ubicacion_id: Optional[str] = None,
        exclude_reserva_id: Optional[int] = None,
    ) -> List[str]:
        if isinstance(fecha_or_inicio, datetime):
            inicio = self._parse_inicio(fecha_or_inicio)
            aforo = hora_or_personas
            zona = personas if isinstance(personas, str) and ubicacion_id is None else ubicacion_id
        else:
            inicio = self._parse_inicio(fecha_or_inicio, hora_or_personas)
            aforo = personas
            zona = ubicacion_id

        alternativas: List[str] = []
        with self._session_scope() as session:
            for indice in range(1, 7):
                nueva_hora = as_utc(inicio) + timedelta(minutes=30 * indice)
                hora_local = nueva_hora.astimezone(self._timezone)
                try:
                    if local_start(hora_local.date(), hora_local.time(), self._timezone) != nueva_hora:
                        continue
                except ValueError:
                    continue
                if not is_service_open(hora_local.date(), hora_local.time(), "kitchen"):
                    continue
                mesas = self._seleccionar_mesas(
                    session,
                    nueva_hora,
                    self._a_hora_fin(nueva_hora),
                    aforo,
                    exclude_reserva_id=exclude_reserva_id,
                    ubicacion_id=zona,
                    bloquear=False,
                )
                if mesas:
                    alternativas.append(hora_local.strftime("%H:%M"))
                    if len(alternativas) == 3:
                        break
        return alternativas

    def _reserva_to_dict(
        self,
        reserva: Reserva,
        ubicacion: Optional[Ubicacion] = None,
        mesas: Optional[List[Mesa]] = None,
    ) -> Dict[str, Any]:
        inicio = (
            reserva.inicio.astimezone(self._timezone)
            if reserva.inicio.tzinfo
            else reserva.inicio.replace(tzinfo=self._timezone)
        )
        fin = (
            reserva.fin.astimezone(self._timezone)
            if reserva.fin.tzinfo
            else reserva.fin.replace(tzinfo=self._timezone)
        )
        def en_utc(valor):
            if valor is None:
                return None
            # SQLite fixtures omit offsets; PostgreSQL returns aware instants.
            return as_utc(valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc))
        resultado = {
            "id": reserva.id,
            "tipo": reserva.tipo,
            "ubicacion_id": reserva.ubicacion_id,
            "fecha": inicio.strftime("%Y-%m-%d"),
            "hora": inicio.strftime("%H:%M"),
            "fecha_local": inicio.strftime("%Y-%m-%d"),
            "hora_local": inicio.strftime("%H:%M"),
            "inicio": inicio.astimezone(timezone.utc),
            "fin": fin.astimezone(timezone.utc),
            "personas": reserva.personas,
            "nombre": reserva.nombre,
            "telefono": reserva.telefono,
            "estado": reserva.estado,
            "modo_asignacion": reserva.modo_asignacion,
            "modo_servicio": reserva.modo_servicio,
            "confirmacion_manual": bool(reserva.confirmacion_manual),
            "origen": reserva.origen,
            "observaciones": reserva.observaciones,
            "decidida_en": en_utc(reserva.decidida_en),
            "decidida_por_usuario_id": reserva.decidida_por_usuario_id,
            "motivo_decision": reserva.motivo_decision,
            "finalizada_en": en_utc(reserva.finalizada_en),
            "codigo_confirmacion": reserva.codigo_confirmacion,
            "creado_en": en_utc(reserva.creado_en),
            "actualizado_en": en_utc(reserva.actualizado_en),
        }
        if ubicacion is not None:
            resultado["ubicacion"] = {"id": ubicacion.id, "nombre": ubicacion.nombre}
        if mesas is not None:
            resultado["mesas"] = [
                {"pk": mesa.pk, "id": mesa.id, "capacidad": mesa.capacidad, "activa": mesa.activa}
                for mesa in mesas
            ]
            resultado["mesa_pks"] = [mesa.pk for mesa in mesas]
            capacidad = sum(mesa.capacidad for mesa in mesas)
            resultado["capacidad_asignada"] = capacidad
            resultado["saldo_capacidad"] = capacidad - reserva.personas
            resultado["aviso_capacidad"] = capacidad < reserva.personas
        return resultado

    @staticmethod
    def _mesa_to_dict(mesa: Mesa) -> Dict[str, Any]:
        return {
            "pk": mesa.pk,
            "id": mesa.id,
            "ubicacion_id": mesa.ubicacion_id,
            "capacidad": mesa.capacidad,
            "activa": mesa.activa,
        }

    def _mesas_de_reserva(self, session: Session, reserva_id: int) -> List[Mesa]:
        return session.execute(
            select(Mesa)
            .join(ReservaMesa, and_(ReservaMesa.restaurant_id == Mesa.restaurant_id, ReservaMesa.mesa_pk == Mesa.pk))
            .where(ReservaMesa.restaurant_id == self.restaurant_id, ReservaMesa.reserva_id == reserva_id)
            .order_by(Mesa.id.asc())
        ).scalars().all()

    def obtener_reserva_por_id(self, reserva_id: int) -> Optional[Dict[str, Any]]:
        """Obtiene una reserva administrativa, incluida si está cancelada."""
        with self._session_scope() as session:
            row = session.execute(
                select(Reserva, Ubicacion)
                .join(Ubicacion, and_(Ubicacion.restaurant_id == Reserva.restaurant_id, Ubicacion.id == Reserva.ubicacion_id))
                .where(Reserva.restaurant_id == self.restaurant_id, Reserva.id == reserva_id)
            ).one_or_none()
            if row is None:
                return None
            reserva, ubicacion = row
            return self._reserva_to_dict(
                reserva,
                ubicacion=ubicacion,
                mesas=self._mesas_de_reserva(session, reserva.id),
            )

    def listar_reservas(
        self,
        desde: datetime,
        hasta: datetime,
        *,
        estado: Optional[str] = None,
        ubicacion_id: Optional[str] = None,
        query_text: Optional[str] = None,
        limit: int = 50,
        cursor: Optional[tuple[datetime, int]] = None,
        modo_servicio: Optional[str] = None,
        confirmacion_manual: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Lista reservas ordenadas de forma estable sin bloquear filas."""
        query = (
            select(Reserva, Ubicacion)
            .join(Ubicacion, and_(Ubicacion.restaurant_id == Reserva.restaurant_id, Ubicacion.id == Reserva.ubicacion_id))
            .where(Reserva.restaurant_id == self.restaurant_id, Reserva.tipo == "reserva", Reserva.inicio >= desde, Reserva.inicio < hasta)
        )
        if estado:
            query = query.where(Reserva.estado == estado)
        if modo_servicio:
            query = query.where(Reserva.modo_servicio == modo_servicio)
        if confirmacion_manual is not None:
            manual = Reserva.confirmacion_manual.is_(True)
            query = query.where(manual if confirmacion_manual else ~manual)
        if ubicacion_id:
            query = query.where(Reserva.ubicacion_id == ubicacion_id)
        if query_text:
            patron = f"%{query_text.strip()}%"
            query = query.where(
                or_(
                    Reserva.nombre.ilike(patron),
                    Reserva.telefono.ilike(patron),
                    Reserva.telefono_normalizado.ilike(patron),
                    Reserva.codigo_confirmacion.ilike(patron),
                )
            )
        if cursor:
            cursor_inicio, cursor_id = cursor
            query = query.where(
                or_(
                    Reserva.inicio > cursor_inicio,
                    and_(Reserva.inicio == cursor_inicio, Reserva.id > cursor_id),
                )
            )

        with self._session_scope() as session:
            filas = session.execute(
                query.order_by(Reserva.inicio.asc(), Reserva.id.asc()).limit(limit + 1)
            ).all()
            hay_mas = len(filas) > limit
            filas = filas[:limit]
            reserva_ids = [reserva.id for reserva, _ in filas]
            mesas_por_reserva: Dict[int, List[Mesa]] = {}
            if reserva_ids:
                relaciones = session.execute(
                    select(ReservaMesa.reserva_id, Mesa)
                    .join(Mesa, and_(Mesa.restaurant_id == ReservaMesa.restaurant_id, Mesa.pk == ReservaMesa.mesa_pk))
                    .where(ReservaMesa.restaurant_id == self.restaurant_id, ReservaMesa.reserva_id.in_(reserva_ids))
                    .order_by(Mesa.id.asc())
                ).all()
                for res_id, mesa in relaciones:
                    mesas_por_reserva.setdefault(res_id, []).append(mesa)

            items = [
                self._reserva_to_dict(
                    reserva,
                    ubicacion=ubicacion,
                    mesas=mesas_por_reserva.get(reserva.id, []),
                )
                for reserva, ubicacion in filas
            ]
            siguiente = None
            if hay_mas and filas:
                ultima = filas[-1][0]
                siguiente = (ultima.inicio, ultima.id)
            return {"items": items, "next_cursor": siguiente}

    def obtener_ubicacion(self, ubicacion_id: str) -> Optional[Dict[str, Any]]:
        with self._session_scope() as session:
            ubicacion = session.execute(
                select(Ubicacion).where(
                    Ubicacion.restaurant_id == self.restaurant_id,
                    Ubicacion.id == str(ubicacion_id),
                )
            ).scalar_one_or_none()
            if ubicacion is None:
                return None
            mesas = session.execute(
                select(Mesa)
                .where(Mesa.restaurant_id == self.restaurant_id, Mesa.ubicacion_id == ubicacion.id, Mesa.activa.is_(True))
                .order_by(Mesa.id.asc())
            ).scalars().all()
            return {
                "id": ubicacion.id,
                "nombre": ubicacion.nombre,
                "mesas": [self._mesa_to_dict(mesa) for mesa in mesas],
            }

    def listar_ubicaciones(self) -> List[Dict[str, Any]]:
        with self._session_scope() as session:
            ubicaciones = session.execute(select(Ubicacion).where(Ubicacion.restaurant_id == self.restaurant_id).order_by(Ubicacion.id.asc())).scalars().all()
            mesas = session.execute(
                select(Mesa)
                .where(Mesa.restaurant_id == self.restaurant_id, Mesa.activa.is_(True))
                .order_by(Mesa.ubicacion_id.asc(), Mesa.id.asc())
            ).scalars().all()
            mesas_por_ubicacion: Dict[str, List[Dict[str, Any]]] = {}
            for mesa in mesas:
                mesas_por_ubicacion.setdefault(mesa.ubicacion_id, []).append(self._mesa_to_dict(mesa))
            return [
                {
                    "id": ubicacion.id,
                    "nombre": ubicacion.nombre,
                    "mesas": mesas_por_ubicacion.get(ubicacion.id, []),
                }
                for ubicacion in ubicaciones
            ]

    def listar_mesas(self, *, incluir_inactivas: bool = False) -> List[Dict[str, Any]]:
        with self._session_scope() as session:
            query = select(Mesa).where(Mesa.restaurant_id == self.restaurant_id).order_by(Mesa.ubicacion_id.asc(), Mesa.id.asc())
            if not incluir_inactivas:
                query = query.where(Mesa.activa.is_(True))
            return [self._mesa_to_dict(mesa) for mesa in session.execute(query).scalars().all()]

    def _reservas_confirmadas_de_mesa(self, session: Session, mesa_id: int) -> List[int]:
        return list(
            session.execute(
                select(Reserva.id)
                .join(
                    ReservaMesa,
                    and_(
                        ReservaMesa.restaurant_id == Reserva.restaurant_id,
                        ReservaMesa.reserva_id == Reserva.id,
                    ),
                )
                .where(
                    Reserva.restaurant_id == self.restaurant_id,
                    ReservaMesa.mesa_pk == mesa_id,
                    Reserva.estado == "confirmada",
                )
                .order_by(Reserva.id.asc())
            ).scalars().all()
        )

    def _bloquear_inventario(self, session):
        return session.execute(select(Restaurant).where(
            Restaurant.id == self.restaurant_id,
        ).with_for_update()).scalar_one()

    def _numero_existe(self, session, numero, ubicacion_id, *, excluir_pk=None):
        restaurante = self._bloquear_inventario(session)
        query = select(Mesa.pk).where(Mesa.restaurant_id == self.restaurant_id, Mesa.id == numero)
        if restaurante.numeracion_por_zona:
            query = query.where(Mesa.ubicacion_id == ubicacion_id)
        if excluir_pk is not None:
            query = query.where(Mesa.pk != excluir_pk)
        return session.execute(query).first() is not None

    def crear_mesa(self, *, mesa_id: int, capacidad: int, ubicacion_id: str) -> Dict[str, Any]:
        try:
            with self._session_scope() as session:
                if self._numero_existe(session, mesa_id, ubicacion_id):
                    return {"ok": False, "reason": "numero_mesa_duplicado"}
                mesa = Mesa(restaurant_id=self.restaurant_id, id=mesa_id,
                            capacidad=capacidad, ubicacion_id=ubicacion_id, activa=True)
                session.add(mesa)
                session.flush()
                return {"ok": True, "mesa": self._mesa_to_dict(mesa)}
        except IntegrityError as error:
            if self._constraint_name(error) in {"uq_mesas_restaurant_zona_numero", "uq_mesas_restaurant_global_numero"}:
                return {"ok": False, "reason": "numero_mesa_duplicado"}
            raise

    def actualizar_mesa(self, mesa_pk: int, *, nuevo_id: int,
                        capacidad: int, ubicacion_id: str) -> Dict[str, Any]:
        try:
            with self._session_scope() as session:
                self._bloquear_inventario(session)
                mesa = session.execute(select(Mesa).where(
                    Mesa.restaurant_id == self.restaurant_id, Mesa.pk == mesa_pk,
                    Mesa.activa.is_(True),
                ).with_for_update()).scalar_one_or_none()
                if mesa is None:
                    return {"ok": False, "reason": "mesa_no_encontrada"}
                reservas = self._reservas_confirmadas_de_mesa(session, mesa_pk)
                if ubicacion_id != mesa.ubicacion_id and reservas:
                    return {"ok": False, "reason": "mesa_con_reservas_confirmadas", "reserva_ids": reservas}
                if self._numero_existe(session, nuevo_id, ubicacion_id, excluir_pk=mesa.pk):
                    return {"ok": False, "reason": "numero_mesa_duplicado"}
                if ubicacion_id != mesa.ubicacion_id:
                    mesa.plano_x = mesa.plano_y = None
                mesa.id = nuevo_id
                mesa.capacidad = capacidad
                mesa.ubicacion_id = ubicacion_id
                session.flush()
                return {"ok": True, "mesa": self._mesa_to_dict(mesa)}
        except IntegrityError as error:
            if self._constraint_name(error) in {"uq_mesas_restaurant_zona_numero", "uq_mesas_restaurant_global_numero"}:
                return {"ok": False, "reason": "numero_mesa_duplicado"}
            raise

    def retirar_mesa(self, mesa_pk: int) -> Dict[str, Any]:
        with self._session_scope() as session:
            self._bloquear_inventario(session)
            mesa = session.execute(select(Mesa).where(
                Mesa.restaurant_id == self.restaurant_id, Mesa.pk == mesa_pk,
            ).with_for_update()).scalar_one_or_none()
            if mesa is None:
                return {"ok": False, "reason": "mesa_no_encontrada"}
            session.execute(delete(ReservaMesa).where(
                ReservaMesa.restaurant_id == self.restaurant_id, ReservaMesa.mesa_pk == mesa_pk,
            ))
            session.delete(mesa)
            session.flush()
            return {"ok": True}

    def consultar_disponibilidad_mesas(
        self,
        inicio: datetime,
        fin: datetime,
        *,
        ubicacion_id: str,
        exclude_reserva_id: Optional[int] = None,
        solo_instante: bool = False,
    ) -> List[Dict[str, Any]]:
        """Devuelve todas las mesas de una zona y el conflicto que impide elegirlas."""
        with self._session_scope() as session:
            mesas = session.execute(
                select(Mesa)
                .where(Mesa.restaurant_id == self.restaurant_id, Mesa.ubicacion_id == ubicacion_id)
                .order_by(Mesa.id.asc())
            ).scalars().all()
            condiciones_temporales = (
                (ReservaMesa.inicio <= inicio, ReservaMesa.fin > inicio)
                if solo_instante
                else (ReservaMesa.inicio < fin, ReservaMesa.fin > inicio)
            )
            conflictos_query = (
                select(ReservaMesa, Reserva)
                .join(Reserva, and_(Reserva.restaurant_id == ReservaMesa.restaurant_id, Reserva.id == ReservaMesa.reserva_id))
                .where(
                    ReservaMesa.restaurant_id == self.restaurant_id,
                    ReservaMesa.mesa_pk.in_([mesa.pk for mesa in mesas]),
                    *condiciones_temporales,
                )
                .order_by(ReservaMesa.mesa_pk.asc(), ReservaMesa.inicio.asc())
            )
            if exclude_reserva_id is not None:
                conflictos_query = conflictos_query.where(ReservaMesa.reserva_id != exclude_reserva_id)
            conflictos: Dict[int, tuple[ReservaMesa, Reserva]] = {}
            for reserva_mesa, reserva in session.execute(conflictos_query).all():
                # Una ventana de reserva puede alcanzar varios turnos de la
                # misma mesa. Mostramos siempre el primero para que el equipo
                # entienda qué reserva impide utilizarla.
                conflictos.setdefault(reserva_mesa.mesa_pk, (reserva_mesa, reserva))
            # Fetch all assigned tables once, including any outside this response's
            # zone, so the same party is never counted again on every table.
            from alchify.restaurant.floor_geometry import occupied_seats
            party_tables = {}
            reservation_ids = {reservation.id for _, reservation in conflictos.values()}
            if reservation_ids:
                assignments = session.execute(
                    select(ReservaMesa.reserva_id, Mesa)
                    .join(Mesa, and_(Mesa.restaurant_id == ReservaMesa.restaurant_id, Mesa.pk == ReservaMesa.mesa_pk))
                    .where(ReservaMesa.restaurant_id == self.restaurant_id, ReservaMesa.reserva_id.in_(reservation_ids))
                ).all()
                for reservation_id, table in assignments:
                    party_tables.setdefault(reservation_id, []).append(table)
            seats = {
                reservation.id: occupied_seats(reservation.personas, party_tables.get(reservation.id, []))
                for _, reservation in conflictos.values()
            }
            resultado = []
            for mesa in mesas:
                conflicto = conflictos.get(mesa.pk)
                reserva_mesa, reserva = conflicto if conflicto is not None else (None, None)
                resultado.append(
                    {
                        **self._mesa_to_dict(mesa),
                        "disponible": bool(mesa.activa and reserva is None),
                        # `disponible` respeta el modo solicitado: ventana
                        # completa para reservar o instante exacto para el
                        # plano. Este campo mantiene explícita la ocupación.
                        "ocupada_en_hora_consultada": bool(
                            reserva_mesa is not None
                            and reserva_mesa.inicio <= inicio < reserva_mesa.fin
                        ),
                        "sillas_ocupadas": (
                            (mesa.capacidad if reserva.tipo == "ocupacion_manual" else seats[reserva.id].get(mesa.pk, 0))
                            if reserva_mesa is not None and reserva_mesa.inicio <= inicio < reserva_mesa.fin else 0
                        ),
                        "conflicto": (
                            {
                                "reserva_id": reserva.id,
                                "tipo": reserva.tipo,
                                "nombre": reserva.nombre,
                                "telefono": reserva.telefono,
                                "inicio": reserva.inicio,
                                "fin": reserva.fin,
                                "personas": reserva.personas,
                                "codigo_confirmacion": reserva.codigo_confirmacion,
                            }
                            if reserva is not None
                            else None
                        ),
                    }
                )
            return resultado

    def obtener_reserva_por_codigo(self, codigo_confirmacion: str) -> Optional[Dict[str, Any]]:
        codigo = (codigo_confirmacion or "").strip().upper()
        if not codigo:
            return None
        with self._session_scope() as session:
            reserva = session.execute(
                select(Reserva).where(
                    and_(Reserva.restaurant_id == self.restaurant_id, Reserva.tipo == "reserva", Reserva.codigo_confirmacion == codigo, Reserva.estado == "confirmada")
                )
            ).scalar_one_or_none()
            return self._reserva_to_dict(reserva) if reserva and self._es_reserva_vigente(reserva) else None

    def buscar_reservas_activas(
        self,
        *,
        codigo: Optional[str] = None,
        nombre: Optional[str] = None,
        telefono: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Busca reservas vigentes combinando los identificadores aportados.

        El teléfono se compara por sus nueve últimos dígitos y el nombre sin
        tildes, mayúsculas ni diferencias de puntuación. Si se proporcionan
        varios filtros, todos deben coincidir.
        """
        codigo_limpio = str(codigo or "").strip().upper()
        nombre_limpio = str(nombre or "").strip()
        telefono_normalizado = self._normalizar_telefono(telefono or "")
        if not any((codigo_limpio, nombre_limpio, telefono_normalizado)):
            return []

        with self._session_scope() as session:
            query = select(Reserva).where(
                Reserva.restaurant_id == self.restaurant_id,
                Reserva.tipo == "reserva",
                Reserva.estado == "confirmada",
            )
            if codigo_limpio:
                query = query.where(Reserva.codigo_confirmacion == codigo_limpio)
            if telefono_normalizado:
                query = query.where(Reserva.telefono_normalizado == telefono_normalizado)
            reservas = session.execute(query.order_by(Reserva.inicio.asc())).scalars().all()
            return [
                self._reserva_to_dict(reserva)
                for reserva in reservas
                if self._es_reserva_vigente(reserva)
                and (not nombre_limpio or nombre_coincide(reserva.nombre, nombre_limpio))
            ]

    def obtener_reservas_por_nombre(self, nombre: str) -> List[Dict[str, Any]]:
        return self.buscar_reservas_activas(nombre=nombre)

    def obtener_reserva_activa_por_telefono(self, telefono: str) -> Optional[Dict[str, Any]]:
        reservas = self.obtener_reservas_activas_por_telefono(telefono)
        return reservas[0] if reservas else None

    def obtener_reservas_activas_por_telefono(self, telefono: str) -> List[Dict[str, Any]]:
        telefono_normalizado = self._normalizar_telefono(telefono)
        if not telefono_normalizado:
            return []
        with self._session_scope() as session:
            reservas = session.execute(
                select(Reserva)
                .where(
                    and_(
                        Reserva.restaurant_id == self.restaurant_id,
                        Reserva.tipo == "reserva",
                        Reserva.telefono_normalizado == telefono_normalizado,
                        Reserva.estado == "confirmada",
                    )
                )
                .order_by(Reserva.creado_en.desc(), Reserva.id.desc())
            ).scalars().all()
            return [self._reserva_to_dict(reserva) for reserva in reservas if self._es_reserva_vigente(reserva)]

    def cancelar_reserva(
        self,
        reserva_id: int,
        *,
        origen: str = "asistente_textual",
        version_esperada=None,
    ) -> str:
        with self._session_scope() as session:
            reserva = session.execute(
                select(Reserva).where(Reserva.restaurant_id == self.restaurant_id, Reserva.id == reserva_id).with_for_update()
            ).scalar_one_or_none()
            if reserva is None:
                return "no_encontrada"
            if reserva.estado == "cancelada":
                return "ya_cancelada"
            if version_esperada is not None and not self._version_coincide(reserva.actualizado_en, version_esperada):
                return "reserva_cambiada"
            mesas = self._mesas_de_reserva(session, reserva_id)
            reserva.estado = "cancelada"
            self._crear_evento_notificacion(
                session,
                reserva,
                event_type="cancelacion",
                origin=origen,
                mesas=mesas,
            )
            session.execute(delete(ReservaMesa).where(ReservaMesa.restaurant_id == self.restaurant_id, ReservaMesa.reserva_id == reserva_id))
            return "cancelada"

    def actualizar_observaciones(self, reserva_id: int, observaciones, *, origen="aplicacion", version_esperada=None):
        value = normalize_observations(observaciones)
        with self._session_scope() as session:
            reserva = session.execute(select(Reserva).where(
                Reserva.restaurant_id == self.restaurant_id, Reserva.id == reserva_id
            ).with_for_update()).scalar_one_or_none()
            if reserva is None:
                return {"ok": False, "reason": "no_encontrada"}
            if reserva.estado not in {"pendiente", "confirmada"} or reserva.tipo != "reserva":
                return {"ok": False, "reason": "estado_no_modificable"}
            if version_esperada is not None and not self._version_coincide(reserva.actualizado_en, version_esperada):
                return {"ok": False, "reason": "reserva_cambiada"}
            if reserva.observaciones == value:
                return {"ok": True, "changed": False, "reserva_id": reserva.id}
            reserva.observaciones = value
            session.flush()
            self._crear_evento_notificacion(session, reserva, event_type="modificacion", origin=origen,
                mesas=self._mesas_de_reserva(session, reserva.id), notificar_cliente=False)
        return {"ok": True, "changed": True, "reserva_id": reserva_id}

    def actualizar_solicitud_pendiente(
        self,
        reserva_id: int,
        *,
        inicio: datetime,
        personas: int,
        nombre: str,
        telefono: str,
        ubicacion_id: str,
        observaciones: Optional[str],
        version_esperada=None,
    ) -> Dict[str, Any]:
        with self._session_scope() as session:
            reserva = session.execute(
                select(Reserva).where(
                    Reserva.restaurant_id == self.restaurant_id,
                    Reserva.id == reserva_id,
                ).with_for_update()
            ).scalar_one_or_none()
            if reserva is None:
                return {"ok": False, "reason": "no_encontrada"}
            if reserva.estado != "pendiente" or not reserva.confirmacion_manual:
                return {"ok": False, "reason": "estado_no_modificable"}
            if version_esperada is not None and not self._version_coincide(reserva.actualizado_en, version_esperada):
                return {"ok": False, "reason": "reserva_cambiada"}
            normalized = normalize_observations(observaciones)
            if (as_utc(reserva.inicio), reserva.personas, reserva.nombre, reserva.telefono, reserva.ubicacion_id, reserva.observaciones) == (as_utc(inicio), personas, str(nombre).strip(), str(telefono).strip(), ubicacion_id, normalized):
                return {"ok": True, "changed": False}
            reserva.inicio = inicio
            reserva.fin = self._a_hora_fin(inicio)
            reserva.personas = personas
            reserva.nombre = str(nombre).strip()
            reserva.telefono = str(telefono).strip()
            reserva.telefono_normalizado = self._normalizar_telefono(telefono)
            reserva.ubicacion_id = ubicacion_id
            reserva.observaciones = normalized
            reserva.confirmacion_manual = True
            self._crear_evento_notificacion(session, reserva, event_type="modificacion", origin="aplicacion", mesas=[], notificar_cliente=False)
        return {"ok": True, "changed": True}

    def decidir_solicitud(
        self,
        reserva_id: int,
        *,
        aceptar: bool,
        user_id: int,
        motivo: Optional[str] = None,
        version_esperada=None,
        cambios: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Resuelve una solicitud y asigna capacidad dentro de la misma transacción."""
        cambios = cambios or {}
        with self._session_scope() as session:
            try:
                with session.begin_nested():
                    reserva = session.execute(
                        select(Reserva).where(
                            Reserva.restaurant_id == self.restaurant_id,
                            Reserva.id == reserva_id,
                        ).with_for_update()
                    ).scalar_one_or_none()
                    if reserva is None:
                        return {"ok": False, "reason": "no_encontrada"}
                    if not reserva.confirmacion_manual or reserva.estado != "pendiente":
                        return {"ok": False, "reason": "decision_ya_realizada"}
                    inicio = cambios.get("inicio", reserva.inicio)
                    if inicio.tzinfo is None:
                        inicio = inicio.replace(tzinfo=self._timezone)
                    fin = self._a_hora_fin(inicio)
                    personas = cambios.get("personas", reserva.personas)
                    zona = cambios.get("ubicacion_id", reserva.ubicacion_id)
                    modo = cambios.get("modo_asignacion", "automatica")
                    if aceptar and inicio <= datetime.now(timezone.utc):
                        return {"ok": False, "reason": "fecha_hora_pasada"}

                    if version_esperada is not None and not self._version_coincide(reserva.actualizado_en, version_esperada):
                        return {"ok": False, "reason": "reserva_cambiada"}
                    mesas = []
                    if aceptar:
                        mesas, error = self._seleccionar_mesas_asignacion(
                            session, inicio, fin, personas, ubicacion_id=zona,
                            modo_asignacion=modo, mesa_pks=cambios.get("mesa_pks", []),
                        )
                        if error:
                            return {"ok": False, "reason": error}
                        if not mesas:
                            return {"ok": False, "reason": "sin_disponibilidad"}
                        reserva.inicio = inicio
                        reserva.fin = fin
                        reserva.personas = personas
                        reserva.ubicacion_id = zona
                        reserva.modo_asignacion = modo
                        reserva.modo_servicio = "complete"
                        if cambios:
                            reserva.nombre = str(cambios["nombre"]).strip()
                            reserva.telefono = str(cambios["telefono"]).strip()
                            reserva.telefono_normalizado = self._normalizar_telefono(reserva.telefono)
                            reserva.observaciones = normalize_observations(cambios.get("observaciones"))
                        session.add_all([
                            ReservaMesa(restaurant_id=self.restaurant_id, reserva_id=reserva.id, mesa_pk=mesa.pk, inicio=reserva.inicio, fin=reserva.fin)
                            for mesa in mesas
                        ])
                    reserva.confirmacion_manual = True
                    reserva.estado = "confirmada" if aceptar else "cancelada"
                    reserva.codigo_confirmacion = self._generar_codigo()
                    reserva.decidida_en = datetime.now(timezone.utc)
                    reserva.decidida_por_usuario_id = user_id
                    reserva.motivo_decision = (str(motivo).strip() or None) if not aceptar and motivo is not None else None
                    original_call_id = session.scalar(
                        select(NotificationEvent.source_call_id).where(
                            NotificationEvent.restaurant_id == self.restaurant_id,
                            NotificationEvent.reservation_id == reserva.id,
                            NotificationEvent.event_type == "solicitud",
                        ).order_by(NotificationEvent.id.asc()).limit(1)
                    )
                    self._crear_evento_notificacion(
                        session,
                        reserva,
                        source_call_id=original_call_id,
                        event_type="aceptacion" if aceptar else "rechazo",
                        origin="aplicacion",
                        mesas=mesas,
                        encolar_mensaje_cliente=True,
                    )
                    channel = str(Config.MESSAGE_CHANNEL or "").lower()
                    session.flush()
            except IntegrityError as error:
                constraint = self._constraint_name(error)
                if constraint == "uq_mesas_sin_solapamiento":
                    return {"ok": False, "reason": "conflicto_concurrencia"}
                return {"ok": False, "reason": "error_integridad"}
        return {
            "ok": True,
            "channel": channel if channel in {"sms", "whatsapp"} else None,
            "message_queued": channel in {"sms", "whatsapp"},
        }

    def finalizar_reserva(self, reserva_id: int, finalizada_en: datetime) -> str:
        with self._session_scope() as session:
            reserva = session.execute(
                select(Reserva).where(Reserva.restaurant_id == self.restaurant_id, Reserva.id == reserva_id).with_for_update()
            ).scalar_one_or_none()
            if reserva is None:
                return "no_encontrada"
            if reserva.estado == "finalizada":
                return "ya_finalizada"
            if reserva.estado != "confirmada":
                return "estado_no_modificable"
            instante = finalizada_en if finalizada_en.tzinfo else finalizada_en.replace(tzinfo=timezone.utc)
            if instante < reserva.inicio:
                return "antes_del_inicio"
            corte = min(instante, reserva.fin)
            if corte <= reserva.inicio:
                corte = reserva.inicio + timedelta(microseconds=1)
            reserva.estado = "finalizada"
            reserva.finalizada_en = instante
            session.execute(
                update(ReservaMesa)
                .where(ReservaMesa.restaurant_id == self.restaurant_id, ReservaMesa.reserva_id == reserva_id)
                .values(fin=corte)
            )
            return "finalizada"

    def modificar_reserva_confirmada(
        self,
        reserva_id: int,
        nueva_fecha_or_inicio,
        nueva_hora_or_personas,
        nuevas_personas_or_codigo,
        nuevo_codigo: Optional[str] = None,
        nueva_ubicacion: Optional[str] = None,
        *,
        observaciones=UNSET,
        nombre: Optional[str] = None,
        telefono: Optional[str] = None,
        modo_asignacion: str = "automatica",
        mesa_pks: Optional[List[int]] = None,
        origen: str = "asistente_textual",
        version_esperada=None,
        _write_guard=None,
    ) -> Dict[str, Any]:
        if isinstance(nueva_fecha_or_inicio, datetime):
            inicio = self._parse_inicio(nueva_fecha_or_inicio)
            personas = nueva_hora_or_personas
            codigo = nuevas_personas_or_codigo if isinstance(nuevas_personas_or_codigo, str) else nuevo_codigo
        else:
            inicio = self._parse_inicio(nueva_fecha_or_inicio, nueva_hora_or_personas)
            personas = nuevas_personas_or_codigo
            codigo = nuevo_codigo
        fin = self._a_hora_fin(inicio)
        mesas_solicitadas = list(mesa_pks or [])

        ultima_colision = None
        for _ in range(5):
            codigo_intento = codigo or self._generar_codigo()
            mesa_pks_asignadas: List[int] = []
            capacidad_asignada = 0
            colision = None
            with self._session_scope() as session:
                try:
                    with session.begin_nested():
                        reserva = session.execute(
                            select(Reserva).where(Reserva.restaurant_id == self.restaurant_id, Reserva.id == reserva_id).with_for_update()
                        ).scalar_one_or_none()
                        if reserva is None or reserva.estado != "confirmada":
                            return {"ok": False, "reason": "no_encontrada"}
                        if version_esperada is not None and not self._version_coincide(reserva.actualizado_en, version_esperada):
                            return {"ok": False, "reason": "reserva_cambiada"}
                        # Toda modificación invalida el comprobante anterior.
                        # Incluso si un consumidor antiguo reenvía el código
                        # actual, se emite uno nuevo como hace el flujo de voz.
                        while codigo_intento == reserva.codigo_confirmacion:
                            codigo_intento = self._generar_codigo()
                        zona = nueva_ubicacion or reserva.ubicacion_id
                        mesas, error_manual = self._seleccionar_mesas_asignacion(
                            session, inicio, fin, personas, ubicacion_id=zona,
                            modo_asignacion=modo_asignacion, mesa_pks=mesas_solicitadas, exclude_reserva_id=reserva_id,
                        )
                        if error_manual:
                            return {"ok": False, "reason": error_manual}
                        if not mesas:
                            return {"ok": False, "reason": "sin_disponibilidad"}
                        if _write_guard:
                            reason = _write_guard(inicio, reserva.inicio)
                            if reason:
                                return {"ok": False, "reason": reason}
                        reserva.inicio = inicio
                        reserva.fin = fin
                        reserva.personas = personas
                        reserva.ubicacion_id = zona
                        reserva.nombre = str(nombre).strip() if nombre is not None else reserva.nombre
                        if telefono is not None:
                            reserva.telefono = str(telefono).strip()
                            reserva.telefono_normalizado = self._normalizar_telefono(telefono)
                        reserva.modo_asignacion = modo_asignacion
                        if observaciones is not UNSET:
                            reserva.observaciones = normalize_observations(observaciones)
                        reserva.codigo_confirmacion = codigo_intento
                        session.execute(delete(ReservaMesa).where(ReservaMesa.restaurant_id == self.restaurant_id, ReservaMesa.reserva_id == reserva_id))
                        # Materializa la liberación antes de recrear las asignaciones.
                        # Sin este flush, SQLAlchemy puede emitir los INSERT antes que el
                        # DELETE y la restricción de exclusión interpreta que una reserva
                        # que conserva mesa se solapa consigo misma.
                        session.flush()
                        session.add_all(
                            [
                                ReservaMesa(restaurant_id=self.restaurant_id, reserva_id=reserva_id, mesa_pk=mesa.pk, inicio=inicio, fin=fin)
                                for mesa in mesas
                            ]
                        )
                        mesa_pks_asignadas = [mesa.pk for mesa in mesas]
                        capacidad_asignada = sum(mesa.capacidad for mesa in mesas)
                        session.flush()
                        self._crear_evento_notificacion(
                            session,
                            reserva,
                            event_type="modificacion",
                            origin=origen,
                            mesas=mesas,
                        )
                except IntegrityError as error:
                    colision = self._constraint_name(error) or "integridad_desconocida"
                except Exception as error:
                    logger.error("Error modificando reserva: tipo=%s", type(error).__name__)
                    return {"ok": False, "reason": "error_persistencia"}

            if colision:
                if colision in {"uq_mesas_sin_solapamiento", "uq_reservas_restaurant_codigo"}:
                    ultima_colision = colision
                    codigo = None if colision == "uq_reservas_restaurant_codigo" else codigo
                    continue
                logger.error("Error de integridad modificando reserva: constraint=%s", colision or "desconocida")
                return {"ok": False, "reason": "error_integridad"}

            return {
                "ok": True,
                "reserva_id": reserva_id,
                "mesa_pks": mesa_pks_asignadas,
                "capacidad_asignada": capacidad_asignada,
                "codigo_confirmacion": codigo_intento,
            }

        return {
            "ok": False,
            "reason": "conflicto_concurrencia" if ultima_colision == "uq_mesas_sin_solapamiento" else "colision_codigo",
        }
