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
            description="Crea una reserva pendiente en el sistema y envía un código de confirmación por SMS o WhatsApp al cliente. ESTRICTAMENTE PROHIBIDO inventar datos o usar valores de ejemplo; todos los parámetros deben ser confirmados explícitamente por el usuario.",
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
