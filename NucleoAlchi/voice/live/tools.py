import json
from datetime import datetime
from google.genai import types

try:
    from NucleoAlchi.config import Config
except ImportError:
    from config import Config

def _validar_personas(personas):
    try:
        p = int(personas)
        if p <= 0:
            return False, "El número de personas debe ser un entero mayor que cero (mínimo 1 persona)."
        if p > 40:
            return False, "Para grupos mayores a 40 personas por favor consulta directamente con gerencia del restaurante."
        return True, p
    except Exception:
        return False, "El número de personas proporcionado no es numérico."

def _validar_fecha_y_hora(fecha_iso, hora):
    if not fecha_iso or not hora:
        return False, "Faltan la fecha o la hora por especificar."
    try:
        dt = datetime.strptime(fecha_iso, "%Y-%m-%d")
    except ValueError:
        return False, "El formato de fecha no es válido (debe ser YYYY-MM-DD)."
    
    ahora = datetime.now()
    if dt.date() < ahora.date():
        return False, "No se pueden tramitar ni comprobar reservas en fechas pasadas."
    
    try:
        h, m = map(int, str(hora).split(":"))
    except Exception:
        return False, "El formato de hora no es válido (debe ser HH:MM)."
        
    total_minutos = h * 60 + m
    if dt.date() == ahora.date() and total_minutos <= (ahora.hour * 60 + ahora.minute):
        return False, "La hora indicada para hoy ya ha transcurrido."
        
    if dt.weekday() in [0, 1]:  # Lunes y Martes cerrado
        return False, "El restaurante cierra los lunes y martes. Abierto de miércoles a domingo."
        
    comida = (13 * 60 <= total_minutos <= 15 * 60 + 30)
    cena = (20 * 60 + 30 <= total_minutos <= 23 * 60)
    if not (comida or cena):
        return False, "Fuera del horario de cocina para reservas (13:00-15:30 en comidas y 20:30-23:00 en cenas)."
        
    return True, None

def obtener_herramientas_live():
    """Devuelve las herramientas nativas para Gemini Live."""
    declaraciones = [
        types.FunctionDeclaration(
            name="comprobar_disponibilidad",
            description="Comprueba si hay mesas libres en el restaurante para una fecha, hora y número de personas. ESTRICTAMENTE PROHIBIDO: Nunca invoques esta herramienta con fechas, horas o número de personas inventadas o de ejemplo. Solo debes llamarla si el usuario te ha dicho explícitamente esos tres datos concretos.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "fecha": {"type": "string", "description": "Fecha en formato YYYY-MM-DD (debe ser dicha por el cliente)"},
                    "hora": {"type": "string", "description": "Hora en formato HH:MM (ej: 14:00, 21:30) (debe ser dicha por el cliente)"},
                    "personas": {"type": "integer", "description": "Número de personas (debe ser dicho por el cliente)"}
                },
                "required": ["fecha", "hora", "personas"]
            }
        ),
        types.FunctionDeclaration(
            name="crear_reserva_pendiente",
            description="Crea una reserva pendiente en el sistema y envía un código de confirmación al cliente. ESTRICTAMENTE PROHIBIDO: Nunca inventes datos ni uses valores 'null', vacíos o números de teléfono falsos o de ejemplo (ej. 600000000). Si el cliente declara no tener teléfono/móvil, no tener WhatsApp/SMS o se niega a facilitarlos, ESTÁ PROHIBIDO LLAMAR A ESTA HERRAMIENTA; debes informarle de que sin teléfono/móvil es imposible tramitar la reserva y dar por finalizado el intento.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "fecha": {"type": "string", "description": "Fecha en formato YYYY-MM-DD"},
                    "hora": {"type": "string", "description": "Hora en formato HH:MM (ej: 14:00, 21:30)"},
                    "personas": {"type": "integer", "description": "Número de personas"},
                    "nombre": {"type": "string", "description": "Nombre de la persona que reserva"},
                    "telefono": {"type": "string", "description": "Teléfono de contacto de 9 dígitos sin spaces"}
                },
                "required": ["fecha", "hora", "personas", "nombre", "telefono"]
            }
        ),
        types.FunctionDeclaration(
            name="confirmar_codigo_reserva",
            description="Confirma una reserva pendiente usando el código de 4 dígitos que el cliente ha recibido por mensaje de confirmación.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "codigo": {"type": "string", "description": "Código de 4 dígitos"}
                },
                "required": ["codigo"]
            }
        ),
        types.FunctionDeclaration(
            name="consultar_reserva",
            description="Consulta y busca una reserva existente a partir del código de confirmación o el nombre del cliente para comprobar sus detalles o preparar una modificación/cancelación.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "codigo": {"type": "string", "description": "Código de confirmación (si el cliente lo dispone)"},
                    "nombre": {"type": "string", "description": "Nombre del cliente para buscar la reserva (si no tiene código)"}
                }
            }
        ),
        types.FunctionDeclaration(
            name="cancelar_reserva",
            description="Cancela de forma definitiva una reserva existente tras pedir confirmación al cliente. Debe identificarse mediante su código alfanumérico o habiéndose confirmado los datos de la reserva consultada previamente.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "codigo": {"type": "string", "description": "Código de confirmación de la reserva que se desea cancelar"},
                    "nombre": {"type": "string", "description": "Nombre del titular si no dispone de código, pero solo tras haber verificado con consultar_reserva qué reserva concreta es"}
                },
                "required": ["codigo"]
            }
        ),
        types.FunctionDeclaration(
            name="modificar_reserva",
            description="Modifica una reserva existente (cambia fecha, hora o número de personas). Al ejecutarse, se comprueba la nueva disponibilidad, se libera la mesa anterior y se envía un nuevo mensaje al cliente con un nuevo código de confirmación.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "codigo": {"type": "string", "description": "Código actual de la reserva que se va a modificar"},
                    "fecha": {"type": "string", "description": "Nueva fecha en formato YYYY-MM-DD"},
                    "hora": {"type": "string", "description": "Nueva hora en formato HH:MM"},
                    "personas": {"type": "integer", "description": "Nuevo número de personas"}
                },
                "required": ["codigo", "fecha", "hora", "personas"]
            }
        )
    ]
    return [types.Tool(function_declarations=declaraciones)]

