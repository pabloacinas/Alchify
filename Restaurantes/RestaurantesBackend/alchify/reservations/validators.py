"""Validadores puros compartidos por reservas conversacionales y Gemini Live."""

from datetime import datetime
from zoneinfo import ZoneInfo

from alchify.config import Config
from alchify.timezones import local_start
from alchify.restaurant.runtime import get_restaurant_config
from alchify.restaurant.schedule import is_open_day, is_service_open


def _ahora_restaurante(ahora: datetime | None = None) -> datetime:
    """Devuelve la hora actual en la zona del restaurante.

    Los procesos Docker usan UTC por defecto; las reglas de una reserva deben
    compararse siempre contra la hora de la sala, no contra la del servidor.
    Un valor sin zona se interpreta deliberadamente como hora local del local,
    que conserva el contrato de los tests y de los adaptadores existentes.
    """
    zona = ZoneInfo(Config.RESTAURANT_TIMEZONE)
    if ahora is None:
        return datetime.now(zona)
    if ahora.tzinfo is None:
        return ahora
    return ahora.astimezone(zona)


def minutos_desde_hora(hora):
    horas, minutos = map(int, str(hora).split(":"))
    return horas * 60 + minutos


def hora_en_horario_cocina(hora, fecha=None):
    try:
        parsed_time = datetime.strptime(str(hora), "%H:%M").time()
        service_date = fecha or _ahora_restaurante().date()
        if isinstance(service_date, str):
            service_date = datetime.strptime(service_date, "%Y-%m-%d").date()
        return is_service_open(service_date, parsed_time, "kitchen")
    except (TypeError, ValueError):
        return False


def fecha_es_abierta(fecha, formato="%d/%m/%Y"):
    try:
        return is_open_day(datetime.strptime(fecha, formato).date(), "kitchen")
    except (TypeError, ValueError):
        return True


def validar_personas(personas):
    try:
        valor = int(personas)
    except (TypeError, ValueError):
        return False, "El número de personas proporcionado no es numérico."
    if valor <= 0:
        return False, "El número de personas debe ser un entero mayor que cero (mínimo 1 persona)."
    if Config.ALCHIFY_MODE == "integrated":
        return True, valor
    max_party_size = get_restaurant_config().max_party_size
    if valor > max_party_size:
        return False, f"Para grupos mayores a {max_party_size} personas por favor consulta directamente con gerencia del restaurante."
    return True, valor


def normalizar_ubicacion(ubicacion):
    if ubicacion is None:
        return None
    valor = str(ubicacion).lower().strip()
    if Config.ALCHIFY_MODE == "integrated":
        return {"id": valor, "nombre": str(ubicacion).strip()} if valor else None
    return next((opcion for opcion in get_restaurant_config().locations if opcion["id"] == valor or opcion["nombre"].lower() == valor), None)


_NOMBRES_GENERICOS_RESERVA = frozenset({
    "cliente", "usuario", "titular", "invitado", "anonimo", "anónimo",
    "sin nombre", "desconocido", "indefinido", "null", "none",
})


def validar_nombre_titular(nombre):
    """Acepta únicamente un nombre concreto, nunca un marcador del modelo."""
    limpio = " ".join(str(nombre or "").split())
    if not limpio or limpio.casefold() in _NOMBRES_GENERICOS_RESERVA:
        return False, None
    return True, limpio


def validar_fecha_live(fecha_iso, ahora=None):
    """Valida una fecha de reserva antes de solicitar el resto de datos."""
    if not fecha_iso:
        return False, "Falta la fecha por especificar."
    try:
        fecha = datetime.strptime(fecha_iso, "%Y-%m-%d")
    except (TypeError, ValueError):
        return False, "El formato de fecha no es válido (debe ser YYYY-MM-DD)."

    ahora = _ahora_restaurante(ahora)
    if fecha.date() < ahora.date():
        return False, "No se pueden tramitar ni comprobar reservas en fechas pasadas."
    if Config.ALCHIFY_MODE != "integrated" and not fecha_es_abierta(fecha_iso, "%Y-%m-%d"):
        return False, "El local está cerrado ese día."
    return True, fecha


def validar_fecha_hora_live(fecha_iso, hora, ahora=None, *, explicit_meridiem=None):
    """Valida una hora canónica sin reinterpretar una meridiana explícita."""
    if not hora:
        return False, "Falta la hora por especificar."
    ok_fecha, fecha_o_error = validar_fecha_live(fecha_iso, ahora)
    if not ok_fecha:
        return False, fecha_o_error

    fecha = fecha_o_error
    try:
        horas, minutos = map(int, str(hora).split(":"))
    except (TypeError, ValueError):
        return False, "El formato de hora no es válido (debe ser HH:MM)."

    ahora = _ahora_restaurante(ahora)
    meridiem = str(explicit_meridiem or "").casefold()
    if meridiem in {"am", "pm"}:
        if not 1 <= horas <= 12:
            return False, f"La hora indicada con {meridiem.upper()} no es válida."
        if meridiem == "am" and horas == 12:
            horas = 0
        elif meridiem == "pm" and horas < 12:
            horas += 12
    # Sólo una hora sin AM/PM puede conservar la compatibilidad de inferir PM
    # desde el horario del restaurante.
    if Config.ALCHIFY_MODE != "integrated" and not meridiem and not hora_en_horario_cocina(f"{horas:02d}:{minutos:02d}", fecha.date()) and 1 <= horas <= 11:
        candidata = horas + 12
        if hora_en_horario_cocina(f"{candidata:02d}:{minutos:02d}", fecha.date()):
            horas = candidata
    hora_corregida = f"{horas:02d}:{minutos:02d}"
    if fecha.date() == ahora.date() and minutos_desde_hora(hora_corregida) <= ahora.hour * 60 + ahora.minute:
        return False, "La hora indicada para hoy ya ha transcurrido."
    if Config.ALCHIFY_MODE != "integrated" and not hora_en_horario_cocina(hora_corregida, fecha.date()):
        return False, "La hora está fuera del horario de apertura."
    try:
        local_start(fecha.date(), datetime.strptime(hora_corregida, "%H:%M").time(), ZoneInfo(get_restaurant_config().timezone))
    except ValueError as error:
        return False, str(error)
    return True, hora_corregida
