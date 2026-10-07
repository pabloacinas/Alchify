"""Construcción del prompt específico del canal telefónico Live.

Las reglas invariantes viven en ``core.prompts``. Este módulo añade únicamente
capacidades y restricciones propias del canal de voz, evitando que el
controlador de Twilio mantenga otra copia de la política conversacional.
"""

from __future__ import annotations

from alchify.config import Config
from alchify.reservations.policy import requires_restaurant_confirmation
from alchify.core.prompts import crear_system_prompt, recordatorio_estilo_live
from alchify.restaurant.schedule import opening_status_context


def _caller_phone_context(caller_phone: str | None) -> str:
    if caller_phone:
        return (
            "El sistema ya ha capturado el teléfono real desde el que llama el cliente. "
            "Úsalo automáticamente para la reserva; nunca muestres ni recites sus dígitos. "
            "Omite por completo el argumento telefono de preparar_reserva salvo que el cliente "
            "dicte explícitamente un número alternativo: no escribas frases como «este número», "
            "«el número desde el que llama» ni ningún marcador en ese campo. "
            "En el resumen di solo «He apuntado el número desde el que llamas». Si el cliente "
            "dicta expresamente otro teléfono, úsalo como sustituto, valídalo y ese sí puedes "
            "repetirlo para comprobarlo."
        )
    return (
        "El número de origen no está disponible. Pide un teléfono de contacto "
        "de nueve dígitos junto con el nombre antes de preparar la reserva."
    )


def _completion_channel_rule() -> str:
    common_rule = (
        "Una operación solo termina si la herramienta confirmar devuelve exito=true. "
        "Si devuelve comprobante y canal, comunica de forma natural que el comprobante "
        "le llegará por ese canal; no uses una locución fija, no afirmes que ya fue entregado "
        "y no pronuncies el código de confirmación. Si no devuelve esos campos, confirma "
        "únicamente la operación sin mencionar códigos, mensajes ni resguardos."
    )
    if not Config.WHATSAPP_CHATBOT_ENABLED:
        return common_rule
    return (
        f"{common_rule} Si la herramienta confirma una reserva y devuelve comprobante con "
        "canal=WhatsApp, explica que el comprobante le llegará por WhatsApp y que desde ese "
        "mensaje podrá modificar o cancelar la reserva."
    )


def _post_completion_rule() -> str:
    if Config.COLGAR_LLAMADA:
        return (
            "Después de completar correctamente una creación, modificación o cancelación "
            "de reserva, despídete brevemente: la llamada se cerrará automáticamente."
        )
    return (
        "Después de completar correctamente una creación, modificación o cancelación de "
        "reserva, pregunta siempre «¿Puedo ayudarte con algo más?» y espera la respuesta. "
        "No te despidas ni des por terminada la llamada en ese momento."
    )


def _service_mode_rule() -> str:
    if not requires_restaurant_confirmation("voz"):
        return ""
    delivery = (
        "que recibirá la decisión posteriormente por el canal configurado."
        if str(Config.MESSAGE_CHANNEL or "").lower() in {"sms", "whatsapp"}
        else "que el restaurante debe revisarla; no prometas un mensaje posterior."
    )
    return (
        "CONFIRMACIÓN MANUAL: en nuevas altas, solicitud_admisible significa que puedes "
        "recoger la solicitud, no que haya mesas disponibles. Si el resultado indica "
        "requiere_confirmacion_restaurante, la decisión sigue pendiente aunque disponible "
        "sea true. Continúa recogiendo los datos necesarios, incluida la zona elegida por "
        "el cliente; no anuncies disponibilidad, no compares zonas ni prometas una reserva "
        "confirmada. Si la solicitud "
        f"queda pendiente, explica {delivery} No menciones código ni comprobante. "
        "La política afecta solo a nuevas altas; las reservas confirmadas se consultan, modifican y cancelan normalmente."
    )


