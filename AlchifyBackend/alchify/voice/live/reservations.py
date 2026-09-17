"""Dependencia mínima de reservas para el canal Gemini Live.

Live no utiliza la máquina de estados textual de ``GestorReservas``. Mantener
este contexto pequeño evita cargar dos flujos conversacionales distintos en la
misma llamada y conserva el atributo ``.servicio`` que usan los handlers.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from alchify.reservations.service import ServicioReservasReal


@dataclass(slots=True)
class LiveReservationContext:
    servicio: ServicioReservasReal = field(default_factory=ServicioReservasReal)
