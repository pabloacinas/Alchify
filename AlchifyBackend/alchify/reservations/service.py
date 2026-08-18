"""Servicios de persistencia y operaciones de reserva."""

from datetime import datetime

from alchify.database.repository import PostgresRepository


class ServicioReservasReal:
    """Fachada de operaciones de reserva compartida por todos los canales."""

    def __init__(self, repository=None):
        self.db = repository or PostgresRepository()

    @staticmethod
    def normalizar_fecha(fecha_str):
        try:
            return datetime.strptime(fecha_str, "%d/%m/%Y").strftime("%Y-%m-%d")
        except Exception:
            return fecha_str

    def encontrar_combinacion_mesas_disponibles(self, *args, **kwargs):
        return self.db.encontrar_combinacion_mesas_disponibles(*args, **kwargs)

    def buscar_huecos_alternativos(self, *args, **kwargs):
        return self.db.buscar_huecos_alternativos(*args, **kwargs)

    def crear_reserva_confirmada(self, *args, **kwargs):
        return self.db.crear_reserva_confirmada(*args, **kwargs)

    def obtener_reserva_por_codigo(self, *args, **kwargs):
        return self.db.obtener_reserva_por_codigo(*args, **kwargs)

    def obtener_reservas_por_nombre(self, *args, **kwargs):
        return self.db.obtener_reservas_por_nombre(*args, **kwargs)

    def obtener_reserva_activa_por_telefono(self, *args, **kwargs):
        return self.db.obtener_reserva_activa_por_telefono(*args, **kwargs)

    def cancelar_reserva(self, *args, **kwargs):
        return self.db.cancelar_reserva(*args, **kwargs)

    def modificar_reserva_confirmada(self, *args, **kwargs):
        return self.db.modificar_reserva_confirmada(*args, **kwargs)

    # Consultas explícitas para la API administrativa. Mantenerlas en la
    # fachada evita que la capa HTTP conozca modelos ORM o sesiones.
    def listar_reservas(self, *args, **kwargs):
        return self.db.listar_reservas(*args, **kwargs)

    def obtener_reserva_por_id(self, *args, **kwargs):
        return self.db.obtener_reserva_por_id(*args, **kwargs)

    def obtener_ubicacion(self, *args, **kwargs):
        return self.db.obtener_ubicacion(*args, **kwargs)

    def listar_ubicaciones(self, *args, **kwargs):
        return self.db.listar_ubicaciones(*args, **kwargs)

    def listar_mesas(self, *args, **kwargs):
        return self.db.listar_mesas(*args, **kwargs)

    def consultar_disponibilidad_mesas(self, *args, **kwargs):
        return self.db.consultar_disponibilidad_mesas(*args, **kwargs)

    def finalizar_reserva(self, *args, **kwargs):
        return self.db.finalizar_reserva(*args, **kwargs)
