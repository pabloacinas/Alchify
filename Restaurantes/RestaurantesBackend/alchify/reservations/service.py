"""Fachada compatible para motores locales y proveedores externos."""

import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

from alchify.config import Config
from alchify.restaurant.automation import assistant_group_threshold, booking_notice_minutes
from alchify.reservations.policy import requires_restaurant_confirmation
from alchify.database.repository import PostgresRepository
from alchify.reservations.providers import (
    AvailabilityQuery,
    OperationContext,
    ProviderError,
    ReservationReference,
    build_reservation_provider,
)
from alchify.reservations.providers.operations import ProviderOperationStore
from alchify.restaurant.runtime import get_restaurant_config
from alchify.restaurant.schedule import is_service_open


class ServicioReservasReal:
    """Fachada de operaciones de reserva compartida por todos los canales."""

    def __init__(self, repository=None, provider=None, *, clock=None):
        self.db = repository or PostgresRepository()
        self.provider = provider or build_reservation_provider(self.db)
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def _notice_enabled(self, origen):
        return (
            booking_notice_minutes() > 0
            and origen in {"voz", "whatsapp", "asistente_textual"}
        )

    def _booking_start(self, fecha, hora=None):
        zone = ZoneInfo(get_restaurant_config().timezone)
        if isinstance(fecha, datetime):
            start = fecha
        else:
            start = datetime.fromisoformat(f"{self.normalizar_fecha(str(fecha))}T{hora}")
        return start.replace(tzinfo=zone) if start.tzinfo is None else start.astimezone(zone)

    def _current_reservation(self, reserva_id, origen):
        if self.integrated:
            return self.provider.get_reservation(self._reference(reserva_id), self._context(origen))
        return self.db.obtener_reserva_por_id(reserva_id)

    def _same_booking_start(self, reserva, start):
        if not reserva:
            return False
        current = reserva.get("inicio")
        if isinstance(current, str):
            current = datetime.fromisoformat(current)
        if current is None:
            current = self._booking_start(reserva["fecha"], reserva["hora"])
        return self._booking_start(current).astimezone(timezone.utc) == start.astimezone(timezone.utc)

    def _slot_available(self, start, personas, ubicacion_id, exclude_reserva_id, origen):
        """Consulta una candidata sin generar alternativas ni aplicar de nuevo el margen."""
        if self.integrated:
            result = self.provider.check_availability(
                AvailabilityQuery(start.strftime("%Y-%m-%d"), start.strftime("%H:%M"), int(personas), ubicacion_id or None),
                self._context(origen),
            )
            return bool(result.get("available")) and not result.get("error") and not result.get("requires_action")
        if not is_service_open(start.date(), start.time(), "kitchen"):
            return False
        return bool(self.db.encontrar_combinacion_mesas_disponibles(
            start.strftime("%Y-%m-%d"), start.strftime("%H:%M"), personas,
            ubicacion_id=ubicacion_id, exclude_reserva_id=exclude_reserva_id,
        ))

    def _booking_notice_block(self, fecha, hora, personas, *, ubicacion_id=None,
                              exclude_reserva_id=None, origen="voz"):
        if not self._notice_enabled(origen):
            return None
        start = self._booking_start(fecha, hora)
        if exclude_reserva_id is not None:
            current = self._current_reservation(exclude_reserva_id, origen)
            if self._same_booking_start(current, start):
                return None
        earliest = self._notice_deadline()
        if start.astimezone(timezone.utc) >= earliest:
            return None

        zone = start.tzinfo
        local_earliest = earliest.astimezone(zone)
        candidate = local_earliest.replace(minute=(local_earliest.minute // 30) * 30, second=0, microsecond=0).astimezone(timezone.utc)
        if candidate < earliest:
            candidate += timedelta(minutes=30)
        alternatives = []
        # La comparación y los avances son por instantes, también al cambiar DST.
        for index in range(7):
            slot = (candidate + timedelta(minutes=30 * index)).astimezone(zone)
            if slot.date() != start.date():
                continue
            # HH:MM no representa el segundo instante de una hora repetida.
            # No ofrecer una candidata que el contrato interpretaría antes.
            parsed_slot = self._booking_start(slot.strftime("%Y-%m-%d"), slot.strftime("%H:%M"))
            if parsed_slot.astimezone(timezone.utc) != slot.astimezone(timezone.utc):
                continue
            try:
                available = self._slot_available(slot, personas, ubicacion_id, exclude_reserva_id, origen)
            except ProviderError:
                # Un error del proveedor nunca se convierte en una hora disponible.
                continue
            hour = slot.strftime("%H:%M")
            if available and not self._notice_write_guard(slot) and hour not in alternatives:
                alternatives.append(hour)
                if len(alternatives) == 3:
                    break
        return {
            "ok": False, "available": False, "status": "antelacion_insuficiente",
            "reason": "antelacion_insuficiente", "fecha": start.strftime("%Y-%m-%d"),
            "hora": start.strftime("%H:%M"), "alternatives": alternatives,
            "alternativas": alternatives,
        }

    def _notice_deadline(self):
        now = self._clock()
        if now.tzinfo is None:
            raise ValueError("El reloj de reservas debe devolver un instante con zona horaria.")
        return now.astimezone(timezone.utc) + timedelta(minutes=booking_notice_minutes())

    def validar_antelacion_nueva_reserva(self, fecha, hora, *, origen="voz"):
        """Comprueba solo el margen temporal, sin consultar inventario ni alternativas."""
        if not self._notice_enabled(origen) or requires_restaurant_confirmation(origen):
            return None
        start = self._booking_start(fecha, hora)
        if self._notice_write_guard(start):
            return {
                "reason": "antelacion_insuficiente",
                "fecha": start.strftime("%Y-%m-%d"), "hora": start.strftime("%H:%M"),
            }
        return None

    def _notice_write_guard(self, start, current_start=None):
        """Validación sin consultas, ejecutada tras obtener los bloqueos de escritura."""
        start = start.astimezone(timezone.utc)
        if current_start is not None and current_start.astimezone(timezone.utc) == start:
            return None
        if start < self._notice_deadline():
            return "antelacion_insuficiente"
        return None

    @property
    def integrated(self) -> bool:
        return self.provider.name != "alchify"

    def capabilities(self):
        return self.provider.capabilities()

    @staticmethod
    def _context(channel: str, operation_key: str | None = None) -> OperationContext:
        return OperationContext(Config.RESTAURANT_ID, channel, operation_key=operation_key)

    def _reference(self, value, *, public_code=None, version=None) -> ReservationReference:
        if isinstance(value, dict):
            external_id = str(value.get("external_id") or value.get("id") or value.get("codigo_confirmacion") or "")
            public_code = public_code or value.get("codigo_confirmacion")
        else:
            external_id = str(value or "")
        local_id = int(external_id) if not self.integrated and external_id.isdigit() else None
        return ReservationReference(
            self.provider.name,
            external_id,
            public_code=str(public_code) if public_code else None,
            local_id=local_id,
        )

    @staticmethod
    def _operation_key(operation: str, values: dict) -> str:
        material = json.dumps({"operation": operation, **values}, sort_keys=True, default=str, ensure_ascii=False)
        return f"{operation}:{hashlib.sha256(material.encode()).hexdigest()}"

    def _external_write(self, operation: str, operation_key: str, command: dict, callback):
        store = ProviderOperationStore() if Config.DATABASE_URL else None
        if store:
            claim = store.claim(self.provider.name, operation_key, operation, command)
            if not claim.execute:
                if claim.status == "succeeded" and claim.result:
                    return claim.result
                return {
                    "ok": False,
                    "reason": "resultado_incierto" if claim.status in {"pending", "uncertain"} else claim.status,
                    "uncertain": claim.status in {"pending", "uncertain"},
                }
        try:
            result = callback()
        except ProviderError as error:
            if store:
                store.finish(self.provider.name, operation_key, status="uncertain" if error.uncertain else "failed", result={"ok": False, "reason": error.code})
            raise
        if store:
            external_id = str(result.get("external_id") or result.get("reserva_id") or "") or None
            store.finish(
                self.provider.name,
                operation_key,
                status="failed" if result.get("reason") == "antelacion_insuficiente" else "succeeded",
                result=result,
                external_id=external_id,
                public_code=str(result.get("codigo_confirmacion") or "") or None,
            )
        return result

    def _finalizar_reservas_vencidas(self) -> None:
        """Cierra las reservas cuya duración completa ya ha pasado.

        Se ejecuta antes de cualquier operación que consulte o asigne mesas.
        Así la agenda, el detalle y la disponibilidad ven el mismo estado y
        ninguna mesa queda bloqueada después de su hora real de finalización.
        """
        if self.integrated:
            return
        finalizar = getattr(self.db, "finalizar_reservas_vencidas", None)
        if callable(finalizar):
            finalizar()

    @staticmethod
    def normalizar_fecha(fecha_str):
        try:
            return datetime.strptime(fecha_str, "%d/%m/%Y").strftime("%Y-%m-%d")
        except Exception:
            return fecha_str

    def encontrar_combinacion_mesas_disponibles(self, *args, **kwargs):
        if self.integrated:
            fecha, hora, personas = args[:3]
            result = self.consultar_disponibilidad_reservas(
                fecha, hora, personas, ubicacion_id=kwargs.get("ubicacion_id")
            )
            return [result] if result.get("available") else []
        self._finalizar_reservas_vencidas()
        return self.db.encontrar_combinacion_mesas_disponibles(*args, **kwargs)

    def consultar_disponibilidad_reservas(
        self, fecha, hora, personas, *, ubicacion_id=None,
        exclude_reserva_id=None, origen="voz",
    ):
        if exclude_reserva_id is None and requires_restaurant_confirmation(origen):
            return {"available": True, "status": "request", "requires_restaurant_confirmation": True, "alternatives": []}
        def check_notice():
            return self._booking_notice_block(
                fecha, hora, personas, ubicacion_id=ubicacion_id,
                exclude_reserva_id=exclude_reserva_id, origen=origen,
            )
        block = check_notice()
        if block:
            return block
        if not self.integrated:
            tables = self.encontrar_combinacion_mesas_disponibles(
                fecha, hora, personas,
                exclude_reserva_id=exclude_reserva_id,
                ubicacion_id=ubicacion_id,
            )
            alternatives = [] if tables else self.buscar_huecos_alternativos(
                fecha, hora, personas,
                exclude_reserva_id=exclude_reserva_id,
                ubicacion_id=ubicacion_id,
            )
            return check_notice() or {"available": bool(tables), "alternatives": alternatives}
        try:
            result = self.provider.check_availability(
                AvailabilityQuery(str(fecha), str(hora), int(personas), ubicacion_id or None),
                self._context(origen),
            )
            return check_notice() or result
        except ProviderError as error:
            return {"available": False, "error": error.code, "reason": error.message, "uncertain": error.uncertain}

    @staticmethod
    def _despachar_notificaciones(origen: str) -> None:
        try:
            from alchify.notifications.service import NotificationService

            NotificationService().dispatch_pending(limit=20)
        except Exception:
            # La cola ya está confirmada en PostgreSQL; el endpoint interno
            # retomará el envío sin afectar la operación de reserva.
            return

    def buscar_huecos_alternativos(self, *args, **kwargs):
        if self.integrated:
            result = self.consultar_disponibilidad_reservas(
                *args[:3], ubicacion_id=kwargs.get("ubicacion_id"), origen=kwargs.get("origen", "voz")
            )
            return result.get("alternatives", [])
        self._finalizar_reservas_vencidas()
        return self.db.buscar_huecos_alternativos(*args, **kwargs)

    def alta_de_llamada(self):
        return self.db.alta_de_llamada()

    def reserva_de_alta_telefonica(self, alta):
        if alta.get("provider"):
            return self._current_reservation(alta["external_id"], "voz")
        return self.obtener_reserva_por_id(alta["reserva_id"])

    def _crear_externa_voz(self, call_sid, create, *, operation_key=None):
        from alchify.database.engine import get_db_session
        from alchify.reservations import voice_call_booking

        restaurant_id = Config.RESTAURANT_ID
        pending = {"uncertain": True, "provider": self.provider.name, "operation_key": operation_key}
        with get_db_session() as session:
            if not voice_call_booking.claim(session, restaurant_id, call_sid, result=pending):
                return {"ok": False, "reason": "alta_ya_registrada"}

        try:
            result = create()
        except ProviderError as error:
            if not error.uncertain and error.code == "operacion_rechazada":
                with get_db_session() as session:
                    voice_call_booking.release(session, restaurant_id, call_sid)
            raise

        with get_db_session() as session:
            if result.get("ok"):
                voice_call_booking.finish(
                    session, restaurant_id, call_sid, voice_call_booking.external_reference(result),
                )
            elif result.get("reason") == "antelacion_insuficiente":
                voice_call_booking.release(session, restaurant_id, call_sid)
            else:
                return {"ok": False, "reason": "resultado_incierto", "uncertain": True}
        return result

    def crear_reserva_confirmada(self, *args, **kwargs):
        notice = self._notice_enabled(kwargs.get("origen", "asistente_textual")) and not requires_restaurant_confirmation(kwargs.get("origen", "asistente_textual"))
        if notice:
            is_datetime = isinstance(args[0], datetime)
            def check_notice():
                return self._booking_notice_block(
                    args[0], None if is_datetime else args[1], args[1] if is_datetime else args[2],
                    ubicacion_id=kwargs.get("ubicacion_id", args[4] if is_datetime else (args[6] if len(args) > 6 else None)),
                    origen=kwargs.get("origen", "asistente_textual"),
                )
            block = check_notice()
            if block:
                return block
        self._finalizar_reservas_vencidas()
        if notice:
            block = check_notice()
            if block:
                return block
        if self.integrated:
            values = {
                "fecha": args[0], "hora": args[1], "personas": args[2], "nombre": args[3],
                "telefono": args[4], "codigo_confirmacion": args[5] if len(args) > 5 else None,
                "ubicacion_id": kwargs.get("ubicacion_id"), "origen": kwargs.get("origen", "asistente_textual"),
                "observaciones": kwargs.get("observaciones"),
            }
            operation_key = kwargs.get("operation_key") or self._operation_key("create", values)
            call_sid = getattr(self.db, "voice_call_sid", None) if values["origen"] == "voz" else None
            if isinstance(call_sid, str) and call_sid:
                # Cada adquisición nueva usa su propia operación del proveedor.
                # La clave queda fija en el registro durable si el resultado es incierto.
                operation_key = f"voice-create:{uuid4().hex}"
            try:
                def create():
                    return self._external_write(
                        "create", operation_key, values,
                        lambda: (check_notice() if notice else None) or self.provider.create_reservation(
                            values, self._context(values["origen"], operation_key),
                        ),
                    )

                if isinstance(call_sid, str) and call_sid:
                    result = self._crear_externa_voz(call_sid, create, operation_key=operation_key)
                else:
                    result = create()
            except ProviderError as error:
                return {"ok": False, "reason": error.code, "message": error.message, "uncertain": error.uncertain}
        elif requires_restaurant_confirmation(kwargs.get("origen", "asistente_textual")):
            local_kwargs = {key: value for key, value in kwargs.items() if key != "operation_key"}
            result = self.db.crear_solicitud_pendiente(*args, **local_kwargs)
        else:
            local_kwargs = {key: value for key, value in kwargs.items() if key != "operation_key"}
            if notice:
                local_kwargs["_write_guard"] = self._notice_write_guard
            result = self.db.crear_reserva_confirmada(*args, **local_kwargs)
        if notice and result.get("reason") == "antelacion_insuficiente":
            return check_notice() or result
        if isinstance(result, dict) and result.get("ok"):
            if not self.capabilities().provider_sends_receipts:
                self._despachar_notificaciones(kwargs.get("origen", "asistente_textual"))
        return result

    def actualizar_observaciones(self, *args, **kwargs):
        if self.integrated:
            return {"ok": False, "reason": "funcionalidad_no_disponible"}
        result = self.db.actualizar_observaciones(*args, **kwargs)
        if result.get("ok") and result.get("changed"):
            self._despachar_notificaciones(kwargs.get("origen", "voz"))
        return result

    def actualizar_solicitud_pendiente(self, *args, **kwargs):
        result = self.db.actualizar_solicitud_pendiente(*args, **kwargs)
        if isinstance(result, dict) and result.get("ok") and result.get("changed"):
            self._despachar_notificaciones("aplicacion")
        return result

    def decidir_solicitud(self, *args, **kwargs):
        result = self.db.decidir_solicitud(*args, **kwargs)
        if isinstance(result, dict) and result.get("ok"):
            self._despachar_notificaciones("aplicacion")
        return result

    def obtener_reserva_por_codigo(self, *args, **kwargs):
        if self.integrated:
            code = str(args[0] if args else kwargs.get("codigo_confirmacion") or "")
            direct = self.provider.get_reservation(self._reference(code, public_code=code), self._context("consulta"))
            if direct:
                return direct
            matches = self.provider.search_reservations({"codigo": code}, self._context("consulta"))["items"]
            return next((item for item in matches if str(item.get("codigo_confirmacion")) == code), None)
        self._finalizar_reservas_vencidas()
        return self.db.obtener_reserva_por_codigo(*args, **kwargs)

    def obtener_reservas_por_nombre(self, *args, **kwargs):
        if self.integrated:
            return self.provider.search_reservations({"nombre": args[0]}, self._context("consulta"))["items"]
        self._finalizar_reservas_vencidas()
        return self.db.obtener_reservas_por_nombre(*args, **kwargs)

    def buscar_reservas_activas(self, *args, **kwargs):
        if self.integrated:
            query = dict(kwargs)
            if args:
                query["telefono"] = args[0]
            return self.provider.search_reservations(query, self._context("consulta"))["items"]
        self._finalizar_reservas_vencidas()
        return self.db.buscar_reservas_activas(*args, **kwargs)

    def obtener_reserva_activa_por_telefono(self, *args, **kwargs):
        if self.integrated:
            items = self.obtener_reservas_activas_por_telefono(*args, **kwargs)
            return items[0] if items else None
        self._finalizar_reservas_vencidas()
        return self.db.obtener_reserva_activa_por_telefono(*args, **kwargs)

    def obtener_reservas_activas_por_telefono(self, *args, **kwargs):
        if self.integrated:
            return self.provider.search_reservations({"telefono": args[0]}, self._context("consulta"))["items"]
        self._finalizar_reservas_vencidas()
        return self.db.obtener_reservas_activas_por_telefono(*args, **kwargs)

    def consultar_reservas_activas_por_telefono(self, *args, **kwargs):
        """Consulta pura para canales conversacionales.

        El repositorio ya filtra las reservas no vigentes. Una pregunta del
        cliente no debe aprovecharse para ejecutar transiciones de ciclo de
        vida en PostgreSQL.
        """
        return self.obtener_reservas_activas_por_telefono(*args, **kwargs)

    def cancelar_reserva(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        if self.integrated:
            expected_version = kwargs.get("version_esperada")
            if expected_version is not None:
                try:
                    current = self.provider.get_reservation(
                        self._reference(args[0]),
                        self._context(kwargs.get("origen", "asistente_textual")),
                    )
                except ProviderError as error:
                    return error.code
                if current is None or str(current.get("actualizado_en")) != str(expected_version):
                    return "reserva_cambiada"
            operation_key = kwargs.get("operation_key") or self._operation_key("cancel", {"reference": str(args[0])})
            try:
                response = self._external_write(
                    "cancel", operation_key, {"reference": str(args[0])},
                    lambda: self.provider.cancel_reservation(
                        self._reference(args[0]), self._context(kwargs.get("origen", "asistente_textual"), operation_key)
                    ),
                )
                result = response.get("status", "cancelada") if response.get("ok") else "error"
            except ProviderError as error:
                return "resultado_incierto" if error.uncertain else error.code
        else:
            local_kwargs = {
                key: value for key, value in kwargs.items()
                if key != "operation_key"
            }
            result = self.db.cancelar_reserva(*args, **local_kwargs)
        if result == "cancelada":
            if not self.capabilities().provider_sends_receipts:
                self._despachar_notificaciones(kwargs.get("origen", "asistente_textual"))
        return result

    def modificar_reserva_confirmada(self, *args, **kwargs):
        origen = kwargs.get("origen", "asistente_textual")
        notice = self._notice_enabled(origen)
        check_notice = None
        if notice:
            current = self._current_reservation(args[0], origen)
            if current:
                fecha = (args[1] if len(args) > 1 else kwargs.get("fecha")) or current["fecha"]
                hora = (args[2] if len(args) > 2 else kwargs.get("hora")) or current["hora"]
                start = self._booking_start(fecha, hora)
                if not self._same_booking_start(current, start):
                    people_index = 2 if isinstance(fecha, datetime) else 3
                    people = (args[people_index] if len(args) > people_index else kwargs.get("personas")) or current["personas"]
                    def check_notice():
                        return self._booking_notice_block(
                            fecha, hora, people, ubicacion_id=kwargs.get("nueva_ubicacion") or current.get("ubicacion_id"),
                            exclude_reserva_id=args[0], origen=origen,
                        )
                    block = check_notice()
                    if block:
                        return block
        self._finalizar_reservas_vencidas()
        if check_notice:
            block = check_notice()
            if block:
                return block
        if self.integrated:
            changes = {
                "fecha": args[1] if len(args) > 1 else kwargs.get("fecha"),
                "hora": args[2] if len(args) > 2 else kwargs.get("hora"),
                "personas": args[3] if len(args) > 3 else kwargs.get("personas"),
                "codigo_confirmacion": args[4] if len(args) > 4 else None,
                "ubicacion_id": kwargs.get("nueva_ubicacion"),
                "version_esperada": kwargs.get("version_esperada"),
            }
            operation_key = kwargs.get("operation_key") or self._operation_key("update", {"reference": str(args[0]), **changes})
            try:
                result = self._external_write(
                    "update", operation_key, {"reference": str(args[0]), **changes},
                    lambda: (check_notice() if check_notice else None) or self.provider.update_reservation(
                        self._reference(args[0]), changes, self._context(kwargs.get("origen", "asistente_textual"), operation_key)
                    ),
                )
            except ProviderError as error:
                return {"ok": False, "reason": error.code, "message": error.message, "uncertain": error.uncertain}
        else:
            local_kwargs = {
                key: value for key, value in kwargs.items()
                if key != "operation_key"
            }
            if notice:
                local_kwargs["_write_guard"] = self._notice_write_guard
            result = self.db.modificar_reserva_confirmada(*args, **local_kwargs)
        if check_notice and result.get("reason") == "antelacion_insuficiente":
            return check_notice() or result
        if isinstance(result, dict) and result.get("ok"):
            if not self.capabilities().provider_sends_receipts:
                self._despachar_notificaciones(kwargs.get("origen", "asistente_textual"))
        return result

    # Consultas explícitas para la API administrativa. Mantenerlas en la
    # fachada evita que la capa HTTP conozca modelos ORM o sesiones.
    def listar_reservas(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        return self.db.listar_reservas(*args, **kwargs)

    def obtener_reserva_por_id(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        return self.db.obtener_reserva_por_id(*args, **kwargs)

    def obtener_ubicacion(self, *args, **kwargs):
        return self.db.obtener_ubicacion(*args, **kwargs)

    def listar_ubicaciones(self, *args, **kwargs):
        return self.db.listar_ubicaciones(*args, **kwargs)

    def listar_mesas(self, *args, **kwargs):
        return self.db.listar_mesas(*args, **kwargs)

    def crear_mesa(self, *args, **kwargs):
        return self.db.crear_mesa(*args, **kwargs)

    def actualizar_mesa(self, *args, **kwargs):
        return self.db.actualizar_mesa(*args, **kwargs)

    def retirar_mesa(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        return self.db.retirar_mesa(*args, **kwargs)

    def consultar_disponibilidad_mesas(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        return self.db.consultar_disponibilidad_mesas(*args, **kwargs)

    def finalizar_reserva(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        return self.db.finalizar_reserva(*args, **kwargs)

    def ocupar_mesas(self, inicio: datetime, ubicacion_id: str, mesa_pks: list[int]):
        self._finalizar_reservas_vencidas()
        return self.db.crear_reserva_confirmada(
            inicio, 1, "Ocupación manual", "", ubicacion_id,
            modo_asignacion="manual", mesa_pks=mesa_pks,
            origen="aplicacion", tipo="ocupacion_manual",
        )
