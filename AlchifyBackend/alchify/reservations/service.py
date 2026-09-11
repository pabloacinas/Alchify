"""Servicios de persistencia y operaciones de reserva."""

from datetime import datetime

from alchify.config import Config
from alchify.database.repository import PostgresRepository


class ServicioReservasReal:
    """Fachada de operaciones de reserva compartida por todos los canales."""

    def __init__(self, repository=None):
        self.db = repository or PostgresRepository()

    def _finalizar_reservas_vencidas(self) -> None:
        """Cierra las reservas cuya duración completa ya ha pasado.

        Se ejecuta antes de cualquier operación que consulte o asigne mesas.
        Así la agenda, el detalle y la disponibilidad ven el mismo estado y
        ninguna mesa queda bloqueada después de su hora real de finalización.
        """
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
        self._finalizar_reservas_vencidas()
        return self.db.encontrar_combinacion_mesas_disponibles(*args, **kwargs)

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
        self._finalizar_reservas_vencidas()
        return self.db.buscar_huecos_alternativos(*args, **kwargs)

    def crear_reserva_confirmada(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        if Config.ALCHIFY_MODE == "basic":
            result = self.db.crear_solicitud_pendiente(*args, **kwargs)
        else:
            result = self.db.crear_reserva_confirmada(*args, **kwargs)
        if isinstance(result, dict) and result.get("ok"):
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
        self._finalizar_reservas_vencidas()
        return self.db.obtener_reserva_por_codigo(*args, **kwargs)

    def obtener_reservas_por_nombre(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        return self.db.obtener_reservas_por_nombre(*args, **kwargs)

    def buscar_reservas_activas(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        return self.db.buscar_reservas_activas(*args, **kwargs)

    def obtener_reserva_activa_por_telefono(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        return self.db.obtener_reserva_activa_por_telefono(*args, **kwargs)

    def obtener_reservas_activas_por_telefono(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        return self.db.obtener_reservas_activas_por_telefono(*args, **kwargs)

    def consultar_reservas_activas_por_telefono(self, *args, **kwargs):
        """Consulta pura para canales conversacionales.

        El repositorio ya filtra las reservas no vigentes. Una pregunta del
        cliente no debe aprovecharse para ejecutar transiciones de ciclo de
        vida en PostgreSQL.
        """
        return self.db.obtener_reservas_activas_por_telefono(*args, **kwargs)

    def cancelar_reserva(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        result = self.db.cancelar_reserva(*args, **kwargs)
        if result == "cancelada":
            self._despachar_notificaciones(kwargs.get("origen", "asistente_textual"))
        return result

    def modificar_reserva_confirmada(self, *args, **kwargs):
        self._finalizar_reservas_vencidas()
        result = self.db.modificar_reserva_confirmada(*args, **kwargs)
        if isinstance(result, dict) and result.get("ok"):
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
