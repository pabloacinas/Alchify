"""Manual approval is independent of application access and service providers."""

from alchify.config import Config

AUTOMATED_ORIGINS = frozenset({"voz", "whatsapp", "asistente_textual"})


def requires_restaurant_confirmation(origin: str = "voz") -> bool:
    return (
        Config.ALCHIFY_MODE == "complete"
        and Config.RESERVATIONS_REQUIRE_CONFIRMATION
        and origin in AUTOMATED_ORIGINS
    )
