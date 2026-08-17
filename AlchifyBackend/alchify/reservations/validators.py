"""Validadores puros compartidos por reservas conversacionales y Gemini Live."""

from datetime import datetime

from restaurant.config import LOCATIONS, MAX_PARTY_SIZE
from restaurant.schedule import load_schedule


def minutos_desde_hora(hora):
    horas, minutos = map(int, str(hora).split(":"))
    return horas * 60 + minutos


def hora_en_horario_cocina(hora):
    try:
        valor = minutos_desde_hora(hora)
        return any(
            minutos_desde_hora(inicio) <= valor <= minutos_desde_hora(fin)
            for inicio, fin in load_schedule().kitchen_periods
        )
    except (TypeError, ValueError):
        return False


def fecha_es_abierta(fecha, formato="%d/%m/%Y"):
    try:
        return datetime.strptime(fecha, formato).weekday() not in load_schedule().closed_weekdays
    except (TypeError, ValueError):
        return True


def validar_personas(personas):
    try:
        valor = int(personas)
    except (TypeError, ValueError):
        return False, "El número de personas proporcionado no es numérico."
    if valor <= 0:
        return False, "El número de personas debe ser un entero mayor que cero (mínimo 1 persona)."
    if valor > MAX_PARTY_SIZE:
        return False, f"Para grupos mayores a {MAX_PARTY_SIZE} personas por favor consulta directamente con gerencia del restaurante."
    return True, valor


def normalizar_ubicacion(ubicacion):
    if ubicacion is None:
        return None
    valor = str(ubicacion).lower().strip()
    return next((opcion for opcion in LOCATIONS if opcion["id"] == valor or opcion["nombre"].lower() == valor), None)


def validar_fecha_live(fecha_iso, ahora=None):
    """Valida una fecha de reserva antes de solicitar el resto de datos."""
    if not fecha_iso:
        return False, "Falta la fecha por especificar."
    try:
        fecha = datetime.strptime(fecha_iso, "%Y-%m-%d")
    except (TypeError, ValueError):
        return False, "El formato de fecha no es válido (debe ser YYYY-MM-DD)."

    ahora = ahora or datetime.now()
    if fecha.date() < ahora.date():
        return False, "No se pueden tramitar ni comprobar reservas en fechas pasadas."
    if not fecha_es_abierta(fecha_iso, "%Y-%m-%d"):
        return False, "Error: El local está cerrado ese día. Consulta tu contexto (el horario del local) para indicarle al cliente los días de apertura en formato natural y coloquial."
    return True, fecha


def validar_fecha_hora_live(fecha_iso, hora, ahora=None):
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

    ahora = ahora or datetime.now()
    if not hora_en_horario_cocina(f"{horas:02d}:{minutos:02d}") and 1 <= horas <= 11:
        candidata = horas + 12
        if hora_en_horario_cocina(f"{candidata:02d}:{minutos:02d}"):
            horas = candidata
    hora_corregida = f"{horas:02d}:{minutos:02d}"
    if fecha.date() == ahora.date() and minutos_desde_hora(hora_corregida) <= ahora.hour * 60 + ahora.minute:
        return False, "Error: La hora indicada para hoy ya ha transcurrido. Explícale explícitamente al cliente que no es posible hacer la reserva para esa hora porque ya ha pasado, y ofrécele reservar para otro día o para una hora futura válida."
    if not hora_en_horario_cocina(hora_corregida):
        return False, "Error: La hora está fuera del horario de apertura. Consulta tu contexto (horario del restaurante) para indicarle al cliente las horas válidas usando formato natural y coloquial (ej. 'las once de la noche' en lugar de 'las 23:00')."
    return True, hora_corregida
