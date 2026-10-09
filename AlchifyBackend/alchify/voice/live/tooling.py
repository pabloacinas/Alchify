"""Contratos estables de las herramientas expuestas a Gemini Live.

Este módulo no ejecuta herramientas. Centraliza los nombres y las categorías
para que el orquestador, el adaptador Gemini y la telefonía no mantengan listas
divergentes de operaciones.
"""

from __future__ import annotations

from enum import StrEnum


class LiveToolName(StrEnum):
    SAVE_OBSERVATIONS = "guardar_observaciones"
    CURRENT_TIME = "consultar_hora_actual"
    VALIDATE_BOOKING_TIME = "validar_fecha_hora_reserva"
    CHECK_AVAILABILITY = "comprobar_disponibilidad"
    PREPARE_RESERVATION = "preparar_reserva"
    CONFIRM_RESERVATION = "confirmar_reserva"
    LOOKUP_RESERVATION = "consultar_reserva"
    PREPARE_MODIFICATION = "preparar_modificacion"
    CONFIRM_MODIFICATION = "confirmar_modificacion"
    PREPARE_CANCELLATION = "preparar_cancelacion"
    CONFIRM_CANCELLATION = "confirmar_cancelacion"
    ABANDON_RESERVATION = "abandonar_gestion_reserva"
    REQUEST_TRANSFER_CONFIRMATION = "solicitar_confirmacion_transferencia"
    TRANSFER_TO_STAFF = "transferir_a_camarero"

    # Comandos internos: nunca se publican en el schema de Gemini.
    CREATE_RESERVATION = "crear_reserva"
    MODIFY_RESERVATION = "modificar_reserva"
    CANCEL_RESERVATION = "cancelar_reserva"


RESERVATION_FLOW_TOOLS = frozenset({
    LiveToolName.VALIDATE_BOOKING_TIME,
    LiveToolName.CHECK_AVAILABILITY,
    LiveToolName.PREPARE_RESERVATION,
    LiveToolName.CONFIRM_RESERVATION,
    LiveToolName.LOOKUP_RESERVATION,
    LiveToolName.PREPARE_MODIFICATION,
    LiveToolName.CONFIRM_MODIFICATION,
    LiveToolName.PREPARE_CANCELLATION,
    LiveToolName.CONFIRM_CANCELLATION,
})

CONFIRMATION_OPERATIONS = {
    LiveToolName.CONFIRM_RESERVATION: "reserva",
    LiveToolName.CONFIRM_MODIFICATION: "modificacion",
    LiveToolName.CONFIRM_CANCELLATION: "cancelacion",
}

TERMINAL_RESERVATION_TOOLS = frozenset({
    LiveToolName.CREATE_RESERVATION,
    LiveToolName.MODIFY_RESERVATION,
    LiveToolName.CANCEL_RESERVATION,
    *CONFIRMATION_OPERATIONS,
})

CONFIRMATION_TOOLS = frozenset(CONFIRMATION_OPERATIONS)


def tool_name(value: str | LiveToolName) -> str:
    """Normaliza una entrada compatible con SDKs que usan strings."""
    return str(value)
