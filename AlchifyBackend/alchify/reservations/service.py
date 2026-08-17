"""Servicios de persistencia y operaciones de reserva."""

from datetime import datetime

from alchify.database.repository import PostgresRepository


class ServicioReservasReal:
    """Adaptador de la máquina conversacional a la base de datos."""

    def __init__(self):
        self.db = PostgresRepository()

    @staticmethod
    def normalizar_fecha(fecha_str):
        try:
            return datetime.strptime(fecha_str, "%d/%m/%Y").strftime("%Y-%m-%d")
        except Exception:
            return fecha_str
