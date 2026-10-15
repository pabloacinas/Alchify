"""Shared notes contract for requests, staff forms and conversational tools."""

MAX_OBSERVATIONS_LENGTH = 1000
UNSET = object()


def normalize_observations(value: str | None) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Las observaciones deben ser texto o null.")
    value = value.strip()
    if len(value) > MAX_OBSERVATIONS_LENGTH:
        raise ValueError("Las observaciones no pueden superar 1000 caracteres.")
    return value or None
