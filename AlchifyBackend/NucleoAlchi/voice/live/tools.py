import json
from datetime import datetime
from google.genai import types

try:
    from NucleoAlchi.config import Config
except ImportError:
    from config import Config
from restaurant.config import (
    CLOSED_WEEKDAYS,
    DINNER_END,
    DINNER_START,
    LOCATIONS,
    LUNCH_END,
    LUNCH_START,
    MAX_PARTY_SIZE,
)

def _validar_personas(personas):
    try:
        p = int(personas)
        if p <= 0:
            return False, "El número de personas debe ser un entero mayor que cero (mínimo 1 persona)."
        if p > MAX_PARTY_SIZE:
            return False, f"Para grupos mayores a {MAX_PARTY_SIZE} personas por favor consulta directamente con gerencia del restaurante."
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

    # Autocorrección AM → PM: si la hora está en rango 1-11 (AM) y cae fuera
    # del horario de cocina, comprobar si su equivalente PM (h+12) sí encaja.
    # Esto cubre casos como "a las 9" → 21:00 o "a las 2" → 14:00.
    total_minutos = h * 60 + m
    inicio_comida = sum(int(valor) * factor for valor, factor in zip(LUNCH_START.split(":"), (60, 1)))
    fin_comida = sum(int(valor) * factor for valor, factor in zip(LUNCH_END.split(":"), (60, 1)))
    inicio_cena = sum(int(valor) * factor for valor, factor in zip(DINNER_START.split(":"), (60, 1)))
    fin_cena = sum(int(valor) * factor for valor, factor in zip(DINNER_END.split(":"), (60, 1)))
    comida = inicio_comida <= total_minutos <= fin_comida
    cena = inicio_cena <= total_minutos <= fin_cena
    if not (comida or cena) and 1 <= h <= 11:
        h_pm = h + 12
        total_pm = h_pm * 60 + m
        comida_pm = (13 * 60 <= total_pm <= 15 * 60 + 30)
        cena_pm = (20 * 60 + 30 <= total_pm <= 23 * 60)
        if comida_pm or cena_pm:
            h = h_pm
            total_minutos = total_pm
            comida = comida_pm
            cena = cena_pm

    if dt.date() == ahora.date() and total_minutos <= (ahora.hour * 60 + ahora.minute):
        return False, "Error: La hora indicada para hoy ya ha transcurrido. Explícale explícitamente al cliente que no es posible hacer la reserva para esa hora porque ya ha pasado, y ofrécele reservar para otro día o para una hora futura válida."
        
    if dt.weekday() in CLOSED_WEEKDAYS:
        return False, "Error: El local está cerrado ese día. Consulta tu contexto (el horario del local) para indicarle al cliente los días de apertura en formato natural y coloquial."
        
    if not (comida or cena):
        return False, "Error: La hora está fuera del horario de apertura. Consulta tu contexto (horario del restaurante) para indicarle al cliente las horas válidas usando formato natural y coloquial (ej. 'las once de la noche' en lugar de 'las 23:00')."
        
    # Devolver la hora corregida para que el resto del flujo use el valor PM correcto
    hora_corregida = f"{h:02d}:{m:02d}"
    return True, hora_corregida

