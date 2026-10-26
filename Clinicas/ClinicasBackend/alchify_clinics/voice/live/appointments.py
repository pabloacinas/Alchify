"""Dependencia mínima de citas para el canal Gemini Live.

Live no utiliza la máquina de estados textual de ``GestorCitas``. Mantener
este contexto pequeño evita cargar dos flujos conversacionales distintos en la
misma llamada y conserva el atributo ``.servicio`` que usan los handlers.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from alchify_clinics.appointments.service import ServicioCitasReal


@dataclass(slots=True)
class LiveAppointmentContext:
    servicio: ServicioCitasReal = field(default_factory=ServicioCitasReal)
