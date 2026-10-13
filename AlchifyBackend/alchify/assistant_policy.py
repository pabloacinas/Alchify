"""Políticas comerciales compartidas por los asistentes conversacionales."""

from __future__ import annotations

from alchify.config import Config
from alchify.restaurant.automation import assistant_group_threshold, booking_notice_minutes


def bloqueo_antelacion_para_voz(resultado: dict) -> dict:
    """Conserva el motivo comercial sin convertirlo en falta de mesas."""
    return {
        "exito": False, "estado": "antelacion_insuficiente", "disponible": False,
        "fecha": resultado.get("fecha"), "hora": resultado.get("hora"),
        "alternativas": resultado.get("alternatives", resultado.get("alternativas", [])),
        "transferencia_disponible": bool(Config.TRANSFER_ENABLED),
    }


def grupo_supera_limite_asistente(personas: int | None) -> bool:
    """Devuelve si la gestión automática debe detenerse para este grupo."""
    limite = assistant_group_threshold()
    return bool(limite and personas is not None and int(personas) >= limite)


def bloqueo_grupo_grande(*, incluir_transferencia: bool = False) -> dict:
    """Contrato seguro: no afirma ni consulta disponibilidad física."""
    respuesta = {
        "estado": "grupo_supera_limite",
        "reserva_valida": True,
        "consulta_realizada": False,
        "limite": assistant_group_threshold(),
        "siguiente_paso": "contactar_restaurante",
    }
    if incluir_transferencia:
        respuesta["transferencia_disponible"] = bool(Config.TRANSFER_ENABLED)
    return respuesta
