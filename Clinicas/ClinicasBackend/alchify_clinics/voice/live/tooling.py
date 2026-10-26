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
    VALIDATE_BOOKING_TIME = "validar_fecha_hora_cita"
    CHECK_AVAILABILITY = "comprobar_disponibilidad"
    PREPARE_APPOINTMENT = "preparar_cita"
    CONFIRM_APPOINTMENT = "confirmar_cita"
    LOOKUP_APPOINTMENT = "consultar_cita"
    PREPARE_MODIFICATION = "preparar_modificacion"
    CONFIRM_MODIFICATION = "confirmar_modificacion"
    PREPARE_CANCELLATION = "preparar_cancelacion"
    CONFIRM_CANCELLATION = "confirmar_cancelacion"
    ABANDON_APPOINTMENT = "abandonar_gestion_cita"
    REQUEST_TRANSFER_CONFIRMATION = "solicitar_confirmacion_transferencia"
    TRANSFER_TO_STAFF = "transferir_a_recepcion"

    # Comandos internos: nunca se publican en el schema de Gemini.
    CREATE_APPOINTMENT = "crear_cita"
    MODIFY_APPOINTMENT = "modificar_cita"
    CANCEL_APPOINTMENT = "cancelar_cita"


APPOINTMENT_FLOW_TOOLS = frozenset(
    {
        LiveToolName.VALIDATE_BOOKING_TIME,
        LiveToolName.CHECK_AVAILABILITY,
        LiveToolName.PREPARE_APPOINTMENT,
        LiveToolName.CONFIRM_APPOINTMENT,
        LiveToolName.LOOKUP_APPOINTMENT,
        LiveToolName.PREPARE_MODIFICATION,
        LiveToolName.CONFIRM_MODIFICATION,
        LiveToolName.PREPARE_CANCELLATION,
        LiveToolName.CONFIRM_CANCELLATION,
    }
)

CONFIRMATION_OPERATIONS = {
    LiveToolName.CONFIRM_APPOINTMENT: "cita",
    LiveToolName.CONFIRM_MODIFICATION: "modificacion",
    LiveToolName.CONFIRM_CANCELLATION: "cancelacion",
}

TERMINAL_APPOINTMENT_TOOLS = frozenset(
    {
        LiveToolName.CREATE_APPOINTMENT,
        LiveToolName.MODIFY_APPOINTMENT,
        LiveToolName.CANCEL_APPOINTMENT,
        *CONFIRMATION_OPERATIONS,
    }
)

CONFIRMATION_TOOLS = frozenset(CONFIRMATION_OPERATIONS)


def tool_name(value: str | LiveToolName) -> str:
    """Normaliza una entrada compatible con SDKs que usan strings."""
    return str(value)
