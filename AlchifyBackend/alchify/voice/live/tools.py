import json
from datetime import datetime
from zoneinfo import ZoneInfo
from google.genai import types

from alchify.config import Config
from alchify.reservations.service import ServicioReservasReal
from alchify.reservations.validators import (
    normalizar_ubicacion,
    validar_fecha_live as _validar_fecha,
    validar_fecha_hora_live as _validar_fecha_y_hora,
    validar_personas as _validar_personas,
)
from alchify.restaurant.runtime import get_restaurant_config


def _locations():
    return get_restaurant_config().locations

def obtener_herramientas_live():
    """Devuelve las herramientas nativas para Gemini Live."""
    location_names = " o ".join(item["nombre"] for item in _locations())
    declaraciones = [
        types.FunctionDeclaration(
            name="comprobar_disponibilidad",
            description=(
                "Comprueba si una fecha permite reservas y, solo con fecha, hora, personas y ubicación, "
                "si hay mesas libres. En cuanto el cliente diga fecha y hora, invócala aunque falten "
                "comensales o ubicación para descartar una fecha/hora pasada. "
                "IMPORTANTE: si devuelve estado='datos_incompletos', NO significa que no haya "
                "disponibilidad ni que el restaurante esté cerrado: pregunta únicamente los campos de "
                "datos_faltantes usando pregunta_cliente. Nunca inventes fechas, horas o comensales."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "fecha": {"type": "string", "description": "Fecha en formato YYYY-MM-DD (si el cliente la dijo explícitamente; null si falta)"},
                    "hora": {"type": "string", "description": "Hora en formato HH:MM (ej: 14:00, 21:30) (si el cliente la dijo explícitamente; null si falta)"},
                    "personas": {"type": "integer", "description": "Número de personas (si el cliente lo dijo explícitamente; null si falta)"},
                    "ubicacion": {"type": "string", "description": f"Zona elegida por el cliente ({location_names}); null si falta"}
                }
            }
        ),
        types.FunctionDeclaration(
            name="crear_reserva",
            description="Crea y confirma definitivamente una reserva. ESTA HERRAMIENTA NO SIRVE PARA PEDIR DATOS NI PARA SOLICITAR LA CONFIRMACIÓN: no la invoques con datos_confirmados=false. Úsala exclusivamente después de tener fecha, hora, personas, ubicación, nombre y teléfono, haberlos repetido todos al cliente y haber recibido su aceptación. Interpreta el sentido de la respuesta: puede ser una confirmación natural y no tiene que coincidir con una frase concreta. Si corrige, duda, rechaza o cambia un dato, actualiza los datos, repítelos y vuelve a pedir confirmación sin invocar esta herramienta. ESTRICTAMENTE PROHIBIDO inventar datos o usar valores vacíos y teléfonos falsos o de ejemplo.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "fecha": {"type": "string", "description": "Fecha en formato YYYY-MM-DD"},
                    "hora": {"type": "string", "description": "Hora en formato HH:MM (ej: 14:00, 21:30)"},
                    "personas": {"type": "integer", "description": "Número de personas"},
                    "ubicacion": {"type": "string", "description": f"Zona del restaurante ({location_names})"},
                    "nombre": {"type": "string", "description": "Nombre de la persona que reserva"},
                    "telefono": {"type": "string", "description": "Número de teléfono de contacto de 9 dígitos sin espacios. Nunca es un DNI ni un documento de identidad."},
                    "datos_confirmados": {"type": "boolean", "description": "Debe ser true al invocar la herramienta. true sólo si, tras escuchar el resumen completo, interpretas que el cliente acepta todos los datos. Si hay corrección, duda, rechazo, ruido o despedida, no invoques crear_reserva."}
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
            description="Cancela de forma definitiva una reserva existente SOLO después de resumir sus datos y recibir una confirmación verbal explícita del cliente. Debe identificarse mediante su código alfanumérico o habiéndose confirmado los datos de la reserva consultada previamente.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "codigo": {"type": "string", "description": "Código de confirmación de la reserva que se desea cancelar"},
                    "nombre": {"type": "string", "description": "Nombre del titular si no dispone de código, pero solo tras haber verificado con consultar_reserva qué reserva concreta es"},
                    "datos_confirmados": {"type": "boolean", "description": "Obligatorio a true únicamente después de que el cliente haya confirmado explícitamente la cancelación tras escuchar el resumen de la reserva."}
                },
                "required": ["datos_confirmados"]
            }
        ),
        types.FunctionDeclaration(
            name="modificar_reserva",
            description="Modifica una reserva existente SOLO después de comprobar disponibilidad, resumir los nuevos datos y recibir una confirmación verbal explícita del cliente. Al ejecutarse, se actualiza la reserva y se envía el comprobante modificado con su código al teléfono del cliente.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "codigo": {"type": "string", "description": "Código actual de la reserva que se va a modificar"},
                    "fecha": {"type": "string", "description": "Nueva fecha en formato YYYY-MM-DD"},
                    "hora": {"type": "string", "description": "Nueva hora en formato HH:MM"},
                    "personas": {"type": "integer", "description": "Nuevo número de personas"},
                    "ubicacion": {"type": "string", "description": f"Nueva zona del restaurante ({location_names}), opcional"},
                    "datos_confirmados": {"type": "boolean", "description": "Obligatorio a true únicamente después de que el cliente haya confirmado explícitamente los nuevos datos resumidos."}
                },
                "required": ["codigo", "fecha", "hora", "personas", "datos_confirmados"]
            }
        )
    ]
    if Config.TRANSFER_ENABLED:
        declaraciones.extend([
            types.FunctionDeclaration(
                name="solicitar_confirmacion_transferencia",
                description=(
                    "Solicita la autorización obligatoria antes de transferir una llamada. "
                    "Úsala únicamente si el cliente ha pedido expresamente hablar con una persona. "
                    "NO transfiere la llamada: devuelve la única pregunta que debes formular y debes esperar "
                    "al siguiente turno del cliente antes de usar transferir_a_camarero."
                ),
                parameters_json_schema={
                    "type": "object",
                    "properties": {},
                },
            ),
            types.FunctionDeclaration(
                name="transferir_a_camarero",
                description=(
                    "Transfiere la llamada en curso a un camarero o encargado real del "
                    "restaurante mediante un número configurado. Antes de usarla, DEBES usar "
                    "solicitar_confirmacion_transferencia y esperar al siguiente turno del cliente. "
                    "Úsala solo después de una respuesta afirmativa clara a esa pregunta, nunca "
                    "inmediatamente tras una primera solicitud. "
                    "No la ofrezcas de forma proactiva ni la uses para reservar, modificar, "
                    "cancelar o consultar carta/horario."
                ),
                parameters_json_schema={
                    "type": "object",
                    "properties": {
                        "motivo": {"type": "string", "description": "Resumen breve de por qué el cliente quiere hablar con una persona; usa algo genérico como 'solicita hablar con una persona' si no lo ha explicado"},
                        "confirmado_por_cliente": {"type": "boolean", "description": "Obligatorio a true únicamente si, después de que le hayas preguntado si quiere transferir la llamada al personal del restaurante, el cliente ha respondido afirmativamente de forma clara."}
                    },
                    "required": ["motivo", "confirmado_por_cliente"]
                }
            )
        ])
    return [types.Tool(function_declarations=declaraciones)]

