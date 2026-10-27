"""Casos de uso explícitos para el panel de gestión.

Esta fachada traduce el contrato administrativo a
``ServicioReservasReal``. Las reglas compartidas (horario, fecha, aforo y
ubicaciones) se consultan desde ``restaurant``/``reservations.validators`` y
las operaciones de persistencia siguen siendo responsabilidad del repositorio.
"""

from __future__ import annotations

from .observations import UNSET

import base64
import binascii
import json
import logging
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

from alchify.reservations.domain import (
    CancelReservationCommand,
    CreateReservationCommand,
    FinishReservationCommand,
    ReservationDomainError,
    UpdateReservationCommand,
)
from alchify.config import Config
from alchify.timezones import as_utc, local_start
from alchify.messaging.service import solicitar_cancelacion, solicitar_comprobante_reserva
from alchify.reservations.service import ServicioReservasReal
from alchify.reservations.validators import (
    hora_en_horario_cocina,
    normalizar_ubicacion,
    validar_fecha_live,
    validar_personas,
)
from alchify.restaurant.runtime import get_restaurant_config


logger = logging.getLogger(__name__)


class ManagementService:
    """Adaptador sin estado entre la API HTTP y la fachada de reservas."""

    def __init__(self, service: ServicioReservasReal | None = None) -> None:
        self.servicio = service or ServicioReservasReal()
        self._timezone = ZoneInfo(get_restaurant_config().timezone)

    @staticmethod
    def _remember_whatsapp_notification(reserva: dict) -> None:
        notice = dict(reserva.get("aviso_cliente") or {})
        if (
            not Config.WHATSAPP_CHATBOT_ENABLED
            or not notice.get("aceptado")
            or notice.get("canal") != "whatsapp"
        ):
            return
        try:
            from alchify.whatsapp_chatbot.session_store import WhatsAppSessionStore

            remembered = WhatsAppSessionStore().remember_notified_reservation(
                phone=reserva.get("telefono"),
                reservation_id=reserva.get("id"),
                code=reserva.get("codigo_confirmacion"),
                version=reserva.get("actualizado_en"),
            )
            if not remembered:
                logger.warning("whatsapp_context_binding_rejected reservation_id=%s", reserva.get("id"))
        except Exception as error:
            # El envío y la reserva ya terminaron correctamente. Si este dato
            # auxiliar falla, el chatbot aún puede pedir el código sin romper
            # la operación administrativa.
            logger.warning("whatsapp_context_binding_failed kind=%s", type(error).__name__)

    def _raise(self, code: str, message: str, details: Any = None) -> None:
        raise ReservationDomainError(code, message, details)

    def _validar_personas(self, personas: int) -> int:
        ok, value = validar_personas(personas)
        if not ok:
            self._raise("personas_invalidas", str(value))
        return int(value)

    def _validar_fecha_hora(self, fecha: str, hora: str) -> datetime:
        ahora = datetime.now(self._timezone)
        ok, resultado = validar_fecha_live(fecha, ahora=ahora.replace(tzinfo=None))
        if not ok:
            self._raise("fecha_invalida", str(resultado))

        try:
            hora_dt = datetime.strptime(hora, "%H:%M").time()
        except (TypeError, ValueError):
            self._raise("hora_invalida", "La hora debe tener formato HH:MM.")
        try:
            inicio = local_start(resultado.date(), hora_dt, self._timezone)
        except ValueError as error:
            self._raise("hora_invalida", str(error))
        if inicio <= as_utc(ahora):
            self._raise(
                "fecha_hora_pasada",
                "La fecha y hora indicadas ya han pasado en el restaurante.",
            )
        if not hora_en_horario_cocina(hora, resultado.date()):
            self._raise("hora_fuera_de_horario", "La hora está fuera del horario del restaurante.")
        return inicio.astimezone(self._timezone)

    def _validar_ubicacion(self, ubicacion_id: str | None, *, obligatoria: bool = False) -> Optional[dict]:
        if ubicacion_id is None:
            if obligatoria:
                self._raise("ubicacion_obligatoria", "Debe indicar una ubicación.")
            return None
        normalizada = normalizar_ubicacion(ubicacion_id)
        if normalizada is None:
            self._raise("ubicacion_no_encontrada", "La ubicación indicada no existe.")
        encontrada = self.servicio.obtener_ubicacion(normalizada["id"])
        if encontrada is None:
            self._raise("ubicacion_no_encontrada", "La ubicación indicada no existe.")
        return encontrada

    @staticmethod
    def _rango_utc(desde: date, hasta: date) -> tuple[datetime, datetime]:
        timezone_restaurante = ZoneInfo(get_restaurant_config().timezone)
        inicio_local = datetime.combine(desde, time.min, tzinfo=timezone_restaurante)
        fin_local = datetime.combine(hasta + timedelta(days=1), time.min, tzinfo=timezone_restaurante)
        return inicio_local.astimezone(timezone.utc), fin_local.astimezone(timezone.utc)

    @staticmethod
    def _encode_cursor(cursor: tuple[datetime, int]) -> str:
        inicio, reserva_id = cursor
        payload = {"inicio": inicio.isoformat(), "id": int(reserva_id)}
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    def _decode_cursor(self, cursor: str | None) -> tuple[datetime, int] | None:
        if not cursor:
            return None
        try:
            padded = cursor + "=" * (-len(cursor) % 4)
            payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
            inicio = datetime.fromisoformat(payload["inicio"])
            reserva_id = int(payload["id"])
            if inicio.tzinfo is None or reserva_id <= 0:
                raise ValueError
            return inicio, reserva_id
        except (ValueError, TypeError, KeyError, binascii.Error, json.JSONDecodeError) as error:
            self._raise("cursor_invalido", "El cursor de paginación no es válido.")
            raise AssertionError("unreachable") from error

    def listar_reservas(
        self,
        *,
        desde: date | None,
        hasta: date | None,
        estado: str | None,
        ubicacion_id: str | None,
        query: str | None,
        limit: int,
        cursor: str | None,
        modo_servicio: str | None = None,
        confirmacion_manual: bool | None = None,
    ) -> dict:
        hoy = datetime.now(self._timezone).date()
        if desde is None and hasta is None:
            desde, hasta = hoy, hoy + timedelta(days=7)
        elif desde is None:
            desde = hasta - timedelta(days=7)
        elif hasta is None:
            hasta = desde + timedelta(days=7)
        if hasta < desde:
            self._raise("rango_invalido", "El parámetro hasta no puede ser anterior a desde.")
        max_days = 121 if confirmacion_manual else 31
        if (hasta - desde).days > max_days:
            self._raise(
                "rango_demasiado_amplio",
                f"El rango máximo de consulta es de {max_days + 1} días.",
            )
        ubicacion = self._validar_ubicacion(ubicacion_id)
        inicio, fin = self._rango_utc(desde, hasta)
        resultado = self.servicio.listar_reservas(
            inicio,
            fin,
            estado=estado,
            ubicacion_id=ubicacion["id"] if ubicacion else None,
            query_text=query.strip() if query and query.strip() else None,
            limit=limit,
            cursor=self._decode_cursor(cursor),
            modo_servicio=modo_servicio,
            confirmacion_manual=confirmacion_manual,
        )
        return {
            "items": resultado["items"],
            "next_cursor": (
                self._encode_cursor(resultado["next_cursor"])
                if resultado.get("next_cursor")
                else None
            ),
        }

    def listar_solicitudes(
        self,
        *,
        desde: date | None,
        hasta: date | None,
        estado: str | None,
        query: str | None,
        limit: int,
        cursor: str | None,
    ) -> dict:
        hoy = datetime.now(self._timezone).date()
        return self.listar_reservas(
            desde=desde or hoy - timedelta(days=31),
            hasta=hasta or hoy + timedelta(days=90),
            estado=estado,
            ubicacion_id=None,
            query=query,
            limit=limit,
            cursor=cursor,
            confirmacion_manual=True,
        )

    def obtener_solicitud(self, reserva_id: int) -> dict:
        solicitud = self.obtener_reserva(reserva_id)
        if not solicitud.get("confirmacion_manual"):
            self._raise("reserva_no_encontrada", "La solicitud indicada no existe.")
        return solicitud

    def actualizar_solicitud(self, reserva_id: int, cambios: dict[str, Any]) -> dict:
        actual = self.obtener_solicitud(reserva_id)
        if actual["estado"] != "pendiente":
            self._raise("estado_no_modificable", "Solo se pueden editar solicitudes pendientes.")
        fecha = cambios.get("fecha", actual["fecha_local"])
        hora = cambios.get("hora", actual["hora_local"])
        personas = cambios.get("personas", actual["personas"])
        nombre = cambios.get("nombre", actual["nombre"])
        telefono = cambios.get("telefono", actual["telefono"])
        ubicacion_id = cambios.get("ubicacion_id", actual["ubicacion_id"])
        observaciones = cambios.get("observaciones", actual.get("observaciones"))
        self._validar_personas(personas)
        ubicacion = self._validar_ubicacion(ubicacion_id, obligatoria=True)
        inicio = self._validar_fecha_hora(fecha, hora)
        resultado = self.servicio.actualizar_solicitud_pendiente(
            reserva_id,
            inicio=inicio,
            personas=personas,
            nombre=nombre,
            telefono=telefono,
            ubicacion_id=ubicacion["id"],
            observaciones=observaciones,
            version_esperada=actual.get("actualizado_en"),
        )
        if not resultado.get("ok"):
            code = resultado.get("reason", "operacion_no_completada")
            self._raise(code, "La solicitud ya no se puede modificar.")
        return self.obtener_solicitud(reserva_id)

    def decidir_solicitud(
        self,
        reserva_id: int,
        *,
        aceptar: bool,
        user_id: int,
        motivo: str | None = None,
        reserva: dict[str, Any] | None = None,
        version_esperada=None,
    ) -> dict:
        actual = self.obtener_solicitud(reserva_id)
        if version_esperada is not None:
            from alchify.database.repository import PostgresRepository
            if not PostgresRepository._version_coincide(actual["actualizado_en"], version_esperada):
                self._raise("reserva_cambiada", "La solicitud ha cambiado. Recarga antes de decidir.")
        cambios = None
        if aceptar:
            datos = reserva or actual
            self._validar_personas(datos["personas"])
            inicio = self._validar_fecha_hora(datos.get("fecha", actual["fecha_local"]), datos.get("hora", actual["hora_local"]))
            if reserva is not None:
                ubicacion = self._validar_ubicacion(reserva["ubicacion_id"], obligatoria=True)
                cambios = {**reserva, "inicio": inicio, "ubicacion_id": ubicacion["id"]}
        resultado = self.servicio.decidir_solicitud(
            reserva_id,
            aceptar=aceptar,
            user_id=user_id,
            motivo=motivo,
            version_esperada=actual.get("actualizado_en"),
            **({"cambios": cambios} if cambios is not None else {}),
        )
        if not resultado.get("ok"):
            reason = resultado.get("reason")
            if reason == "no_encontrada":
                self._raise("reserva_no_encontrada", "La solicitud indicada no existe.")
            if reason in {"sin_disponibilidad", "reserva_cambiada"}:
                self._raise(reason, "No hay mesas disponibles; la solicitud sigue pendiente." if reason == "sin_disponibilidad" else "La solicitud ha cambiado. Recárgala antes de decidir.")
            if reason == "fecha_hora_pasada":
                self._raise("fecha_hora_pasada", "Corrige la fecha y hora antes de aceptar esta solicitud.")
            if reason != "decision_ya_realizada":
                self._mapear_resultado_escritura(resultado)
            self._raise("decision_ya_realizada", "La solicitud ya ha sido resuelta desde otro dispositivo.")
        solicitud = self.obtener_solicitud(reserva_id)
        solicitud["aviso_cliente"] = {
            "solicitado": bool(resultado.get("message_queued")),
            "aceptado": bool(resultado.get("message_queued")),
            "canal": resultado.get("channel"),
            "error": None,
        }
        return solicitud

    def obtener_reserva(self, reserva_id: int) -> dict:
        reserva = self.servicio.obtener_reserva_por_id(reserva_id)
        if reserva is None:
            self._raise("reserva_no_encontrada", "La reserva indicada no existe.")
        return reserva

    def listar_ubicaciones(self) -> list[dict]:
        return self.servicio.listar_ubicaciones()

    def listar_mesas(self) -> list[dict]:
        return self.servicio.listar_mesas()

    def _mapear_resultado_mesa(self, resultado: dict) -> dict:
        reason = resultado.get("reason")
        if reason == "mesa_no_encontrada":
            self._raise("mesa_no_encontrada", "La mesa indicada no existe.")
        if reason == "numero_mesa_duplicado":
            self._raise("numero_mesa_duplicado", "Ya existe una mesa con ese número.")
        if reason == "mesa_con_reservas_confirmadas":
            reserva_ids = resultado.get("reserva_ids", [])
            numeros = ", ".join(f"#{reserva_id}" for reserva_id in reserva_ids)
            self._raise(
                "mesa_con_reservas_confirmadas",
                f"La mesa está asignada a reservas confirmadas: {numeros}.",
                {"reserva_ids": reserva_ids},
            )
        if not resultado.get("ok"):
            self._raise("operacion_no_completada", "No se pudo actualizar el inventario de mesas.")
        return resultado

    def crear_mesa(self, *, mesa_id: int, capacidad: int, ubicacion_id: str) -> dict:
        ubicacion = self._validar_ubicacion(ubicacion_id, obligatoria=True)
        resultado = self.servicio.crear_mesa(
            mesa_id=mesa_id,
            capacidad=capacidad,
            ubicacion_id=ubicacion["id"],
        )
        return self._mapear_resultado_mesa(resultado)["mesa"]

    def actualizar_mesa(
        self,
        mesa_id: int,
        *,
        nuevo_id: int,
        capacidad: int,
        ubicacion_id: str,
    ) -> dict:
        ubicacion = self._validar_ubicacion(ubicacion_id, obligatoria=True)
        resultado = self.servicio.actualizar_mesa(
            mesa_id,
            nuevo_id=nuevo_id,
            capacidad=capacidad,
            ubicacion_id=ubicacion["id"],
        )
        return self._mapear_resultado_mesa(resultado)["mesa"]

    def retirar_mesa(self, mesa_id: int) -> None:
        resultado = self.servicio.retirar_mesa(mesa_id)
        self._mapear_resultado_mesa(resultado)

    def consultar_disponibilidad(
        self,
        *,
        fecha: str,
        hora: str,
        personas: int,
        ubicacion_id: str | None,
    ) -> dict:
        aforo = self._validar_personas(personas)
        ubicacion = self._validar_ubicacion(ubicacion_id)
        inicio = self._validar_fecha_hora(fecha, hora)
        fin = as_utc(inicio) + timedelta(minutes=get_restaurant_config().reservation_duration_minutes)
        mesas = self.servicio.encontrar_combinacion_mesas_disponibles(
            inicio,
            fin,
            aforo,
            ubicacion_id=ubicacion["id"] if ubicacion else None,
        )
        alternativas = []
        if not mesas:
            alternativas = self.servicio.buscar_huecos_alternativos(
                inicio,
                aforo,
                ubicacion_id=ubicacion["id"] if ubicacion else None,
            )
        ubicacion_resumen = (
            {"id": ubicacion["id"], "nombre": ubicacion["nombre"]} if ubicacion else None
        )
        return {
            "disponible": bool(mesas),
            "inicio": inicio.astimezone(timezone.utc),
            "fin": fin.astimezone(timezone.utc),
            "fecha_local": inicio.strftime("%Y-%m-%d"),
            "hora_local": inicio.strftime("%H:%M"),
            "personas": aforo,
            "ubicacion": ubicacion_resumen,
            "mesas": mesas,
            "alternativas": alternativas or [],
        }

    @staticmethod
    def _mapear_resultado_escritura(resultado: Any) -> None:
        reason = resultado.get("reason") if isinstance(resultado, dict) else None
        if reason in {"sin_disponibilidad", "conflicto_concurrencia"}:
            raise ReservationDomainError(
                "sin_disponibilidad" if reason == "sin_disponibilidad" else "conflicto_concurrencia",
                "No hay disponibilidad para completar la operación.",
                {"alternativas": resultado.get("alternativas", [])} if isinstance(resultado, dict) else None,
            )
        if reason == "reserva_cambiada":
            raise ReservationDomainError("reserva_cambiada", "La reserva ha cambiado; vuelva a cargarla.")
        if reason == "no_encontrada":
            raise ReservationDomainError("estado_no_modificable", "La reserva no se puede modificar en su estado actual.")
        if reason in {"mesas_obligatorias", "mesa_no_encontrada", "mesa_inactiva", "mesa_ubicacion_invalida"}:
            mensajes = {
                "mesas_obligatorias": "Debe seleccionar al menos una mesa.",
                "mesa_no_encontrada": "Alguna de las mesas seleccionadas no existe.",
                "mesa_inactiva": "Alguna de las mesas seleccionadas está inactiva.",
                "mesa_ubicacion_invalida": "Todas las mesas deben pertenecer a la ubicación elegida.",
            }
            raise ReservationDomainError(reason, mensajes[reason])
        if reason in {"error_persistencia", "error_integridad"}:
            raise ReservationDomainError("base_de_datos_no_disponible", "No se pudo completar la operación.")
        if reason:
            raise ReservationDomainError("operacion_no_completada", "No se pudo completar la operación.")

    def crear_reserva(self, command: CreateReservationCommand) -> dict:
        self._validar_personas(command.personas)
        ubicacion = self._validar_ubicacion(command.ubicacion_id, obligatoria=True)
        inicio = self._validar_fecha_hora(command.fecha, command.hora)
        resultado = self.servicio.crear_reserva_confirmada(
            inicio,
            command.personas,
            command.nombre,
            command.telefono,
            ubicacion["id"],
            modo_asignacion=command.modo_asignacion,
            mesa_pks=list(command.mesa_pks),
            origen=command.origen,
            observaciones=command.observaciones,
        )
        if not resultado.get("ok"):
            self._mapear_resultado_escritura(resultado)
        reserva = self.obtener_reserva(resultado["reserva_id"])
        if command.notificar:
            reserva["aviso_cliente"] = solicitar_comprobante_reserva(
                reserva["nombre"], reserva["fecha_local"], reserva["hora_local"],
                reserva["personas"], reserva["telefono"], reserva["codigo_confirmacion"], reserva["ubicacion"]["nombre"],
                reserva.get("observaciones"),
            )
            self._remember_whatsapp_notification(reserva)
        return reserva

    def ocupar_mesas(self, *, ubicacion_id: str, mesa_pks: list[int]) -> dict:
        ubicacion = self._validar_ubicacion(ubicacion_id, obligatoria=True)
        resultado = self.servicio.ocupar_mesas(datetime.now(timezone.utc), ubicacion["id"], mesa_pks)
        if not resultado.get("ok"):
            self._mapear_resultado_escritura(resultado)
        return self.obtener_reserva(resultado["reserva_id"])

    def modificar_reserva(self, reserva_id: int, command: UpdateReservationCommand) -> dict:
        actual = self.obtener_reserva(reserva_id)
        if actual.get("tipo") == "ocupacion_manual":
            self._raise("estado_no_modificable", "Para terminar una ocupación manual utiliza Liberar.")
        if actual["estado"] != "confirmada":
            self._raise("estado_no_modificable", "La reserva no se puede modificar en su estado actual.")

        fecha = command.fecha or actual["fecha_local"]
        hora = command.hora or actual["hora_local"]
        personas = command.personas if command.personas is not None else actual["personas"]
        ubicacion_id = command.ubicacion_id if command.ubicacion_id is not None else actual["ubicacion_id"]
        nombre = command.nombre if command.nombre is not None else actual["nombre"]
        telefono = command.telefono if command.telefono is not None else actual["telefono"]
        modo_asignacion = command.modo_asignacion or (
            "manual" if command.mesa_pks is not None else actual["modo_asignacion"]
        )
        mesa_pks = (
            list(command.mesa_pks)
            if command.mesa_pks is not None
            else list(actual.get("mesa_pks", [])) if modo_asignacion == "manual" else []
        )
        if command.observaciones is not UNSET:
            # Compare effective values: staff forms submit the complete draft.
            unchanged = (
                fecha == actual["fecha_local"] and hora == actual["hora_local"]
                and personas == actual["personas"] and ubicacion_id == actual["ubicacion_id"]
                and nombre == actual["nombre"] and telefono == actual["telefono"]
                and modo_asignacion == actual["modo_asignacion"]
                and (modo_asignacion != "manual" or set(mesa_pks) == set(actual.get("mesa_pks", [])))
            )
            if unchanged:
                result = self.servicio.actualizar_observaciones(reserva_id, command.observaciones,
                    origen="aplicacion", version_esperada=actual.get("actualizado_en"))
                if not result.get("ok"):
                    self._mapear_resultado_escritura(result)
                return self.obtener_reserva(reserva_id)
        if modo_asignacion == "manual" and command.ubicacion_id is not None and command.mesa_pks is None:
            self._raise(
                "mesas_obligatorias",
                "Al cambiar de ubicación con asignación manual debe volver a elegir las mesas.",
            )
        ubicacion = self._validar_ubicacion(ubicacion_id, obligatoria=True)
        self._validar_personas(personas)
        inicio = self._validar_fecha_hora(fecha, hora)
        resultado = self.servicio.modificar_reserva_confirmada(
            reserva_id,
            inicio,
            personas,
            None,
            nuevo_codigo=None,
            nueva_ubicacion=ubicacion["id"],
            nombre=nombre,
            telefono=telefono,
            observaciones=command.observaciones,
            modo_asignacion=modo_asignacion,
            mesa_pks=mesa_pks,
            origen="aplicacion",
        )
        if not resultado.get("ok"):
            self._mapear_resultado_escritura(resultado)
        reserva = self.obtener_reserva(reserva_id)
        if command.notificar:
            reserva["aviso_cliente"] = solicitar_comprobante_reserva(
                reserva["nombre"], reserva["fecha_local"], reserva["hora_local"],
                reserva["personas"], reserva["telefono"], reserva["codigo_confirmacion"], reserva["ubicacion"]["nombre"],
                reserva.get("observaciones"),
            )
            self._remember_whatsapp_notification(reserva)
        return reserva

    def cancelar_reserva(self, reserva_id: int, command: CancelReservationCommand) -> dict:
        actual = self.obtener_reserva(reserva_id)
        if actual.get("tipo") == "ocupacion_manual":
            self._raise("estado_no_modificable", "Para terminar una ocupación manual utiliza Liberar.")
        if actual["estado"] == "cancelada":
            return actual
        if actual["estado"] != "confirmada":
            self._raise("estado_no_modificable", "La reserva no se puede cancelar en su estado actual.")
        resultado = self.servicio.cancelar_reserva(reserva_id, origen="aplicacion")
        if resultado == "no_encontrada":
            self._raise("reserva_no_encontrada", "La reserva indicada no existe.")
        if resultado not in {"cancelada", "ya_cancelada"}:
            self._raise("operacion_no_completada", "No se pudo completar la operación.")
        reserva = self.obtener_reserva(reserva_id)
        if command.notificar:
            reserva["aviso_cliente"] = solicitar_cancelacion(reserva["telefono"], reserva["nombre"])
        return reserva

    def finalizar_reserva(self, reserva_id: int, command: FinishReservationCommand) -> dict:
        actual = self.obtener_reserva(reserva_id)
        if actual["estado"] == "finalizada":
            return actual
        instante = command.finalizada_en or datetime.now(timezone.utc)
        resultado = self.servicio.finalizar_reserva(reserva_id, instante)
        if resultado == "antes_del_inicio":
            self._raise("finalizacion_anticipada", "La reserva sólo puede finalizarse desde su hora de inicio.")
        if resultado in {"estado_no_modificable", "no_encontrada"}:
            self._raise("estado_no_modificable", "La reserva no se puede finalizar en su estado actual.")
        if resultado not in {"finalizada", "ya_finalizada"}:
            self._raise("operacion_no_completada", "No se pudo finalizar la reserva.")
        return self.obtener_reserva(reserva_id)

    def consultar_disponibilidad_mesas(
        self,
        *,
        fecha: str,
        hora: str,
        ubicacion_id: str,
        exclude_reserva_id: int | None = None,
        solo_instante: bool = False,
        ahora: bool = False,
    ) -> dict:
        ubicacion = self._validar_ubicacion(ubicacion_id, obligatoria=True)
        inicio = datetime.now(self._timezone) if ahora else self._validar_fecha_hora(fecha, hora)
        fin = as_utc(inicio) + timedelta(minutes=get_restaurant_config().reservation_duration_minutes)
        mesas = self.servicio.consultar_disponibilidad_mesas(
            inicio,
            fin,
            ubicacion_id=ubicacion["id"],
            exclude_reserva_id=exclude_reserva_id,
            solo_instante=solo_instante,
        )
        return {
            "inicio": inicio.astimezone(timezone.utc),
            "fin": fin.astimezone(timezone.utc),
            "fecha_local": inicio.strftime("%Y-%m-%d"),
            "hora_local": inicio.strftime("%H:%M"),
            "ubicacion": {"id": ubicacion["id"], "nombre": ubicacion["nombre"]},
            "mesas": mesas,
        }
