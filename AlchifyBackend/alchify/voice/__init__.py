"""Módulo de voz de Alchi Burger: interacción en tiempo real mediante Gemini Live."""

__all__ = ["iniciar_bucle_voz_live"]


def iniciar_bucle_voz_live(*args, **kwargs):
    """Carga el audio local sólo cuando se solicita el modo de terminal."""
    from .live.local_loop import iniciar_bucle_voz_live as iniciar

    return iniciar(*args, **kwargs)