def ejecutar_herramienta_live(nombre: str, args: dict, gestor) -> dict:
    """
    Ejecuta la herramienta correspondiente utilizando el GestorReservas/ServicioReservas.
    Devuelve un diccionario que será convertido a JSON para Gemini Live.
    """
    db = gestor.servicio.db
    
    if nombre == "comprobar_disponibilidad":
        fecha_iso = args.get("fecha")
        hora = args.get("hora")
        personas = args.get("personas")
        
        ok_pers, val_pers = _validar_personas(personas)
        if not ok_pers:
            return {"disponible": False, "razon": val_pers}
        
        ok_fh, val_fh_err = _validar_fecha_y_hora(fecha_iso, hora)
        if not ok_fh:
            return {"disponible": False, "razon": val_fh_err}
        
        try:
            mesas = db.encontrar_combinacion_mesas_disponibles(fecha_iso, hora, val_pers)
            if mesas:
                return {"disponible": True, "mensaje": "Hay disponibilidad."}
            
            alternativas = db.buscar_huecos_alternativos(fecha_iso, hora, val_pers)
            return {"disponible": False, "razon": "No hay mesas a esa hora.", "alternativas": alternativas}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "crear_reserva_pendiente":
        fecha_iso = args.get("fecha")
        hora = args.get("hora")
        personas = args.get("personas")
        nombre = args.get("nombre")
        telefono = args.get("telefono")
        
        ok_pers, val_pers = _validar_personas(personas)
        if not ok_pers:
            return {"exito": False, "razon": val_pers}
        
        ok_fh, val_fh_err = _validar_fecha_y_hora(fecha_iso, hora)
        if not ok_fh:
            return {"exito": False, "razon": val_fh_err}
        
        nombre_limpio = str(nombre or "").strip()
        if not nombre_limpio or nombre_limpio.lower() in ["null", "none", "indefinido", "desconocido", "sin nombre", "anónimo", "anonimo", "cliente"]:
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
            mesas = db.encontrar_combinacion_mesas_disponibles(fecha_iso, hora, val_pers)
            if not mesas:
                return {"exito": False, "razon": "Disponibilidad agotada en el último momento."}
            
            import secrets, string
            codigo = "".join(secrets.choice(string.digits) for _ in range(4))
            
            exito = db.crear_reserva_pendiente(
                fecha_iso, hora, val_pers, nombre_limpio, telefono_limpio, codigo
            )
            
            if exito:
                fecha_mostrar = datetime.strptime(fecha_iso, "%Y-%m-%d").strftime("%d/%m/%Y")
                from NucleoAlchi.message.mensajeria import enviar_solicitud_confirmacion_async
                enviar_solicitud_confirmacion_async(nombre_limpio, fecha_mostrar, hora, val_pers, telefono_limpio, codigo)
                es_wa = Config.MESSAGE_MODEL.lower() == "whatsapp"
                msg_envio = "WhatsApp con instrucciones de confirmación" if es_wa else "SMS con código de 4 dígitos"
                return {"exito": True, "mensaje": f"Reserva pendiente creada. Se ha enviado un {msg_envio} al cliente."}
            else:
                return {"exito": False, "razon": "Error al guardar en base de datos."}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "confirmar_codigo_reserva":
        codigo = args.get("codigo")
        try:
            resultado = db.confirmar_reserva_pendiente(codigo)
            if resultado.get("ok"):
                fecha_mostrar = datetime.strptime(resultado["fecha"], "%Y-%m-%d").strftime("%d/%m/%Y")
                from NucleoAlchi.message.mensajeria import enviar_confirmacion_final_async
                enviar_confirmacion_final_async(
                    nombre=resultado["nombre"],
                    fecha=fecha_mostrar,
                    hora=resultado["hora"],
                    personas=resultado["personas"],
                    telefono=resultado["telefono"],
                )
                return {
                    "exito": True, 
                    "mensaje": "Reserva confirmada.",
                    "detalles": resultado
                }
            else:
                razon = resultado.get("reason")
                return {"exito": False, "razon": razon}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "consultar_reserva":
        codigo = str(args.get("codigo") or "").strip().upper()
        nombre_buscar = str(args.get("nombre") or "").strip()
        try:
            if codigo:
                res = db.obtener_reserva_por_codigo(codigo)
                if res:
                    return {"exito": True, "encontrada": True, "reserva": res}
                return {"exito": False, "encontrada": False, "mensaje": f"No se encontró ninguna reserva activa o pendiente con el código {codigo}."}
            elif nombre_buscar:
                res_lista = db.obtener_reservas_por_nombre(nombre_buscar)
                if res_lista:
                    return {"exito": True, "encontrada": True, "cantidad": len(res_lista), "reservas": res_lista}
                return {"exito": False, "encontrada": False, "mensaje": f"No consta ninguna reserva registrada a nombre de {nombre_buscar}."}
            else:
                return {"exito": False, "mensaje": "Se requiere proporcionar código de confirmación o nombre para consultar una reserva."}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "cancelar_reserva":
        codigo = str(args.get("codigo") or "").strip().upper()
        nombre_buscar = str(args.get("nombre") or "").strip()
        try:
            reserva_id = None
            if codigo:
                res = db.obtener_reserva_por_codigo(codigo)
                if res:
                    reserva_id = res["id"]
                else:
                    return {"exito": False, "mensaje": f"No se ha encontrado ninguna reserva activa con código {codigo}."}
            elif nombre_buscar:
                res_lista = db.obtener_reservas_por_nombre(nombre_buscar)
                if not res_lista:
                    return {"exito": False, "mensaje": f"No se encontró ninguna reserva a nombre de {nombre_buscar}."}
                if len(res_lista) > 1:
                    return {"exito": False, "mensaje": f"Hay {len(res_lista)} reservas diferentes a nombre de {nombre_buscar}. Es imprescindible indicar el código para cancelar la correcta."}
                reserva_id = res_lista[0]["id"]
            else:
                return {"exito": False, "mensaje": "Se requiere el código para cancelar una reserva."}
            
            exito_canc = db.cancelar_reserva(reserva_id)
            if exito_canc:
                return {"exito": True, "mensaje": "La reserva ha sido cancelada correctamente."}
            return {"exito": False, "mensaje": "No se pudo completar la cancelación en el sistema."}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "modificar_reserva":
        codigo = str(args.get("codigo") or "").strip().upper()
        fecha_iso = args.get("fecha")
        hora = args.get("hora")
        personas = args.get("personas")
        try:
            res = db.obtener_reserva_por_codigo(codigo)
            if not res:
                return {"exito": False, "mensaje": f"No existe ninguna reserva con el código {codigo} para modificar."}
            
            ok_pers, val_pers = _validar_personas(personas)
            if not ok_pers:
                return {"exito": False, "razon": val_pers}
            
            ok_fh, val_fh_err = _validar_fecha_y_hora(fecha_iso, hora)
            if not ok_fh:
                return {"exito": False, "razon": val_fh_err}
            
            reserva_id = res["id"]
            mesas = db.encontrar_combinacion_mesas_disponibles(fecha_iso, hora, val_pers, exclude_reserva_id=reserva_id)
            if not mesas:
                alternativas = db.buscar_huecos_alternativos(fecha_iso, hora, val_pers)
                return {"exito": False, "disponible": False, "mensaje": f"No hay mesas libres para esa modificación a las {hora}.", "alternativas": alternativas}
            
            import secrets, string
            nuevo_codigo = "".join(secrets.choice(string.digits) for _ in range(4))
            
            exito_mod = db.preparar_modificacion_reserva(reserva_id, fecha_iso, hora, val_pers, nuevo_codigo)
            if exito_mod:
                fecha_mostrar = datetime.strptime(fecha_iso, "%Y-%m-%d").strftime("%d/%m/%Y")
                from NucleoAlchi.message.mensajeria import enviar_solicitud_confirmacion_async
                enviar_solicitud_confirmacion_async(res["nombre"], fecha_mostrar, hora, val_pers, res["telefono"], nuevo_codigo)
                es_wa = Config.MESSAGE_MODEL.lower() == "whatsapp"
                msg_envio = "WhatsApp" if es_wa else "SMS con un nuevo código de 4 dígitos para confirmar el cambio"
                return {"exito": True, "mensaje": f"Reserva modificada a estado pendiente con nueva franja. Se ha enviado un {msg_envio} al cliente."}
            return {"exito": False, "mensaje": "Error al procesar la modificación en el sistema."}
        except Exception as e:
            return {"error": str(e)}

    return {"error": "Herramienta desconocida"}

