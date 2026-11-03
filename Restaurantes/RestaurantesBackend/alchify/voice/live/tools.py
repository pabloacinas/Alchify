import json
from datetime import datetime
from zoneinfo import ZoneInfo
from google.genai import types

from alchify.config import Config
from alchify.reservations.policy import requires_restaurant_confirmation
from alchify.assistant_policy import bloqueo_antelacion_para_voz
from alchify.messaging.service import canal_para_cliente
from alchify.reservations.normalization import nombre_coincide
from alchify.reservations.validators import (
    fecha_es_abierta,
    normalizar_ubicacion,
    validar_nombre_titular,
    validar_fecha_live as _validar_fecha,
    validar_fecha_hora_live as _validar_fecha_y_hora,
    validar_personas as _validar_personas,
)
from alchify.restaurant.runtime import get_restaurant_config
from alchify.voice.live.tooling import LiveToolName


_WEEKDAY_NAMES = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_WEEKDAY_INDEXES = {
    "lunes": 0,
    "martes": 1,
    "miercoles": 2,
    "miércoles": 2,
    "jueves": 3,
    "viernes": 4,
    "sabado": 5,
    "sábado": 5,
    "domingo": 6,
}


def _weekday_for_iso_date(fecha_iso: str) -> tuple[int, str] | None:
    """Devuelve el día de la semana canónico de una fecha ISO válida."""
    try:
        weekday = datetime.strptime(fecha_iso, "%Y-%m-%d").weekday()
    except (TypeError, ValueError):
        return None
    return weekday, _WEEKDAY_NAMES[weekday]


def validar_fecha_disponibilidad(
    fecha_iso: str | None,
    dia_semana_indicado: str | None = None,
    *,
    solo_cierre: bool = False,
) -> dict | None:
    """Devuelve un bloqueo de calendario sin exigir el resto de la reserva."""
    fecha_iso = str(fecha_iso or "").strip()
    if not fecha_iso or fecha_iso.lower() in {
        "null", "none", "indefinida", "desconocida", "0000-00-00", "empty",
    }:
        return None

    weekday = _weekday_for_iso_date(fecha_iso)
    dia_semana_indicado = str(dia_semana_indicado or "").strip().casefold()
    if weekday and dia_semana_indicado:
        weekday_indicado = _WEEKDAY_INDEXES.get(dia_semana_indicado)
        if weekday_indicado is None or weekday_indicado != weekday[0]:
            return {
                "estado": "fecha_ambigua",
                "reserva_valida": False,
                "razon": "El día de la semana indicado no coincide con la fecha solicitada.",
                "fecha_solicitada": fecha_iso,
                "dia_semana_indicado": dia_semana_indicado,
                "dia_semana_calculado": weekday[1],
                "instruccion": "Pide al cliente que confirme cuál de las dos fechas quería. No informes todavía de disponibilidad ni de cierre.",
            }

    if solo_cierre:
        if weekday is None or fecha_es_abierta(fecha_iso, "%Y-%m-%d"):
            return None
        return {
            "estado": "fecha_invalida",
            "reserva_valida": False,
            "razon": "El local está cerrado ese día.",
            "fecha_solicitada": fecha_iso,
            "dia_semana_calculado": weekday[1],
        }

    ok_fecha, fecha_o_error = _validar_fecha(fecha_iso)
    if ok_fecha:
        return None
    fecha_actual = datetime.now(
        ZoneInfo(Config.RESTAURANT_TIMEZONE)
    ).strftime("%Y-%m-%d")
    return {
        "estado": "fecha_invalida",
        "reserva_valida": False,
        "razon": fecha_o_error,
        "fecha_solicitada": fecha_iso,
        "dia_semana_calculado": weekday[1] if weekday else None,
        "fecha_actual": fecha_actual,
    }


def _locations():
    return get_restaurant_config().locations


def _provider_location(value):
    if not value:
        return None
    if Config.ALCHIFY_MODE == "integrated":
        opaque = str(value).strip()
        return {"id": opaque, "nombre": opaque} if opaque else None
    return normalizar_ubicacion(value)


def _reservation_service(source):
    """Acepta el contexto Live, el gestor legado o el servicio directamente."""
    return getattr(source, "servicio", source)


def consultar_hora_actual() -> dict:
    """Devuelve la fecha y hora autoritativas del restaurante activo."""
    config = get_restaurant_config()
    now = datetime.now(ZoneInfo(config.timezone))
    return {
        "fecha": now.strftime("%Y-%m-%d"),
        "hora": now.strftime("%H:%M"),
        "dia": ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")[now.weekday()],
        "zona_horaria": config.timezone,
    }

