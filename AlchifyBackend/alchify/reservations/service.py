"""Fachada compatible para motores locales y proveedores externos."""

import hashlib
import json
from datetime import datetime

from alchify.config import Config
from alchify.database.repository import PostgresRepository
from alchify.reservations.providers import (
    AvailabilityQuery,
    OperationContext,
    ProviderError,
    ReservationReference,
    build_reservation_provider,
)
from alchify.reservations.providers.operations import ProviderOperationStore


class ServicioReservasReal:
    """Fachada de operaciones de reserva compartida por todos los canales."""

    def __init__(self, repository=None, provider=None):
        self.db = repository or PostgresRepository()
        self.provider = provider or build_reservation_provider(self.db)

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
                status="succeeded",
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
            return {"available": bool(tables), "alternatives": alternatives}
        try:
            return self.provider.check_availability(
                AvailabilityQuery(str(fecha), str(hora), int(personas), ubicacion_id or None),
                self._context(origen),
            )
        except ProviderError as error:
            return {"available": False, "error": error.code, "reason": error.message, "uncertain": error.uncertain}

    @staticmethod
    def _despachar_notificaciones(origen: str) -> None:
        if origen == "aplicacion":
            return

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

    def crear_reserva_confirmada(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        if self.integrated:
            values = {
                "fecha": args[0], "hora": args[1], "personas": args[2], "nombre": args[3],
                "telefono": args[4], "codigo_confirmacion": args[5] if len(args) > 5 else None,
                "ubicacion_id": kwargs.get("ubicacion_id"), "origen": kwargs.get("origen", "asistente_textual"),
                "observaciones": kwargs.get("observaciones"),
            }
            operation_key = kwargs.get("operation_key") or self._operation_key("create", values)
            try:
                result = self._external_write(
                    "create", operation_key, values,
                    lambda: self.provider.create_reservation(values, self._context(values["origen"], operation_key)),
                )
            except ProviderError as error:
                return {"ok": False, "reason": error.code, "message": error.message, "uncertain": error.uncertain}
        elif Config.ALCHIFY_MODE == "basic":
            local_kwargs = {key: value for key, value in kwargs.items() if key != "operation_key"}
            result = self.db.crear_solicitud_pendiente(*args, **local_kwargs)
        else:
            local_kwargs = {key: value for key, value in kwargs.items() if key != "operation_key"}
            result = self.db.crear_reserva_confirmada(*args, **local_kwargs)
        if isinstance(result, dict) and result.get("ok"):
            if not self.capabilities().provider_sends_receipts:
                self._despachar_notificaciones(kwargs.get("origen", "asistente_textual"))
        return result

    def actualizar_solicitud_pendiente(self, *args, **kwargs):
        return self.db.actualizar_solicitud_pendiente(*args, **kwargs)

    def decidir_solicitud(self, *args, **kwargs):
        result = self.db.decidir_solicitud(*args, **kwargs)
        if isinstance(result, dict) and result.get("ok"):
            self._despachar_notificaciones("asistente_textual")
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
        self._finalizar_reservas_vencidas()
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
                    lambda: self.provider.update_reservation(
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
            result = self.db.modificar_reserva_confirmada(*args, **local_kwargs)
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