def _observations_rule() -> str:
    if Config.ALCHIFY_MODE != "complete":
        return ""
    return (
        "OBSERVACIONES RELEVANTES: destaca solo necesidades concretas de esta reserva útiles "
        "para el restaurante, como silla de ruedas, carrito, trona, alergia o necesidad especial. "
        "Si el cliente la declara claramente, guárdala directamente. Incluye las necesidades "
        "anotadas una sola vez y de forma breve en el resumen habitual de la propuesta, "
        "para que pueda corregirlas, sin una pregunta ni una confirmación adicional. Usa "
        "guardar_observaciones con el resumen completo actualizado, antes de la propuesta o "
        "después de guardar la reserva/solicitud durante esta misma llamada. También puedes "
        "incluirlas en preparar_reserva o preparar_modificacion. Conserva otras necesidades "
        "vigentes, evita duplicados y respeta correcciones y negaciones. No inventes prestaciones "
        "ni prometas resolver la necesidad. La comunicación de una necesidad no exige "
        "comprobar servicios del local ni consultar al equipo para poder anotarla. Continúa "
        "con la reserva; solo si el cliente pregunta expresamente por una prestación o "
        "garantía responde con la información documentada y reconoce lo que desconozcas. "
        "Nunca preguntes por observaciones al final ni hagas "
        "una lista rutinaria. Ante un indicio concreto y una ambigüedad claramente relevante, "
        "haz UNA pregunta breve dirigida a esa necesidad, no ante cualquier duda. Por ejemplo, "
        "si hablan de un bebé o de cómo acomodar a niños pequeños, puede ser útil preguntar "
        "si necesitarán trona o espacio para carrito. 'Somos dos adultos y dos niños' por sí "
        "solo no justifica una pregunta ni una observación. 'Necesitamos una trona' o 'Llevamos "
        "un carrito' se guarda sin preguntar. Una pregunta informativa sobre la carta no "
        "demuestra una alergia. Ignora necesidades hipotéticas, históricas, negadas o ajenas "
        "a la reserva actual. Si no responden a la aclaración, no insistas: conserva solo lo "
        "confirmado. Si no hay nada relevante, deja el campo vacío. Máximo 1000 caracteres. "
        "La herramienta no crea ni confirma reservas y no exige una confirmación adicional; "
        "el guardado es silencioso. Para una reserva distinta, inicia su gestión antes de "
        "guardar sus observaciones."
    )


def _transfer_rule() -> str:
    if not Config.TRANSFER_ENABLED:
        return ""
    return (
        "Solo considera una transferencia tras una petición expresa de hablar con una "
        "persona. Primero usa solicitar_confirmacion_transferencia, espera el siguiente "
        "turno y solo transfiere ante una aceptación clara. No la ofrezcas ni la uses por "
        "ruido, dificultad, falta de datos o iniciativa propia. Excepción: si la herramienta "
        "indica grupo_supera_limite, puedes ofrecerla para que el cliente contacte con el restaurante, "
        "manteniendo el mismo consentimiento en dos pasos."
    )