def obtener_herramientas_live():
    """Devuelve los contratos estructurados del flujo Live de reservas."""
    location_names = " o ".join(item["nombre"] for item in _locations())
    tools = _obtener_herramientas_live(location_names)
    from alchify.pedidos.conversation import declaraciones_pedidos
    declarations = declaraciones_pedidos()
    return [*tools, types.Tool(function_declarations=declarations)] if declarations else tools


def _obtener_herramientas_live(location_names):
    """Contratos estructurados; ninguna herramienta prescribe una locución."""
    disponibilidad_schema = {
        "type": "object",
        "properties": {
            "fecha": {
                "type": "string",
                "minLength": 1,
                "description": "Fecha YYYY-MM-DD obtenida de la conversación; nunca inferir ni completar por defecto",
            },
            "dia_semana_indicado": {
                "type": "string",
                "minLength": 1,
                "description": (
                    "Día de la semana asociado a fecha (lunes a domingo). Debe ser el día que "
                    "el cliente indicó o, si solo dijo una fecha, el día calculado para esa fecha. "
                    "Si el cliente dio un día y un número de fecha incompatibles, no llames a esta "
                    "herramienta: pide aclaración."
                ),
            },
            "hora": {
                "type": "string",
                "minLength": 1,
                "description": (
                    "Hora técnica HH:MM obtenida de la conversación, solo para ejecutar la herramienta. "
                    "Nunca inferir una hora típica y nunca verbalizar este valor al cliente; para hablar "
                    "usa siempre hora_para_voz o una expresión natural equivalente."
                ),
            },
            "personas": {
                "type": "integer",
                "minimum": 1,
                "description": "Total de comensales interpretado a partir de la conversación completa, incluidas sumas y correcciones; aclarar una ambigüedad relevante y no inventar datos",
            },
            "ubicacion": {
                "type": "string",
                "minLength": 1,
                "description": f"Zona elegida en la conversación ({location_names}); nunca escoger una por defecto",
            },
        },
        "required": ["fecha", "dia_semana_indicado", "hora", "personas", "ubicacion"],
    }
    reserva_schema = {
        "type": "object",
        "properties": {
            **disponibilidad_schema["properties"],
            "nombre": {"type": "string", "description": "Nombre real dicho expresamente por el cliente; nunca uses Cliente, Usuario ni un valor inventado"},
            "telefono": {"type": "string", "description": "Solo si el cliente dicta explícitamente un teléfono alternativo; omitir para usar automáticamente el número desde el que llama"},
            "observaciones": {"type": "string", "description": "Resumen completo de necesidades relevantes confirmadas para esta reserva; no inventar ni preguntar por rutina", "maxLength": 1000},
        },
    }
    modificar_schema = {
        "type": "object",
        "properties": {
            "codigo": {"type": "string", "description": "Código actual de la reserva"},
            "observaciones": reserva_schema["properties"]["observaciones"],
            "fecha": {"type": "string", "description": "Nueva fecha YYYY-MM-DD; omitir si no cambia"},
            "hora": {
                "type": "string",
                "description": (
                    "Nueva hora técnica HH:MM, solo para ejecutar la herramienta; omitir si no cambia. "
                    "Nunca verbalizar este valor al cliente."
                ),
            },
            "personas": {"type": "integer", "description": "Nuevo número; omitir si no cambia"},
            "ubicacion": {"type": "string", "description": f"Nueva zona ({location_names}); omitir si no cambia"},
        },
        "required": ["codigo"],
    }
    confirmar_schema = {
        "type": "object",
        "properties": {},
    }
    declaraciones = [
        types.FunctionDeclaration(
            name=LiveToolName.CURRENT_TIME,
            description=(
                "Devuelve la fecha y hora actuales del restaurante. Úsala solo si el cliente "
                "pregunta expresamente por la fecha, el día o la hora actuales, o para convertir "
                "una referencia temporal explícita como hoy o mañana en una fecha de reserva. "
                "Al resolver una fecha relativa, el resultado es interno: no anuncies la hora, "
                "la fecha ni el día actuales. La hora actual no es la hora de la reserva; si el cliente "
                "no ha indicado una hora de llegada, pregúntala y espera su respuesta. "
                "No la invoques ante ruido, audio dudoso, muletillas, "
                "asentimientos o pausas."
            ),
            parameters_json_schema={"type": "object", "properties": {}},
        ),
        types.FunctionDeclaration(
            name=LiveToolName.VALIDATE_BOOKING_TIME,
            description=(
                "Solo para reservas NUEVAS en modos locales: valida la fecha en cuanto se conoce, "
                "y vuelve a validar cuando se conoce o cambia la hora, ANTES de pedir personas o zona. "
                "Recibe solo datos temporales aportados por el cliente; no exige personas ni zona. "
                "Si el cliente no ha indicado una hora, OMITE hora y valida solo la fecha; después "
                "pregunta la hora y espera su respuesta. «Hoy para cuatro» o «para comer hoy» no "
                "aportan una hora: no uses las 14:00, la hora actual ni el inicio de cocina por defecto. "
                "No consulta mesas ni verifica alternativas. Un resultado temporal válido permite "
                "seguir recogiendo datos, nunca anunciar disponibilidad. No la uses para modificar "
                "o cancelar reservas ni en modo integrado."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "fecha": disponibilidad_schema["properties"]["fecha"],
                    "dia_semana_indicado": disponibilidad_schema["properties"]["dia_semana_indicado"],
                    "hora": {
                        "type": "string",
                        "description": (
                            "Hora de llegada HH:MM indicada o elegida por el cliente. Opcional: "
                            "OMITIR si aún no la ha aportado; no deducirla de comer/cenar, "
                            "del horario de cocina ni de consultar_hora_actual."
                        ),
                    },
                },
                "required": ["fecha", "dia_semana_indicado"],
            },
        ),
        types.FunctionDeclaration(
            name=LiveToolName.CHECK_AVAILABILITY,
            description=(
                "Comprueba mesas únicamente cuando fecha, hora, comensales y zona ya proceden "
                "de la conversación. La zona debe ser una elección explícita del cliente; conocer "
                "la lista de zonas no permite escoger una por defecto. En una reserva nueva, si falta "
                "cualquiera, pregunta por él y "
                "no invoques esta herramienta. Si ya existe una modificación activa sobre una "
                "reserva identificada, los datos que el cliente no haya cambiado se conservan de "
                "esa reserva: no vuelvas a pedir nombre, teléfono ni una zona que siga siendo la "
                "misma. Incluye siempre dia_semana_indicado y asegúrate de que coincide con fecha; "
                "si el cliente expresó referencias temporales contradictorias, pide que las aclare "
                "antes. Está prohibido rellenar campos con valores supuestos o típicos."
            ),
            parameters_json_schema=disponibilidad_schema,
        ),
        types.FunctionDeclaration(
            name=LiveToolName.PREPARE_RESERVATION,
            description=(
                "Valida todos los datos y prepara un resumen estructurado para una reserva nueva. "
                "Solo puedes invocarla cuando el cliente haya dicho explícitamente el nombre "
                "del titular en esta conversación. «A nombre de», «me llamo» o una respuesta "
                "incompleta no aportan un nombre: vuelve a preguntarlo y espera otra respuesta. "
                "Nunca completes ni inventes un nombre, ni propongas uno para que lo confirme. "
                "No crea la reserva. No la uses para continuar una modificación de una reserva ya "
                "identificada; en ese caso usa preparar_modificacion. Cada llamada telefónica admite una sola alta."
            ),
            parameters_json_schema=reserva_schema,
        ),
        types.FunctionDeclaration(
            name=LiveToolName.CONFIRM_RESERVATION,
            description=(
                "Confirma la última propuesta presentada. Úsala sin argumentos solo en el turno "
                "posterior a una aceptación clara de toda la propuesta. Si el cliente añade o corrige "
                "un dato u observación, pregunta algo o introduce una condición, actualiza y vuelve a "
                "presentar la propuesta: no confirmes en ese mismo turno aunque también diga que sí. "
                "Si el cliente pide reconfirmar la reserva ya tramitada en esta llamada, úsala para consultar su estado."
            ),
            parameters_json_schema=confirmar_schema,
        ),
        types.FunctionDeclaration(
            name=LiveToolName.LOOKUP_RESERVATION,
            description=(
                "Busca reservas activas por código, nombre o teléfono. Puede combinar "
                "nombre y teléfono para identificar con seguridad a una persona. El servidor "
                "usa automáticamente el número desde el que llama el cliente: omite telefono "
                "salvo que dicte expresamente un número alternativo."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "codigo": {"type": "string"},
                    "nombre": {"type": "string"},
                    "telefono": {
                        "type": "string",
                        "description": "Solo un teléfono alternativo dictado por el cliente; omitir para buscar automáticamente por el número desde el que llama",
                    },
                },
            },
        ),
        types.FunctionDeclaration(
            name=LiveToolName.PREPARE_MODIFICATION,
            description=(
                "Prepara los cambios de una reserva y conserva tanto los campos originales como "
                "los cambios ya propuestos que se omitan en llamadas posteriores. Puede usarse "
                "varias veces mientras el cliente termina de concretar la modificación. No modifica nada. "
                "Omite codigo si el cliente se refiere a la reserva que ya se tramitó en esta llamada."
            ),
            parameters_json_schema=modificar_schema,
        ),
        types.FunctionDeclaration(
            name=LiveToolName.CONFIRM_MODIFICATION,
            description="Aplica la última modificación preparada, sin argumentos, tras la aceptación clara del cliente.",
            parameters_json_schema=confirmar_schema,
        ),
        types.FunctionDeclaration(
            name=LiveToolName.PREPARE_CANCELLATION,
            description=(
                "Prepara el resumen de la reserva que se quiere cancelar. No cancela nada. "
                "Omite codigo si el cliente se refiere a la reserva que ya se tramitó en esta llamada."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {"codigo": {"type": "string"}},
            },
        ),
        types.FunctionDeclaration(
            name=LiveToolName.CONFIRM_CANCELLATION,
            description="Cancela la última propuesta presentada, sin argumentos, tras la aceptación clara del cliente.",
            parameters_json_schema=confirmar_schema,
        ),
        types.FunctionDeclaration(
            name=LiveToolName.ABANDON_RESERVATION,
            description="Cierra la gestión pendiente solo si el cliente ha indicado claramente que ya no quiere continuarla.",
            parameters_json_schema={"type": "object", "properties": {}},
        ),
    ]
    if Config.ALCHIFY_MODE == "complete":
        declaraciones.append(types.FunctionDeclaration(
            name=LiveToolName.SAVE_OBSERVATIONS,
            description=("Guarda silenciosamente el resumen completo actualizado de necesidades confirmadas "
                "para la gestión activa o la reserva recién guardada en esta llamada. Puede usarse antes "
                "de preparar la propuesta y después de confirmar. Conserva otras necesidades vigentes, "
                "elimina las corregidas y no inventes ninguna. Texto vacío borra las observaciones. "
                "No anuncia el guardado ni cambia mesas, horario, código o comprobante."),
            parameters_json_schema={"type": "object", "properties": {
                "observaciones": {"type": "string", "maxLength": 1000}}, "required": ["observaciones"]},
        ))
    if Config.TRANSFER_ENABLED:
        declaraciones.extend([
            types.FunctionDeclaration(
                name=LiveToolName.REQUEST_TRANSFER_CONFIRMATION,
                description="Herramienta opcional para preparar la pregunta de aceptación de transferencia. No transfiere ni es un requisito para transferir tras la aceptación del cliente.",
                parameters_json_schema={"type": "object", "properties": {}},
            ),
            types.FunctionDeclaration(
                name=LiveToolName.TRANSFER_TO_STAFF,
                description="Inicia la transferencia al personal cuando el cliente la haya pedido o aceptado claramente en la conversación. Indica confirmado_por_cliente=true solo ante esa aceptación. No requiere una herramienta preparatoria. Anuncia que vas a transferir únicamente si devuelve exito=true.",
                parameters_json_schema={
                    "type": "object",
                    "properties": {
                        "motivo": {"type": "string"},
                        "confirmado_por_cliente": {"type": "boolean"},
                    },
                    "required": ["motivo", "confirmado_por_cliente"],
                },
            ),
        ])
    return [types.Tool(function_declarations=declaraciones)]

