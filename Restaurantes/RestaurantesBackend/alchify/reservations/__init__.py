"""Gestión conversacional, validación y persistencia de reservas.

Los imports son perezosos para que módulos de bajo nivel (por ejemplo la
normalización usada por el repositorio) no inicialicen el gestor completo y
provoquen un ciclo ``repository -> reservations -> service -> repository``.
"""

__all__ = ["GestorReservas", "ServicioReservasReal"]


def __getattr__(name):
    if name == "GestorReservas":
        from .manager import GestorReservas
        return GestorReservas
    if name == "ServicioReservasReal":
        from .service import ServicioReservasReal
        return ServicioReservasReal
    raise AttributeError(name)