def obtener_herramientas_live():
    """Devuelve las herramientas nativas para Gemini Live."""
    declaraciones = [
        types.FunctionDeclaration(
            name="comprobar_disponibilidad",
            description="Comprueba si hay mesas libres en el restaurante para una fecha, hora y número de personas. ESTRICTAMENTE PROHIBIDO: Nunca invoques esta herramienta con fechas, horas o número de personas inventadas o de ejemplo (como 21:00 o 2 personas). Si el cliente no ha dicho explícitamente la fecha, la hora o el número de comensales, deja esos campos en null o vacíos en lugar de inventarlos.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "fecha": {"type": "string", "description": "Fecha en formato YYYY-MM-DD (si el cliente la dijo explícitamente; null si falta)"},
                    "hora": {"type": "string", "description": "Hora en formato HH:MM (ej: 14:00, 21:30) (si el cliente la dijo explícitamente; null si falta)"},
                    "personas": {"type": "integer", "description": "Número de personas (si el cliente lo dijo explícitamente; null si falta)"},
                    "ubicacion": {"type": "string", "description": "Zona del restaurante elegida por el cliente (comedor o terraza) (si el cliente lo dijo explícitamente; null si falta)"}
                }
            }
        ),
        types.FunctionDeclaration(
            name="crear_reserva",
            description="Crea y confirma directamente una reserva en el sistema tras haber REPETIDO los datos recopilados al cliente y haber recibido su confirmación de que son correctos. Al ejecutarse, se asignan las mesas libres y se envía un comprobante o resguardo al móvil del cliente. ESTRICTAMENTE PROHIBIDO: Nunca inventes datos ni uses valores 'null', vacíos o números de teléfono falsos o de ejemplo (ej. 600000000). Solo invocar tras la confirmación afirmativa del usuario a los datos presentados.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "fecha": {"type": "string", "description": "Fecha en formato YYYY-MM-DD"},
                    "hora": {"type": "string", "description": "Hora en formato HH:MM (ej: 14:00, 21:30)"},
                    "personas": {"type": "integer", "description": "Número de personas"},
                    "ubicacion": {"type": "string", "description": "Zona del restaurante (comedor o terraza)"},
                    "nombre": {"type": "string", "description": "Nombre de la persona que reserva"},
                    "telefono": {"type": "string", "description": "Teléfono de contacto de 9 dígitos sin spaces"},
                    "datos_confirmados": {"type": "boolean", "description": "Obligatorio a true. ¿Ha confirmado el cliente expresamente que todos los datos (incluido su teléfono) son correctos tras habérselos leído tú en voz alta?"}
                },
                "required": ["fecha", "hora", "personas", "ubicacion", "nombre", "telefono", "datos_confirmados"]
            }
        ),
        types.FunctionDeclaration(
            name="consultar_reserva",
            description="Consulta y busca una reserva activa o futura existente a partir del código de confirmación o el nombre del cliente para comprobar sus detalles o preparar una modificación/cancelación. Las reservas pasadas y canceladas se omiten automáticamente del sistema y nunca se mostrarán.",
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
            description="Modifica una reserva existente (cambia fecha, hora o número de personas) tras confirmar los nuevos datos con el cliente. Al ejecutarse, se actualiza la reserva y se envía el comprobante modificado con su código al teléfono del cliente.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "codigo": {"type": "string", "description": "Código actual de la reserva que se va a modificar"},
                    "fecha": {"type": "string", "description": "Nueva fecha en formato YYYY-MM-DD"},
                    "hora": {"type": "string", "description": "Nueva hora en formato HH:MM"},
                    "personas": {"type": "integer", "description": "Nuevo número de personas"},
                    "ubicacion": {"type": "string", "description": "Nueva zona del restaurante elegida por el cliente (comedor o terraza) opcional"}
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
        fecha_iso = str(args.get("fecha") or "").strip()
        hora = str(args.get("hora") or "").strip()
        personas = args.get("personas")
        ubicacion = args.get("ubicacion")
        
        faltantes = []
        if not fecha_iso or fecha_iso.lower() in ["null", "none", "indefinida", "desconocida", "0000-00-00", "empty"]:
            faltantes.append("la fecha")
            fecha_iso = None
        if not hora or hora.lower() in ["null", "none", "indefinida", "desconocida", "empty"]:
            faltantes.append("la hora")
            hora = None
        if personas is None or str(personas).strip().lower() in ["null", "none", "empty", "0", ""]:
            faltantes.append("el número de comensales")
            personas = None
        if not ubicacion or ubicacion.lower() in ["null", "none", "indefinida", "desconocida", "empty"]:
            faltantes.append("la ubicación en el local (comedor o terraza)")
            ubicacion = None
            
        if faltantes:
            str_falta = " y ".join(faltantes) if len(faltantes) <= 2 else ", ".join(faltantes[:-1]) + f" y {faltantes[-1]}"
            return {
                "disponible": False,
                "exito": False,
                "razon": (
                    f"No puedes comprobar disponibilidad porque falta por concretar {str_falta}. "
                    "ESTÁ ESTRICTAMENTE PROHIBIDO asumir o inventar valores por defecto (como 21:00 o 2 personas) cuando el cliente no los ha pronunciado explícitamente en voz. "
                    f"Pídele amablemente en voz al cliente que te indique {str_falta} y ESPERA su respuesta verbal antes de volver a llamar a esta herramienta."
                )
            }
        
        ok_pers, val_pers = _validar_personas(personas)
        if not ok_pers:
            return {"disponible": False, "razon": val_pers}
        
        ok_fh, val_fh = _validar_fecha_y_hora(fecha_iso, hora)
        if not ok_fh:
            return {"disponible": False, "razon": val_fh}
        hora = val_fh  # Hora corregida AM→PM si aplica
        
        try:
            # Normalizar ubicacion
            ubicacion_limpia = ubicacion.lower().strip()
            ubi_id = None
            for ub in LOCATIONS:
                if ub["id"] == ubicacion_limpia or ub["nombre"].lower() == ubicacion_limpia:
                    ubi_id = ub["id"]
                    break
                    
            if not ubi_id:
                return {"disponible": False, "razon": f"La ubicación '{ubicacion}' no es válida. Las opciones son: " + ", ".join(u["nombre"] for u in LOCATIONS)}

            mesas = db.encontrar_combinacion_mesas_disponibles(fecha_iso, hora, val_pers, ubicacion_id=ubi_id)
            if mesas:
                return {"disponible": True, "mensaje": "Hay disponibilidad."}
            
            alternativas = db.buscar_huecos_alternativos(fecha_iso, hora, val_pers, ubicacion_id=ubi_id)
            return {"disponible": False, "razon": f"No hay mesas libres a esa hora en {ubicacion}.", "alternativas": alternativas}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "crear_reserva":
        datos_confirmados = args.get("datos_confirmados")
        if not datos_confirmados:
            return {"exito": False, "razon": "PROHIBIDO CREAR RESERVA TODAVÍA. Falta pedir confirmación final. Lee los datos completos en voz alta (fecha, hora, personas, nombre y número de teléfono) y ESPERA a que el cliente confirme afirmativamente antes de volver a llamar a esta herramienta."}
        
        fecha_iso = args.get("fecha")
        hora = args.get("hora")
        personas = args.get("personas")
        ubicacion = args.get("ubicacion")
        nombre = args.get("nombre")
        telefono = args.get("telefono")
        
        ok_pers, val_pers = _validar_personas(personas)
        if not ok_pers:
            return {"exito": False, "razon": val_pers}
        
        ok_fh, val_fh = _validar_fecha_y_hora(fecha_iso, hora)
        if not ok_fh:
            return {"exito": False, "razon": val_fh}
        hora = val_fh  # Hora corregida AM→PM si aplica
        
        # Normalizar ubicacion
        ubi_id = None
        if ubicacion:
            ubicacion_limpia = str(ubicacion).lower().strip()
            for ub in LOCATIONS:
                if ub["id"] == ubicacion_limpia or ub["nombre"].lower() == ubicacion_limpia:
                    ubi_id = ub["id"]
                    break
                    
        if not ubi_id:
            return {"exito": False, "razon": f"La ubicación '{ubicacion}' no es válida o no fue proporcionada. Las opciones son: " + ", ".join(u["nombre"] for u in LOCATIONS)}
        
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
            import secrets, string
            codigo = "".join(secrets.choice(string.digits) for _ in range(4))
            
            resultado = db.crear_reserva_confirmada(
                fecha_iso, hora, val_pers, nombre_limpio, telefono_limpio, codigo, ubicacion_id=ubi_id
            )
            
            if resultado.get("ok"):
                fecha_mostrar = datetime.strptime(fecha_iso, "%Y-%m-%d").strftime("%d/%m/%Y")
                try:
                    from NucleoAlchi.message.mensajeria import enviar_comprobante_reserva_async
                except ImportError:
                    from message.mensajeria import enviar_comprobante_reserva_async
                enviar_comprobante_reserva_async(nombre_limpio, fecha_mostrar, hora, val_pers, telefono_limpio, codigo)
                es_wa = getattr(Config, "MESSAGE_MODEL", "whatsapp").lower() == "whatsapp"
                msg_envio = "WhatsApp" if es_wa else "SMS"
                return {"exito": True, "mensaje": f"Reserva confirmada y registrada con éxito. Se ha enviado un comprobante por {msg_envio} al cliente con el código {codigo}.", "codigo": codigo}
            else:
                reason = resultado.get("reason", "Error")
                if reason == "sin_disponibilidad":
                    return {"exito": False, "razon": "Disponibilidad agotada en el último momento.", "alternativas": resultado.get("alternativas", [])}
                return {"exito": False, "razon": f"Error al guardar en base de datos: {reason}"}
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
                return {"exito": False, "encontrada": False, "mensaje": f"No se encontró ninguna reserva confirmada con el código {codigo}."}
            elif nombre_buscar:
                res_lista = db.obtener_reservas_por_nombre(nombre_buscar)
                if res_lista:
                    return {"exito": True, "encontrada": True, "cantidad": len(res_lista), "reservas": res_lista}
                return {"exito": False, "encontrada": False, "mensaje": f"No consta ninguna reserva activa ni futura registrada a nombre de {nombre_buscar} (las reservas pasadas o canceladas están automáticamente omitidas)."}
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
                    return {"exito": False, "mensaje": f"No se encontró ninguna reserva activa a nombre de {nombre_buscar}."}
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
            
            # Normalizar ubicacion si se provee
            ubi_id = None
            if ubicacion:
                ubicacion_limpia = str(ubicacion).lower().strip()
                for ub in LOCATIONS:
                    if ub["id"] == ubicacion_limpia or ub["nombre"].lower() == ubicacion_limpia:
                        ubi_id = ub["id"]
                        break
                if not ubi_id:
                    return {"exito": False, "razon": f"La ubicación '{ubicacion}' no es válida. Las opciones son: " + ", ".join(u["nombre"] for u in LOCATIONS)}
            
            mesas = db.encontrar_combinacion_mesas_disponibles(fecha_iso, hora, val_pers, exclude_reserva_id=reserva_id, ubicacion_id=ubi_id)
            if not mesas:
                alternativas = db.buscar_huecos_alternativos(fecha_iso, hora, val_pers, ubicacion_id=ubi_id)
                return {"exito": False, "disponible": False, "mensaje": f"No hay mesas libres para esa modificación a las {hora}.", "alternativas": alternativas}
            
            import secrets, string
            nuevo_codigo = "".join(secrets.choice(string.digits) for _ in range(4))
            
            exito_mod = db.modificar_reserva_confirmada(reserva_id, fecha_iso, hora, val_pers, nuevo_codigo, nueva_ubicacion=ubi_id)
            if exito_mod:
                fecha_mostrar = datetime.strptime(fecha_iso, "%Y-%m-%d").strftime("%d/%m/%Y")
                try:
                    from NucleoAlchi.message.mensajeria import enviar_comprobante_reserva_async
                except ImportError:
                    from message.mensajeria import enviar_comprobante_reserva_async
                enviar_comprobante_reserva_async(res["nombre"], fecha_mostrar, hora, val_pers, res["telefono"], nuevo_codigo)
                es_wa = getattr(Config, "MESSAGE_MODEL", "whatsapp").lower() == "whatsapp"
                msg_envio = "WhatsApp" if es_wa else "SMS"
                return {"exito": True, "mensaje": f"Reserva modificada y confirmada con éxito. Se ha enviado un resguardo por {msg_envio} al cliente.", "nuevo_codigo": nuevo_codigo}
            return {"exito": False, "mensaje": "Error al procesar la modificación en el sistema."}
        except Exception as e:
            return {"error": str(e)}

    return {"error": "Herramienta desconocida"}