def ejecutar_herramienta_live(nombre: str, args: dict, reservation_source) -> dict:
    """
    Ejecuta la herramienta sobre el contexto o servicio de reservas recibido.
    Devuelve un diccionario que será convertido a JSON para Gemini Live.
    """
    if nombre == "consultar_hora_actual":
        return consultar_hora_actual()

    db = _reservation_service(reservation_source)

    if nombre == LiveToolName.VALIDATE_BOOKING_TIME:
        if Config.ALCHIFY_MODE == "integrated":
            return {"estado": "validacion_no_aplicable", "consulta_realizada": False}
        fecha = str(args.get("fecha") or "").strip()
        if not fecha or fecha.lower() in {"null", "none", "indefinida", "desconocida", "0000-00-00", "empty"}:
            return {"estado": "datos_incompletos", "datos_faltantes": ["fecha"], "consulta_realizada": False}
        bloqueo = validar_fecha_disponibilidad(fecha, args.get("dia_semana_indicado"))
        if bloqueo:
            return {**bloqueo, "consulta_realizada": False}
        hora = args.get("hora")
        if hora:
            ok, hora_o_error = _validar_fecha_y_hora(fecha, hora)
            if not ok:
                hora_o_error = str(hora_o_error).replace("fuera del horario de apertura", "fuera del horario de cocina")
                return {"estado": "hora_invalida", "razon": hora_o_error, "consulta_realizada": False}
            bloqueo = db.validar_antelacion_nueva_reserva(fecha, hora_o_error, origen="voz")
            if bloqueo:
                return {**bloqueo_antelacion_para_voz(bloqueo), "consulta_realizada": False}
        return {"estado": "fecha_hora_admisible" if hora else "fecha_admisible", "consulta_realizada": False}
    
    if nombre == "comprobar_disponibilidad":
        fecha_iso = str(args.get("fecha") or "").strip()
        dia_semana_indicado = str(args.get("dia_semana_indicado") or "").strip().casefold()
        hora = str(args.get("hora") or "").strip()
        personas = args.get("personas")
        ubicacion = args.get("ubicacion")
        
        faltantes = []
        if not fecha_iso or fecha_iso.lower() in ["null", "none", "indefinida", "desconocida", "0000-00-00", "empty"]:
            faltantes.append("la fecha")
            fecha_iso = None
        else:
            bloqueo_fecha = validar_fecha_disponibilidad(fecha_iso, dia_semana_indicado)
            if bloqueo_fecha:
                return bloqueo_fecha
        if not hora or hora.lower() in ["null", "none", "indefinida", "desconocida", "empty"]:
            faltantes.append("la hora")
            hora = None
        if personas is None or str(personas).strip().lower() in ["null", "none", "empty", "0", ""]:
            faltantes.append("el número de comensales")
            personas = None
        if Config.ALCHIFY_MODE != "integrated" and (not ubicacion or ubicacion.lower() in ["null", "none", "indefinida", "desconocida", "empty"]):
            faltantes.append("la ubicación en el local (" + " o ".join(u["nombre"].lower() for u in _locations()) + ")")
            ubicacion = None

        # La fecha y la hora ya permiten rechazar una reserva pasada. Debe
        # hacerse antes de pedir el resto de datos: de otro modo el modelo
        # confunde «faltan datos» con «no hay disponibilidad».
        if fecha_iso and hora:
            ok_fh, val_fh = _validar_fecha_y_hora(fecha_iso, hora)
            if not ok_fh:
                hora_pasada = "ya ha transcurrido" in str(val_fh).lower()
                return {
                    "estado": "fecha_hora_pasada" if hora_pasada else "hora_invalida",
                    "reserva_valida": False,
                    "razon": val_fh,
                }
            hora = val_fh
            
        if faltantes:
            return {
                "estado": "datos_incompletos",
                "reserva_valida": True,
                "datos_faltantes": faltantes,
            }
        
        ok_pers, val_pers = _validar_personas(personas)
        if not ok_pers:
            return {"disponible": False, "razon": val_pers}
        
        try:
            ubicacion_normalizada = _provider_location(ubicacion)
            ubi_id = ubicacion_normalizada["id"] if ubicacion_normalizada else None
                    
            if Config.ALCHIFY_MODE != "integrated" and not ubi_id:
                return {
                    "estado": "ubicacion_invalida",
                    "reserva_valida": False,
                    "razon": f"La ubicación '{ubicacion}' no es válida. Las opciones son: " + ", ".join(u["nombre"] for u in _locations()),
                }

            if requires_restaurant_confirmation("voz"):
                return {
                    "estado": "solicitud_admisible",
                    "disponible": True,
                    "requiere_confirmacion_restaurante": True,
                }

            check = db.consultar_disponibilidad_reservas(
                fecha_iso, hora, val_pers,
                ubicacion_id=ubi_id,
                origen="voz",
            )
            if check.get("reason") == "antelacion_insuficiente":
                return bloqueo_antelacion_para_voz(check)
            if check.get("error"):
                return {"estado": check["error"], "disponible": False, "razon": check.get("reason"), "resultado_incierto": check.get("uncertain", False)}
            if check.get("available"):
                return {"estado": "disponible", "disponible": True}
            
            alternativas = check.get("alternatives") or []
            return {
                "estado": "sin_disponibilidad",
                "disponible": False,
                "razon": f"No hay mesas libres a esa hora en {ubicacion}.",
                "alternativas": alternativas,
            }
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "crear_reserva":
        fecha_iso = args.get("fecha")
        hora = args.get("hora")
        personas = args.get("personas")
        ubicacion = args.get("ubicacion")
        nombre = args.get("nombre")
        telefono = args.get("telefono")
        observaciones = args.get("observaciones")
        
        ok_pers, val_pers = _validar_personas(personas)
        if not ok_pers:
            return {"exito": False, "razon": val_pers}
        
        ok_fh, val_fh = _validar_fecha_y_hora(fecha_iso, hora)
        if not ok_fh:
            return {"exito": False, "razon": val_fh}
        hora = val_fh  # Hora corregida AM→PM si aplica
        
        ubicacion_normalizada = _provider_location(ubicacion)
        ubi_id = ubicacion_normalizada["id"] if ubicacion_normalizada else None
                    
        if Config.ALCHIFY_MODE != "integrated" and not ubi_id:
            return {"exito": False, "razon": f"La ubicación '{ubicacion}' no es válida o no fue proporcionada. Las opciones son: " + ", ".join(u["nombre"] for u in _locations())}
        
        nombre_valido, nombre_limpio = validar_nombre_titular(nombre)
        if not nombre_valido:
            return {
                "exito": False,
                "razon": (
                    "El nombre proporcionado es nulo, vacío o genérico ('null'). "
                    "No puedes crear la reserva sin saber el nombre real y específico del cliente. "
                    "Pídele al cliente a nombre de quién va la reserva y ESPERA su respuesta."
                ),
            }

        telefono_limpio = str(telefono or "").strip().replace(" ", "").replace("-", "").replace("+34", "").replace("+", "")
        numeros_ficticios = ["600000000", "000000000", "123456789", "987654321", "111111111", "999999999", "666666666", "555555555", "612345678"]
        if (
            not telefono_limpio
            or telefono_limpio.lower() in ["null", "none", "indefinido"]
            or telefono_limpio in numeros_ficticios
            or not telefono_limpio.isdigit()
            or len(telefono_limpio) < 9
        ):
            return {
                "exito": False,
                "razon": (
                    f"El teléfono '{telefono}' es inválido, incompleto, nulo o ficticio. "
                    "No debes inventar números de teléfono (como 600000000) ni usar 'null'. "
                    "Si el cliente ha dicho que NO tiene teléfono, móvil ni SMS/WhatsApp, o se niega a darlo, "
                    "explícale amablemente que sin un número de teléfono/móvil es IMPOSIBLE tramitar y confirmar "
                    "la reserva en el sistema digital del restaurante, y finaliza el intento de reserva de forma limpia sin llamar a esta herramienta. "
                    "Si simplemente falta por pedirlo, pídeselo al cliente y ESPERA su respuesta."
                ),
            }
        
        try:
            import secrets, string
            codigo = "".join(secrets.choice(string.digits) for _ in range(6))
            
            write_context = {
                key: value for key, value in {
                    "operation_key": args.get("operation_key"),
                }.items() if value is not None
            }
            resultado = db.crear_reserva_confirmada(
                fecha_iso, hora, val_pers, nombre_limpio, telefono_limpio, codigo,
                ubicacion_id=ubi_id, origen="voz", **write_context,
                **({"observaciones": observaciones} if observaciones else {}),
            )
            
            if resultado.get("ok"):
                if resultado.get("pendiente") or requires_restaurant_confirmation("voz"):
                    return {
                        "exito": True,
                        "estado": "pendiente",
                        "solicitud_id": resultado.get("reserva_id"),
                        "reserva_id": resultado.get("reserva_id"),
                        "requiere_confirmacion_restaurante": True,
                    }
                codigo = resultado.get("codigo_confirmacion") or codigo
                response = {"exito": True, "estado": "confirmada", "codigo": codigo, "reserva_id": resultado.get("reserva_id")}
                if resultado.get("provider"):
                    response.update(provider=resultado["provider"], external_id=str(resultado.get("external_id") or resultado.get("reserva_id")))
                provider_receipts = getattr(getattr(db, "capabilities", lambda: None)(), "provider_sends_receipts", False) is True
                msg_envio = None if provider_receipts else canal_para_cliente()
                if msg_envio:
                    response.update(comprobante={"estado": "programado", "canal": msg_envio}, canal=msg_envio)
                return response
            else:
                reason = resultado.get("reason", "Error")
                if reason == "antelacion_insuficiente":
                    return bloqueo_antelacion_para_voz(resultado)
                if reason == "sin_disponibilidad":
                    return {"exito": False, "razon": "Disponibilidad agotada en el último momento.", "alternativas": resultado.get("alternativas", [])}
                if resultado.get("uncertain"):
                    return {"exito": False, "estado": "resultado_incierto", "razon": "El proveedor no confirmó el resultado. No vuelvas a enviar la reserva; debe verificarse antes de reintentar."}
                return {"exito": False, "razon": f"No se pudo completar la reserva: {reason}"}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "consultar_reserva":
        codigo = str(args.get("codigo") or "").strip()
        nombre_buscar = str(args.get("nombre") or "").strip()
        telefono_buscar = str(args.get("telefono") or "").strip()
        try:
            if codigo:
                res = db.obtener_reserva_por_codigo(codigo)
                if res:
                    return {"exito": True, "encontrada": True, "reserva": res}
                return {"exito": False, "encontrada": False, "mensaje": f"No se encontró ninguna reserva confirmada con el código {codigo}."}
            elif telefono_buscar:
                res_lista = db.obtener_reservas_activas_por_telefono(telefono_buscar)
                if nombre_buscar:
                    res_lista = [
                        reserva for reserva in res_lista
                        if nombre_coincide(
                            reserva.get("nombre") or reserva.get("nombre_cliente"),
                            nombre_buscar,
                        )
                    ]
                if res_lista:
                    return {
                        "exito": True,
                        "encontrada": True,
                        "cantidad": len(res_lista),
                        "reservas": res_lista,
                    }
                detalle = f" y a nombre de {nombre_buscar}" if nombre_buscar else ""
                return {
                    "exito": False,
                    "encontrada": False,
                    "mensaje": f"No consta ninguna reserva activa asociada a ese teléfono{detalle}.",
                }
            elif nombre_buscar:
                res_lista = db.obtener_reservas_por_nombre(nombre_buscar)
                if res_lista:
                    return {"exito": True, "encontrada": True, "cantidad": len(res_lista), "reservas": res_lista}
                return {"exito": False, "encontrada": False, "mensaje": f"No consta ninguna reserva activa ni futura registrada a nombre de {nombre_buscar} (las reservas pasadas o canceladas están automáticamente omitidas)."}
            else:
                return {"exito": False, "mensaje": "Se requiere proporcionar código de confirmación, nombre o teléfono para consultar una reserva."}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "cancelar_reserva":
        codigo = str(args.get("codigo") or "").strip()
        nombre_buscar = str(args.get("nombre") or "").strip()
        try:
            reserva_id = None
            reserva = None
            if codigo:
                res = db.obtener_reserva_por_codigo(codigo)
                if res:
                    reserva_id = res["id"]
                    reserva = res
                else:
                    return {"exito": False, "mensaje": f"No se ha encontrado ninguna reserva activa con código {codigo}."}
            elif nombre_buscar:
                res_lista = db.obtener_reservas_por_nombre(nombre_buscar)
                if not res_lista:
                    return {"exito": False, "mensaje": f"No se encontró ninguna reserva activa a nombre de {nombre_buscar}."}
                if len(res_lista) > 1:
                    return {"exito": False, "mensaje": f"Hay {len(res_lista)} reservas diferentes a nombre de {nombre_buscar}. Es imprescindible indicar el código para cancelar la correcta."}
                reserva_id = res_lista[0]["id"]
                reserva = res_lista[0]
            else:
                return {"exito": False, "mensaje": "Se requiere el código para cancelar una reserva."}
            
            write_context = {
                key: value for key, value in {
                    "operation_key": args.get("operation_key"),
                    "version_esperada": args.get("version_esperada"),
                }.items() if value is not None
            }
            resultado_cancelacion = db.cancelar_reserva(reserva_id, origen="voz", **write_context)
            if resultado_cancelacion == "cancelada" or resultado_cancelacion is True:
                response = {"exito": True, "estado": "cancelada", "reserva_id": reserva_id}
                if reserva and reserva.get("provider"):
                    response.update(provider=reserva["provider"], external_id=str(reserva.get("external_id") or reserva_id))
                provider_receipts = getattr(getattr(db, "capabilities", lambda: None)(), "provider_sends_receipts", False) is True
                msg_envio = None if provider_receipts else canal_para_cliente()
                if msg_envio:
                    response.update(comprobante={"estado": "programado", "canal": msg_envio}, canal=msg_envio)
                return response
            if resultado_cancelacion == "ya_cancelada":
                return {"exito": False, "mensaje": "La reserva ya constaba como cancelada."}
            return {"exito": False, "mensaje": "No se pudo completar la cancelación en el sistema."}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "modificar_reserva":
        codigo = str(args.get("codigo") or "").strip()
        fecha_iso = args.get("fecha")
        hora = args.get("hora")
        personas = args.get("personas")
        ubicacion = args.get("ubicacion")
        try:
            res = db.obtener_reserva_por_codigo(codigo)
            if not res:
                return {"exito": False, "mensaje": f"No existe ninguna reserva con el código {codigo} para modificar."}
            
            ok_pers, val_pers = _validar_personas(personas)
            if not ok_pers:
                return {"exito": False, "razon": val_pers}
            
            ok_fh, val_fh = _validar_fecha_y_hora(fecha_iso, hora)
            if not ok_fh:
                return {"exito": False, "razon": val_fh}
            hora = val_fh  # Hora corregida AM→PM si aplica
            
            reserva_id = res["id"]
            
            ubicacion_normalizada = _provider_location(ubicacion)
            ubi_id = ubicacion_normalizada["id"] if ubicacion_normalizada else None
            if Config.ALCHIFY_MODE != "integrated" and ubicacion and not ubi_id:
                return {"exito": False, "razon": f"La ubicación '{ubicacion}' no es válida. Las opciones son: " + ", ".join(u["nombre"] for u in _locations())}
            
            if (
                Config.ALCHIFY_MODE == "complete" and "observaciones" in args
                and fecha_iso == (res.get("fecha") or res.get("fecha_local"))
                and hora == (res.get("hora") or res.get("hora_local"))
                and val_pers == res.get("personas")
                and (ubi_id or res.get("ubicacion_id")) == res.get("ubicacion_id")
            ):
                result = db.actualizar_observaciones(
                    reserva_id, args["observaciones"], origen="voz",
                    version_esperada=args.get("version_esperada") or res.get("actualizado_en"),
                )
                return {"exito": bool(result.get("ok")), "estado": "modificada" if result.get("ok") else result.get("reason"), "reserva_id": reserva_id}

            check = db.consultar_disponibilidad_reservas(
                fecha_iso, hora, val_pers,
                exclude_reserva_id=reserva_id,
                ubicacion_id=ubi_id,
                origen="voz",
            )
            if not check.get("available"):
                if check.get("reason") == "antelacion_insuficiente":
                    return bloqueo_antelacion_para_voz(check)
                alternativas = check.get("alternatives") or []
                return {"exito": False, "disponible": False, "mensaje": f"No hay mesas libres para esa modificación a las {hora}.", "alternativas": alternativas}
            
            import secrets, string
            nuevo_codigo = "".join(secrets.choice(string.digits) for _ in range(6))
            
            write_context = {
                key: value for key, value in {
                    "operation_key": args.get("operation_key"),
                    "version_esperada": args.get("version_esperada"),
                }.items() if value is not None
            }
            resultado_modificacion = db.modificar_reserva_confirmada(
                reserva_id, fecha_iso, hora, val_pers, nuevo_codigo,
                nueva_ubicacion=ubi_id,
                origen="voz",
                **write_context,
                **({"observaciones": args["observaciones"]} if "observaciones" in args else {}),
            )
            if isinstance(resultado_modificacion, dict):
                if resultado_modificacion.get("reason") == "antelacion_insuficiente":
                    return bloqueo_antelacion_para_voz(resultado_modificacion)
                exito_mod = bool(resultado_modificacion.get("ok"))
                nuevo_codigo = resultado_modificacion.get("codigo_confirmacion") or nuevo_codigo
            else:
                exito_mod = False
            if exito_mod:
                response = {"exito": True, "estado": "modificada", "nuevo_codigo": nuevo_codigo, "reserva_id": reserva_id}
                if res.get("provider"):
                    response.update(provider=res["provider"], external_id=str(res.get("external_id") or reserva_id))
                provider_receipts = getattr(getattr(db, "capabilities", lambda: None)(), "provider_sends_receipts", False) is True
                msg_envio = None if provider_receipts else canal_para_cliente()
                if msg_envio:
                    response.update(comprobante={"estado": "programado", "canal": msg_envio}, canal=msg_envio)
                return response
            return {"exito": False, "mensaje": "Error al procesar la modificación en el sistema."}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "transferir_a_camarero":
        if args.get("confirmado_por_cliente") is not True:
            return {
                "exito": False,
                "estado": "transferencia_sin_confirmacion",
                "razon": "PROHIBIDO TRANSFERIR TODAVÍA. Primero pregunta al cliente si quiere que transfieras la llamada al personal del restaurante y espera una respuesta afirmativa clara antes de invocar esta herramienta con confirmado_por_cliente=true.",
            }
        if not Config.TRANSFER_ENABLED:
            return {"exito": False, "estado": "transferencia_no_disponible"}
        return {
            "exito": True,
            "estado": "transferencia_autorizada",
        }

    return {"error": "Herramienta desconocida"}

