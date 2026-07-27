import json
from datetime import datetime
from google.genai import types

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
            description="Crea una reserva pendiente en el sistema y envía un código de confirmación por SMS o WhatsApp al cliente. ESTRICTAMENTE PROHIBIDO: Nunca inventes datos ni uses valores 'null', vacíos o números de teléfono falsos o de ejemplo (ej. 600000000). Si el cliente declara no tener teléfono/móvil, no tener WhatsApp/SMS o se niega a facilitarlos, ESTÁ PROHIBIDO LLAMAR A ESTA HERRAMIENTA; debes informarle de que sin teléfono/móvil es imposible tramitar la reserva y dar por finalizado el intento.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "fecha": {"type": "string", "description": "Fecha en formato YYYY-MM-DD"},
                    "hora": {"type": "string", "description": "Hora en formato HH:MM (ej: 14:00, 21:30)"},
                    "personas": {"type": "integer", "description": "Número de personas"},
                    "nombre": {"type": "string", "description": "Nombre de la persona que reserva"},
                    "telefono": {"type": "string", "description": "Teléfono de contacto de 9 dígitos sin espacios"}
                },
                "required": ["fecha", "hora", "personas", "nombre", "telefono"]
            }
        ),
        types.FunctionDeclaration(
            name="confirmar_codigo_reserva",
            description="Confirma una reserva pendiente usando el código de 4 dígitos que el cliente ha recibido por mensaje.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "codigo": {"type": "string", "description": "Código de 4 dígitos"}
                },
                "required": ["codigo"]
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
        
        try:
            # Validar días de cierre
            dt = datetime.strptime(fecha_iso, "%Y-%m-%d")
            if dt.weekday() in [0, 1]:  # Lunes y Martes cerrado
                return {"disponible": False, "razon": "El restaurante cierra los lunes y martes."}
            
            # Validar hora
            h, m = map(int, hora.split(":"))
            total_minutos = h * 60 + m
            comida = (13 * 60 <= total_minutos <= 15 * 60 + 30)
            cena = (20 * 60 + 30 <= total_minutos <= 23 * 60)
            if not (comida or cena):
                return {"disponible": False, "razon": "Fuera del horario de cocina (13:00-15:30 y 20:30-23:00)."}

            mesas = db.encontrar_combinacion_mesas_disponibles(fecha_iso, hora, personas)
            if mesas:
                return {"disponible": True, "mensaje": "Hay disponibilidad."}
            
            # Buscar alternativas
            alternativas = db.buscar_huecos_alternativos(fecha_iso, hora, personas)
            return {"disponible": False, "razon": "No hay mesas a esa hora.", "alternativas": alternativas}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "crear_reserva_pendiente":
        fecha_iso = args.get("fecha")
        hora = args.get("hora")
        personas = args.get("personas")
        nombre = args.get("nombre")
        telefono = args.get("telefono")
        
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
            mesas = db.encontrar_combinacion_mesas_disponibles(fecha_iso, hora, personas)
            if not mesas:
                return {"exito": False, "razon": "Disponibilidad agotada en el último momento."}
            
            import secrets, string
            codigo = "".join(secrets.choice(string.digits) for _ in range(4))
            
            exito = db.crear_reserva_pendiente(
                fecha_iso, hora, personas, nombre, telefono, codigo
            )
            
            if exito:
                # Enviar SMS asíncrono
                fecha_mostrar = datetime.strptime(fecha_iso, "%Y-%m-%d").strftime("%d/%m/%Y")
                from NucleoAlchi.message.mensajeria import enviar_solicitud_confirmacion_async
                enviar_solicitud_confirmacion_async(nombre, fecha_mostrar, hora, personas, telefono, codigo)
                return {"exito": True, "mensaje": "Reserva pendiente creada. SMS enviado al cliente."}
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

    return {"error": "Herramienta desconocida"}