def ejecutar_herramienta_live(nombre: str, args: dict, gestor) -> dict:
    """
    Ejecuta la herramienta correspondiente utilizando el GestorReservas/ServicioReservas.
    Devuelve un diccionario que será convertido a JSON para Gemini Live.
    """
    servicio = gestor.servicio
    # El servicio real es una fachada; los dobles de tests y adaptadores
    # antiguos pueden exponer el repositorio como ``.db``.
    db = servicio if isinstance(servicio, ServicioReservasReal) else getattr(servicio, "db", servicio)
    
    if nombre == "comprobar_disponibilidad":
        fecha_iso = str(args.get("fecha") or "").strip()
        hora = str(args.get("hora") or "").strip()
        personas = args.get("personas")
        ubicacion = args.get("ubicacion")
        
        faltantes = []
        if not fecha_iso or fecha_iso.lower() in ["null", "none", "indefinida", "desconocida", "0000-00-00", "empty"]:
            faltantes.append("la fecha")
            fecha_iso = None
        else:
            ok_fecha, fecha_o_error = _validar_fecha(fecha_iso)
            if not ok_fecha:
                fecha_actual = datetime.now(
                    ZoneInfo(Config.RESTAURANT_TIMEZONE)
                ).strftime("%Y-%m-%d")
                return {
                    "estado": "fecha_invalida",
                    "reserva_valida": False,
                    "razon": fecha_o_error,
                    "fecha_solicitada": fecha_iso,
                    "fecha_actual": fecha_actual,
                    "mensaje_cliente": (
                        f"La fecha solicitada ({fecha_iso}) ya ha pasado. "
                        f"La fecha local actual es {fecha_actual}. Si el cliente dijo "
                        "'hoy', corrige la fecha a fecha_actual y vuelve a comprobar "
                        "la misma hora; no digas que la hora ha pasado."
                    ),
                }
        if not hora or hora.lower() in ["null", "none", "indefinida", "desconocida", "empty"]:
            faltantes.append("la hora")
            hora = None
        if personas is None or str(personas).strip().lower() in ["null", "none", "empty", "0", ""]:
            faltantes.append("el número de comensales")
            personas = None
        if not ubicacion or ubicacion.lower() in ["null", "none", "indefinida", "desconocida", "empty"]:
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
                    "mensaje_cliente": (
                        "La hora solicitada para hoy ya ha pasado. Podemos buscar otra hora futura o mañana."
                        if hora_pasada
                        else "Esa hora no está dentro del horario de reservas. Podemos buscar otra hora."
                    ),
                }
            hora = val_fh
            
        if faltantes:
            str_falta = " y ".join(faltantes) if len(faltantes) <= 2 else ", ".join(faltantes[:-1]) + f" y {faltantes[-1]}"
            return {
                "estado": "datos_incompletos",
                "reserva_valida": True,
                "datos_faltantes": faltantes,
                "pregunta_cliente": f"Para comprobar la disponibilidad, necesito {str_falta}.",
                "instruccion": "No digas que no hay disponibilidad ni que la cocina está cerrada. Formula únicamente pregunta_cliente.",
            }
        
        ok_pers, val_pers = _validar_personas(personas)
        if not ok_pers:
            return {"disponible": False, "razon": val_pers}
        
        try:
            ubicacion_normalizada = normalizar_ubicacion(ubicacion)
            ubi_id = ubicacion_normalizada["id"] if ubicacion_normalizada else None
                    
            if not ubi_id:
                return {
                    "estado": "ubicacion_invalida",
                    "reserva_valida": False,
                    "razon": f"La ubicación '{ubicacion}' no es válida. Las opciones son: " + ", ".join(u["nombre"] for u in _locations()),
                }

            mesas = db.encontrar_combinacion_mesas_disponibles(fecha_iso, hora, val_pers, ubicacion_id=ubi_id)
            if mesas:
                return {"estado": "disponible", "disponible": True, "mensaje_cliente": "Hay disponibilidad."}
            
            alternativas = db.buscar_huecos_alternativos(fecha_iso, hora, val_pers, ubicacion_id=ubi_id)
            return {
                "estado": "sin_disponibilidad",
                "disponible": False,
                "razon": f"No hay mesas libres a esa hora en {ubicacion}.",
                "alternativas": alternativas,
            }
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
        
        ubicacion_normalizada = normalizar_ubicacion(ubicacion)
        ubi_id = ubicacion_normalizada["id"] if ubicacion_normalizada else None
                    
        if not ubi_id:
            return {"exito": False, "razon": f"La ubicación '{ubicacion}' no es válida o no fue proporcionada. Las opciones son: " + ", ".join(u["nombre"] for u in _locations())}
        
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
            codigo = "".join(secrets.choice(string.digits) for _ in range(6))
            
            resultado = db.crear_reserva_confirmada(
                fecha_iso, hora, val_pers, nombre_limpio, telefono_limpio, codigo,
                ubicacion_id=ubi_id, origen="voz",
            )
            
            if resultado.get("ok"):
                codigo = resultado.get("codigo_confirmacion") or codigo
                fecha_mostrar = datetime.strptime(fecha_iso, "%Y-%m-%d").strftime("%d/%m/%Y")
                from alchify.messaging.service import enviar_comprobante_reserva_async
                enviar_comprobante_reserva_async(nombre_limpio, fecha_mostrar, hora, val_pers, telefono_limpio, codigo, ubicacion_normalizada["nombre"])
                es_wa = getattr(Config, "MESSAGE_MODEL", "whatsapp").lower() == "whatsapp"
                msg_envio = "WhatsApp" if es_wa else "SMS"
                return {"exito": True, "mensaje": f"Reserva confirmada y registrada con éxito. Se ha enviado un comprobante por {msg_envio} al cliente con el código {codigo}.", "codigo": codigo, "reserva_id": resultado.get("reserva_id")}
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
        if not args.get("datos_confirmados"):
            return {
                "exito": False,
                "razon": "PROHIBIDO CANCELAR TODAVÍA. Resume al cliente la reserva que se va a cancelar y pregunta si confirma la cancelación. Espera una respuesta afirmativa explícita antes de volver a llamar a esta herramienta con datos_confirmados=true.",
            }

        codigo = str(args.get("codigo") or "").strip().upper()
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
            
            resultado_cancelacion = db.cancelar_reserva(reserva_id, origen="voz")
            if resultado_cancelacion == "cancelada" or resultado_cancelacion is True:
                from alchify.messaging.service import enviar_cancelacion_async

                enviar_cancelacion_async(reserva["telefono"], reserva.get("nombre"))
                es_wa = getattr(Config, "MESSAGE_MODEL", "whatsapp").lower() == "whatsapp"
                msg_envio = "WhatsApp" if es_wa else "SMS"
                return {"exito": True, "mensaje": f"La reserva ha sido cancelada correctamente. Se ha enviado el resguardo de cancelación por {msg_envio}.", "reserva_id": reserva_id}
            if resultado_cancelacion == "ya_cancelada":
                return {"exito": False, "mensaje": "La reserva ya constaba como cancelada."}
            return {"exito": False, "mensaje": "No se pudo completar la cancelación en el sistema."}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "modificar_reserva":
        if not args.get("datos_confirmados"):
            return {
                "exito": False,
                "razon": "PROHIBIDO MODIFICAR TODAVÍA. Primero comprueba la disponibilidad, resume al cliente todos los nuevos datos y pregunta si confirma el cambio. Espera una respuesta afirmativa explícita antes de volver a llamar a esta herramienta con datos_confirmados=true.",
            }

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
            
            ubicacion_normalizada = normalizar_ubicacion(ubicacion)
            ubi_id = ubicacion_normalizada["id"] if ubicacion_normalizada else None
            if ubicacion and not ubi_id:
                return {"exito": False, "razon": f"La ubicación '{ubicacion}' no es válida. Las opciones son: " + ", ".join(u["nombre"] for u in _locations())}
            
            mesas = db.encontrar_combinacion_mesas_disponibles(fecha_iso, hora, val_pers, exclude_reserva_id=reserva_id, ubicacion_id=ubi_id)
            if not mesas:
                alternativas = db.buscar_huecos_alternativos(fecha_iso, hora, val_pers, ubicacion_id=ubi_id)
                return {"exito": False, "disponible": False, "mensaje": f"No hay mesas libres para esa modificación a las {hora}.", "alternativas": alternativas}
            
            import secrets, string
            nuevo_codigo = "".join(secrets.choice(string.digits) for _ in range(6))
            
            resultado_modificacion = db.modificar_reserva_confirmada(
                reserva_id, fecha_iso, hora, val_pers, nuevo_codigo,
                nueva_ubicacion=ubi_id, origen="voz",
            )
            if isinstance(resultado_modificacion, dict):
                exito_mod = bool(resultado_modificacion.get("ok"))
                nuevo_codigo = resultado_modificacion.get("codigo_confirmacion") or nuevo_codigo
            else:
                exito_mod = False
            if exito_mod:
                fecha_mostrar = datetime.strptime(fecha_iso, "%Y-%m-%d").strftime("%d/%m/%Y")
                from alchify.messaging.service import enviar_comprobante_reserva_async
                ubicacion_comprobante = (ubicacion_normalizada or normalizar_ubicacion(res.get("ubicacion_id")) or {}).get("nombre", "")
                enviar_comprobante_reserva_async(res["nombre"], fecha_mostrar, hora, val_pers, res["telefono"], nuevo_codigo, ubicacion_comprobante)
                es_wa = getattr(Config, "MESSAGE_MODEL", "whatsapp").lower() == "whatsapp"
                msg_envio = "WhatsApp" if es_wa else "SMS"
                return {"exito": True, "mensaje": f"Reserva modificada y confirmada con éxito. Se ha enviado un resguardo por {msg_envio} al cliente.", "nuevo_codigo": nuevo_codigo, "reserva_id": reserva_id}
            return {"exito": False, "mensaje": "Error al procesar la modificación en el sistema."}
        except Exception as e:
            return {"error": str(e)}

    elif nombre == "transferir_a_camarero":
        if not args.get("confirmado_por_cliente"):
            return {
                "exito": False,
                "razon": "PROHIBIDO TRANSFERIR TODAVÍA. Primero pregunta al cliente si quiere que transfieras la llamada al personal del restaurante y espera una respuesta afirmativa clara antes de invocar esta herramienta con confirmado_por_cliente=true.",
            }
        if not Config.TRANSFER_ENABLED:
            return {
                "exito": False,
                "mensaje_cliente": "Ahora mismo no puedo pasarte con nadie, pero puedo ayudarte yo con reservas, carta y horarios.",
            }
        return {
            "exito": True,
            "mensaje_cliente": "Te paso con un compañero del restaurante, no cuelgues.",
        }

    return {"error": "Herramienta desconocida"}

