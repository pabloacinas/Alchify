"""Manual approval is independent of application access and service providers."""

from alchify.config import Config
from alchify.restaurant.confirmation import confirmation_required

AUTOMATED_ORIGINS = frozenset({"voz", "whatsapp", "asistente_textual"})


def requires_restaurant_confirmation(origin: str = "voz") -> bool:
    return (
        Config.ALCHIFY_MODE == "complete"
        and origin in AUTOMATED_ORIGINS
        and confirmation_required()
    )