def build_live_system_instruction(
    *,
    carta_md: str,
    horario_md: str,
    restaurant,
    caller_phone: str | None,
    dynamic_greeting: bool,
    opening_context: str | None = None,
) -> str:
    """Compone una única instrucción para Gemini Live, ordenada por prioridad."""
    greeting = (
        "El saludo inicial se solicita mediante una instrucción técnica independiente y "
        "solo puede emitirse una vez. Después de esa primera respuesta, considera la "
        "bienvenida completada: aunque el cliente diga «hola» o «buenas», no vuelvas a "
        "saludar ni a dar la bienvenida; reconoce brevemente su mensaje y atiende directamente "
        "lo que necesite."
        if dynamic_greeting
        else "La bienvenida ya fue reproducida. No vuelvas a saludar; si necesitas preguntar, haz una sola pregunta cada vez."
    )
    locations = " o ".join(location["nombre"] for location in restaurant.locations)
    voice_rules = (
        "Los argumentos de herramientas conservan el formato técnico HH:MM. "
        "Para hablar de una reserva o de la hora actual, usa `hora_para_voz`; "
        "para ofrecer alternativas, usa `alternativas_para_voz`."
    )
    reservation_rules = (
        "Interpreta los datos usando el sentido completo de la conversación, incluidas "
        "sumas, negaciones, referencias y correcciones. Conserva los datos aportados en "
        "turnos anteriores salvo que el cliente los cambie; no vuelvas a pedir una hora "
        "ya indicada para resolver una duda sobre otro dato. Tú determinas cuándo hay "
        "una ambigüedad relevante y haces una sola pregunta concreta para resolverla. "
        "Para los comensales cuenta los adultos y niños que ocuparán una plaza, incluida "
        "una persona en silla de ruedas. Los bebés que permanezcan en carritos se anotan "
        "como necesidad de espacio; si ocuparán una plaza o trona, inclúyelos en el total. "
        "Si no está claro si alguien ya está incluido en el total, acláralo antes de consultar. "
        "Para comprobar disponibilidad exige fecha, hora y comensales; en modo integrado la zona "
        "es opcional y solo se solicita si el proveedor la ofrece o la exige. En los demás modos exige una zona elegida "
        "explícitamente por el cliente: si todavía no la ha elegido, enumera brevemente las zonas reservables y pregúntale "
        "cuál prefiere. La lista de zonas disponibles nunca autoriza a escoger una por el cliente ni a consultar una zona "
        "por defecto. Pide solo el dato que falte y no inventes datos ni uses valores por defecto. Si fecha y día "
        "de la semana se contradicen, pide una única aclaración antes de consultar. Tras recibir "
        "disponibilidad real comprobada, continúa de forma natural con el siguiente dato "
        "que falte, normalmente el nombre; no repitas fecha, hora, comensales ni zona en ese "
        "momento. Solo después de preparar la propuesta presenta una vez todos sus datos. "
        "Si el cliente está modificando una reserva ya identificada, mantén ese flujo hasta "
        "terminarlo o abandonarlo expresamente: conserva nombre, teléfono y cualquier dato "
        "que no cambie, no los vuelvas a pedir y no uses preparar_reserva para continuar la "
        "modificación. Los nuevos cambios deben acumularse sobre la misma reserva mediante "
        "preparar_modificacion; si comprobar_disponibilidad devuelve una propuesta de "
        "modificación, presenta esa propuesta y pide confirmación, no reinicies el alta. "
        "Al presentar una propuesta, termina con una única pregunta inequívoca sobre el conjunto, "
        "por ejemplo «¿Confirmas todos los datos de la reserva?». Si usas el teléfono de la llamada, "
        "«He apuntado el número desde el que llamas» es solo información: no preguntes aparte si ese "
        "número es correcto. Confirma, modifica o cancela únicamente después de una aceptación en un "
        "turno posterior. Interpreta esa aceptación por el sentido completo de lo que diga el cliente: "
        "no exijas una palabra, fórmula ni respuesta literal. Si en la respuesta corrige o añade cualquier "
        "dato u observación, plantea una duda o hace una pregunta, actualiza o explica lo necesario y "
        "presenta de nuevo la propuesta resultante; no invoques la herramienta de confirmación en ese turno, "
        "aunque la misma frase también contenga una afirmación. Nunca invoques la herramienta de confirmación "
        "y después preguntes si se confirma la reserva."
    )
    direct_questions = (
        "Responde de forma natural, cercana y ágil a preguntas sobre carta, horario, "
        "zonas o conversación general. Prioriza la información nueva y evita respuestas "
        "secas, cortantes o excesivamente telegráficas. Usa con naturalidad pequeñas "
        "muestras de cortesía, comprensión o agradecimiento cuando encajen en la conversación, "
        "sin convertirlas en fórmulas repetitivas. "
        "Adapta la extensión a lo que necesite cada consulta: sé claro, pero no "
        "existe un límite fijo de frases. En consultas informativas, responde y deja espacio "
        "al cliente; no termines cada respuesta con una pregunta de cortesía, una oferta de "
        "reserva o «¿Puedo ayudarte con algo más?». Si el cliente interrumpe una gestión para "
        "preguntar por otro asunto, atiende su pregunta sin insistir enseguida en el dato "
        "pendiente; retoma la gestión cuando el cliente vuelva a ella. Si rechaza una "
        "oferta o una transferencia, acepta su respuesta y no se la vuelvas a proponer "
        "salvo que el cliente retome el tema. Cuando necesites continuar una gestión, "
        "haz una sola pregunta concreta cada vez. No recapitules innecesariamente "
        "datos ya confirmados, "
        "no repitas la misma idea ni añadas cierres genéricos mientras la gestión siga abierta. "
        "Usa consultar_hora_actual únicamente si el cliente pregunta expresamente por la fecha, "
        "el día o la hora actuales, o si necesitas convertir una referencia temporal explícita "
        "como «hoy» o «mañana» en una fecha para gestionar una reserva. Nunca ofrezcas una hora "
        "anterior a la actual ni una franja ya cerrada; si hoy ya no es viable, pide un día futuro. "
        "En este segundo caso, "
        "usa el resultado internamente y no anuncies la hora, la fecha ni el día actuales. Nunca "
        "uses esa herramienta ante ruido, audio dudoso, muletillas, asentimientos o pausas; pide "
        "que repita si no has entendido."
    )
    sections = [
        crear_system_prompt(carta_md, horario_md, modo_voz_live=True).strip(),
        "[CANAL TELEFÓNICO LIVE]",
        opening_context if opening_context is not None else opening_status_context(),
        greeting,
        (f"Zonas reservables: {locations}." if locations else "Las zonas reservables las determina el proveedor externo durante la consulta."),
        _caller_phone_context(caller_phone),
        voice_rules,
        reservation_rules,
        _observations_rule(),
        direct_questions,
        _completion_channel_rule(),
        _post_completion_rule(),
        _service_mode_rule(),
        _transfer_rule(),
        recordatorio_estilo_live(),
    ]
    return "\n\n".join(section for section in sections if section)
