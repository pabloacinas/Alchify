"""Logger por llamada con copia textual para persistir en PostgreSQL."""

import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from alchify.config import Config


class _RestaurantTimeFormatter(logging.Formatter):
    """Guarda instantes UTC explícitos en los logs persistidos."""

    def formatTime(self, record, datefmt=None):
        instante = datetime.fromtimestamp(
            record.created,
            timezone.utc,
        )
        return instante.isoformat(timespec="milliseconds").replace("+00:00", "Z")


class _CallLogBufferHandler(logging.Handler):
    """Conserva el mismo texto formateado que se muestra en la terminal."""

    def __init__(self) -> None:
        super().__init__()
        self._lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self._lines.append(self.format(record))

    def content(self) -> str:
        return "\n".join(self._lines)


class _CallConsoleFilter(logging.Filter):
    """Evita duplicar conversaciones y resultados sensibles en Cloud Logging."""

    _SENSITIVE_MARKERS = (
        "[LIVE] Usuario:",
        "[LIVE] Asistente:",
        "[LIVE] Herramienta",
    )

    def filter(self, record: logging.LogRecord) -> bool:
        if Config.LOG_CALL_CONTENT:
            return True
        message = record.getMessage()
        return not any(marker in message for marker in self._SENSITIVE_MARKERS)


def get_call_logger(telefono, call_suffix=None):
    """Crea un logger de llamada para consola y para la columna ``log_crudo``.

    ``call_suffix`` se mantiene para conservar la compatibilidad de llamadas
    existentes, aunque ya no se crean archivos en ``Logs/``.
    """

    safe_telefono = "".join(c for c in str(telefono or "") if c.isalnum() or c in "+")
    if not safe_telefono:
        safe_telefono = "desconocido"
    call_suffix = call_suffix or datetime.now(
        ZoneInfo(Config.RESTAURANT_TIMEZONE)
    ).strftime("%Y-%m-%d_%H-%M-%S")
    logger = logging.getLogger(f"Call_{safe_telefono}_{call_suffix}")
    logger.setLevel(logging.INFO)

    if logger.hasHandlers():
        logger.handlers.clear()

    formatter = _RestaurantTimeFormatter("[%(asctime)s] %(message)s", datefmt="%H:%M:%S")

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.addFilter(_CallConsoleFilter())
    logger.addHandler(console_handler)

    buffer_handler = _CallLogBufferHandler()
    buffer_handler.setFormatter(formatter)
    logger.addHandler(buffer_handler)
    logger.propagate = False

    return logger


def obtener_log_crudo(logger: logging.Logger) -> str:
    """Devuelve la copia textual íntegra del log asociado a la llamada."""

    for handler in logger.handlers:
        if isinstance(handler, _CallLogBufferHandler):
            return handler.content()
    return ""


def close_call_logger(logger):
    """Vacía y cierra los handlers al terminar una llamada."""

    for handler in list(logger.handlers):
        try:
            handler.flush()
            handler.close()
        finally:
            logger.removeHandler(handler)
