"""Controlador asíncrono de Twilio Media Streams para Gemini Live."""

import asyncio
import base64
import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NUCLEO_PATH = os.path.join(PROJECT_ROOT, "NucleoAlchi")
if NUCLEO_PATH not in sys.path:
    sys.path.insert(0, NUCLEO_PATH)

from config import Config
from main import crear_system_prompt
from reservas import GestorReservas
from voice.live.client import crear_configuracion_live, obtener_cliente_live
from voice.live.orchestrator import LiveTurnOrchestrator
from voice.live.session import GeminiLiveSession
from voice.live.tools import obtener_herramientas_live

try:
    from .telefonia_audio import LiveToTwilioAudio, TwilioToLiveAudio, cargar_saludo_mulaw, trocear_frames
    from .telefonia_logger import close_call_logger, get_call_logger
except ImportError:
    from telefonia_audio import LiveToTwilioAudio, TwilioToLiveAudio, cargar_saludo_mulaw, trocear_frames
    from telefonia_logger import close_call_logger, get_call_logger


_FIN = object()
_MARCA_FIN = object()


class ControladorTelefoniaLive:
    """Controlador que puentea el audio en streaming entre Twilio Voice y Gemini Live."""

    def __init__(self, ws, stream_sid, telefono, cliente_texto, carta_md, horario_md, logger=print):
        self.ws = ws
        self.stream_sid = stream_sid
        self.telefono = telefono
        self.cliente_texto = cliente_texto
        self.carta_md = carta_md
        self.horario_md = horario_md
        self.log = logger
        self.activo = True
        self._inicio_llamada = time.monotonic()
        self._primer_frame_enviado = False
        self._tool_response_at = None

        self._entrada = asyncio.Queue()
        self._salida = asyncio.Queue()
        self._send_lock = asyncio.Lock()
        self._codec_entrada = TwilioToLiveAudio()
        self._codec_salida = LiveToTwilioAudio()
        self._generacion_audio = 0
        self._transcripcion_salida = []
        self._cuelgue_pendiente = False
        self._esperando_despedida = False
        self._audio_terminal_iniciado = False
        self._saludo_completado = False
        self._mark_enviado = False
        self._mark_nombre = f"alchi-fin-{stream_sid}"
        self._timeout_cuelgue_task = None

        self.gestor = GestorReservas(llm_client=cliente_texto)
        self.orchestrator = LiveTurnOrchestrator(
            gestor=self.gestor,
            logger=logger,
        )
        
        system_instruction = crear_system_prompt(carta_md, horario_md)
        es_whatsapp = Config.MESSAGE_MODEL.lower() == "whatsapp"

        # Normalizar el teléfono del llamante: quitar prefijo +34 y dejar solo 9 dígitos si es posible
        _tel_raw = str(telefono or "").strip()
        _tel_limpio = _tel_raw.replace("+34", "").replace("+", "").replace(" ", "").replace("-", "")
        _telefono_llamante = _tel_limpio if (_tel_limpio.isdigit() and len(_tel_limpio) >= 9) else None
        _bloque_telefono = (
            f"TELÉFONO DEL LLAMANTE (dato real del sistema telefónico): El cliente está llamando desde el número {_telefono_llamante}. "
            f"ÚSALO AUTOMÁTICAMENTE para la reserva sin preguntarle por su teléfono. Sin embargo, en el paso final de confirmación, DEBES recitar este número en voz alta para que el cliente lo verifique."
            if _telefono_llamante
            else
            "TELÉFONO DEL LLAMANTE: El sistema no ha podido identificar el número de origen de esta llamada (figura como 'desconocido' o enmascarado). "
            "Deberás pedirle explícitamente un número de teléfono de contacto (9 dígitos), además de su nombre."
        )

        instrucciones_agente = f"""{system_instruction}

REGLAS ESTRICTAS DE SALUDO INICIAL Y NATURALIDAD CONVERSACIONAL (TELEFONÍA EN VIVO):
- SALUDO YA EMITIDO POR EL SISTEMA: Al iniciar esta llamada, el sistema telefónico ya le ha reproducido mecánicamente al cliente tu saludo oficial de bienvenida: "{Config.VOZ_SALUDO_INICIAL}". ESA FRASE YA ESTÁ DICHA Y EL CLIENTE LA ACABA DE ESCUCHAR.
- PROHIBIDO REPETIR EL SALUDO O LA BIENVENIDA: ESTÁ TOTALMENTE PROHIBIDO volver a saludar (no digas "hola", "buenas", "bienvenido", ni derivados) ni repetir introducciones en tus respuestas. Dado que el cliente ya escuchó el saludo de bienvenida, responde directamente yendo al grano de lo que solicita.
- NATURALIDAD ANTE SALUDOS O INTERRUPCIONES: Si al empezar a hablar el cliente dice simplemente "Hola", "Buenas" o inicia el contacto de saludo, no le respondas saludando de nuevo. Contéstale directamente de forma fresca y muy breve preguntando por el servicio (por ejemplo: "Dime, ¿en qué te puedo ayudar?", "¿Qué querías pedir?", "¿Para qué día y hora deseas la reserva?"). Sé conciso y al grano sin repetir ningún saludo.

{_bloque_telefono}

FORMATO DE HORA AL HABLAR:
- Cuando menciones una hora al cliente, SIEMPRE usa el formato coloquial español de 12 horas. Nunca digas "veintidós", "veintiuno", "catorce", etc. Traduce siempre al formato natural: "las diez de la noche" (no "las veintidós"), "las nueve y media de la noche" (no "las veintiuna treinta"), "las dos del mediodía" o "las dos de la tarde" (no "las catorce"). Los clientes hablan en formato de 12 horas y tú también debes hacerlo.
- Cuando el cliente diga una hora como "a las 9", "a las 10 y media", etc., SIEMPRE interpreta esas horas en el contexto de un restaurante: comidas (de 1 de la tarde a 3 y media) o cenas (de 8 y media a 11 de la noche). Por ejemplo, "a las 9" significa las 21:00 (cena), "a las 2" significa las 14:00 (comida). Nunca interpretes horas de madrugada o mañana temprana.

REGLAS ESTRICTAS PARA RESERVAS Y USO DE HERRAMIENTAS:
1. Pide al cliente la fecha, hora, número de personas y dónde prefiere sentarse (Comedor o Terraza). ¡DEBES ESPERAR SU RESPUESTA ANTES DE CONTINUAR! NUNCA inventes ni asumas estos datos ni uses fechas o datos de ejemplo/prueba.
2. Obligatorio para reservar: usa la herramienta 'comprobar_disponibilidad', pero ÚNICAMENTE cuando el usuario haya dicho con claridad y explícitamente los cuatro datos concretos (fecha, hora, personas y ubicación). Si falta alguno de los datos o el usuario duda, ESTÁ TOTALMENTE PROHIBIDO ASUMIR O INVENTAR VALORES POR DEFECTO (como 21:00, 2 personas o Terraza). Si no tienes los 4 datos verbalizados explícitamente, NO inventes nada: deja los campos faltantes en null/vacíos al llamar a la herramienta o pregunta en voz alta al cliente qué prefiere y ESPERA su respuesta.
3. Tratamiento de ruido e interferencias: Si escuchas ruido de fondo, respiraciones, sílabas incomprensibles o palabras cortas sin sentido, NUNCA intentes adivinar intenciones ni llames a ninguna herramienta. Pide amablemente que te repitan la frase o qué necesitan.
4. Si hay disponibilidad, pide el nombre a quien hacer la reserva. Si el sistema NO pudo identificar el teléfono del llamante, pídele también su teléfono (9 dígitos). ¡ESPERA SU RESPUESTA REAL! NUNCA invoques 'crear_reserva' con valores 'null', vacíos o inventados.
5. TELÉFONO DE CONTACTO - REGLA CRÍTICA ANTI-INVENCIÓN: Debes usar automáticamente el número del llamante indicado arriba si existe. Si no existe, debes pedírselo explícitamente al cliente. ESTÁ ABSOLUTAMENTE PROHIBIDO inventar, deducir o usar un número falso.
6. CLIENTES SIN MÓVIL O SIN TELÉFONO: Si el cliente afirma NO tener teléfono, no tener móvil, no usar SMS/WhatsApp o se niega a proporcionar su número o nombre, ESTÁ TOTALMENTE PROHIBIDO inventar un teléfono falso (ej: 600000000) o llamar a 'crear_reserva'. Explícale con amabilidad que sin un número de teléfono móvil es técnicamente imposible tramitar y confirmar la reserva en el sistema, y desestima o finaliza el proceso con educación sin llamar a ninguna herramienta.
7. PASO OBLIGATORIO DE CONFIRMACIÓN DE DATOS: Cuando tengas TODOS los datos reales validados (fecha, hora, personas, ubicación, nombre y teléfono), ANTES de llamar a 'crear_reserva', DEBES REPETIR AL USUARIO TODOS LOS DATOS (incluyendo leer el número de teléfono dígito a dígito) para ver si son correctos. Por ejemplo: "Para confirmar, reserva para [personas] personas el día [fecha] a las [hora] en [ubicación], a nombre de [nombre] con número de teléfono [lee el número de 9 dígitos]. ¿Es correcto?". ES OBLIGATORIO QUE LEAS EL NÚMERO DE TELÉFONO EN VOZ ALTA. ¡ESPERA LA CONFIRMACIÓN AFIRMATIVA DEL CLIENTE!
7.1. Si el cliente corrige o modifica algún dato durante este paso de confirmación, DEBES volver a repetirle todos los datos actualizados y volver a pedirle su confirmación afirmativa ANTES de continuar.
8. Cuando el cliente confirme verbalmente que todos los datos son correctos (con un "sí" u otra afirmación clara), invoca la herramienta 'crear_reserva'. NUNCA la invoques si la última respuesta del cliente contenía una corrección de datos en lugar de una confirmación. Tras llamarla y si devuelve éxito, infórmale: "Estupendo, tu reserva queda confirmada. Te acabamos de enviar un resguardo y el código de reserva a tu teléfono. ¡Muchas gracias por elegir Alchi Burger y hasta pronto!". Y despídete para colgar.
9. CONSULTA, CANCELACIÓN Y MODIFICACIÓN: Si el cliente desea consultar, cancelar o modificar una reserva ya existente:
   - Para CONSULTAR: pídele el código alfanumérico o búscalo por su nombre usando la herramienta 'consultar_reserva'.
   - Para CANCELAR: asegúrate de saber el código alfanumérico de la reserva (y pídelo si no lo ha dicho) o localízalo primero con 'consultar_reserva', pidiéndole siempre confirmación final verbal antes de ejecutar la herramienta 'cancelar_reserva'. Tras cancelar con éxito, despídete.
   - Para MODIFICAR: solicita el código actual y los nuevos datos de fecha, hora y comensales. ANTES de ejecutar 'modificar_reserva', repítele al cliente los nuevos datos para que te confirme que son correctos. Cuando confirme afirmativamente, invoca 'modificar_reserva', indícale que recibirá su nuevo resguardo al móvil y despídete.
"""

        system_instruction = instrucciones_agente
        
        config = crear_configuracion_live(
            system_instruction,
            tools=obtener_herramientas_live(),
        )
        self.live = GeminiLiveSession(
            obtener_cliente_live(),
            Config.GEMINI_LIVE_MODEL,
            config,
            orchestrator=self.orchestrator,
            require_tool_before_audio=False,
        )

    def recibir_mulaw(self, datos_mulaw):
        if not self.activo or not datos_mulaw:
            return
        pcm_16k = self._codec_entrada.convertir(datos_mulaw)
        if pcm_16k:
            self._entrada.put_nowait(pcm_16k)

    def detener(self):
        if not self.activo:
            return
        self.activo = False
        self._entrada.put_nowait(_FIN)

    async def _fuente_audio(self):
        while self.activo:
            item = await self._entrada.get()
            if item is _FIN:
                return
            if not self._saludo_completado:
                # Bloquear audio del usuario/ruido hacia Gemini hasta que termine su saludo inicial
                continue
            yield item

    async def _enviar_json(self, datos):
        async with self._send_lock:
            await self.ws.send_text(json.dumps(datos))

    def _encolar_frame(self, frame):
        self._salida.put_nowait((self._generacion_audio, frame))

    async def _on_audio(self, pcm_24k):
        if self._esperando_despedida:
            self._esperando_despedida = False
            
        if self._tool_response_at is not None:
            latencia = time.monotonic() - self._tool_response_at
            self.log(f"[LATENCIA] LIVE tool response -> primer audio: {latencia:.2f}s")
            self._tool_response_at = None
        if self._cuelgue_pendiente:
            self._audio_terminal_iniciado = True
        for frame in self._codec_salida.convertir(pcm_24k):
            self._encolar_frame(frame)

    async def _on_interrupted(self):
        if not self._saludo_completado:
            self.log("[LIVE] Intento de barge-in ignorado durante el saludo inicial.")
            return
        self._generacion_audio += 1
        self._codec_salida.reset()
        while True:
            try:
                self._salida.get_nowait()
            except asyncio.QueueEmpty:
                break
        await self._enviar_json({
            "event": "clear",
            "streamSid": self.stream_sid,
        })
        self.log(f"[LIVE] Barge-in: audio pendiente descartado ({self.telefono}).")
        if self._cuelgue_pendiente and not self._mark_enviado:
            self.log("[LIVE] Barge-in durante despedida. Colgando inmediatamente.")
            await self._colgar()

    def _on_input_transcription(self, texto, final):
        if final and texto.strip():
            self.log(f"[LIVE] Usuario: {texto.strip()!r}")

    def _on_output_transcription(self, texto, final):
        if texto:
            self._transcripcion_salida.append(texto)
        if final:
            frase = "".join(self._transcripcion_salida).strip()
            if frase:
                self.log(f"[LIVE] Alchi: {frase!r}")
            self._transcripcion_salida.clear()

    def _on_turn_complete(self):
        if not self._saludo_completado:
            self._saludo_completado = True
            self.log("[LIVE] Saludo inicial por LLM completado. Habilitando micrófono e interrupciones.")
        if self._cuelgue_pendiente and not self._esperando_despedida and not self._mark_enviado:
            self._enviar_mark_cuelgue()

    def _on_tool_response(self, function_call, function_response):
        resultado = function_response.response or {}
        self.log(f"[LIVE] Herramienta {function_call.name} ejecutada. Resultado: {resultado}")
        self._tool_response_at = time.monotonic()
        
        if function_call.name in ("crear_reserva", "modificar_reserva", "cancelar_reserva") and resultado.get("exito"):
            self._cuelgue_pendiente = True
            self._esperando_despedida = True

    def _enviar_mark_cuelgue(self):
        self._mark_enviado = True
        self._encolar_frame(_MARCA_FIN)

    async def _colgar(self):
        self.activo = False
        self.log(f"[LIVE] Cerrando llamada de {self.telefono}.")
        await self._enviar_json({"event": "clear", "streamSid": self.stream_sid})
        self.ws.application_state.cuelgue_requerido = True

    async def _forzar_cuelgue(self):
        await asyncio.sleep(30)
        if self.activo:
            self.log("[LIVE] Timeout esperando mark de Twilio; cerrando llamada.")
            await self._colgar()

    async def _enviar_audio_twilio(self):
        while self.activo:
            try:
                item = await asyncio.wait_for(self._salida.get(), timeout=0.1)
                gen, frame = item
                if gen != self._generacion_audio:
                    continue

                if frame is _MARCA_FIN:
                    await self._enviar_json({
                        "event": "mark",
                        "streamSid": self.stream_sid,
                        "mark": {"name": self._mark_nombre}
                    })
                    if not self._timeout_cuelgue_task:
                        self._timeout_cuelgue_task = asyncio.create_task(self._forzar_cuelgue())
                    continue

                payload = base64.b64encode(frame).decode("utf-8")
                msg = {
                    "event": "media",
                    "streamSid": self.stream_sid,
                    "media": {"payload": payload}
                }
                await self._enviar_json(msg)

                if not self._primer_frame_enviado:
                    self._primer_frame_enviado = True
                    latencia = time.monotonic() - self._inicio_llamada
                    self.log(f"[LATENCIA] L0 (primer audio a Twilio): {latencia:.2f}s")
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self.log(f"[LIVE] Error en envío a Twilio: {e}")
                break

    async def _desbloquear_saludo(self, duracion_s):
        await asyncio.sleep(duracion_s)
        if not self._saludo_completado and self.activo:
            self._saludo_completado = True
            self.log("[LIVE] Reproducción del saludo pregrabado completada. Habilitando micrófono e interrupciones.")

    async def ejecutar(self):
        self.log(f"[LIVE] Iniciando sesión para {self.telefono}.")

        task_twilio = asyncio.create_task(self._enviar_audio_twilio())
        try:
            frames_saludo = cargar_saludo_mulaw(Config.LIVE_VOICE_NAME)
            if frames_saludo:
                duracion_ms = len(frames_saludo) * 20
                duracion_s = duracion_ms / 1000.0
                self.log(f"[LIVE] Emitiendo saludo inicial pregrabado a Twilio ({duracion_ms}ms)...")
                for frame in frames_saludo:
                    self._encolar_frame(frame)
                asyncio.create_task(self._desbloquear_saludo(duracion_s))
                # Esperar a que la cola de salida se vacíe para garantizar que Twilio reciba TODOS
                # los frames antes de que conectar() con Google pueda bloquear el event loop
                while not self._salida.empty() and self.activo:
                    await asyncio.sleep(0.01)
                await asyncio.sleep(0.05)

            async with self.live.conectar() as session:
                if frames_saludo:
                    self.log("[LIVE] Sesión de Gemini Live conectada. Escuchando flujo de audio del usuario...")
                else:
                    self.log("[LIVE] Solicitando saludo inicial al modelo Gemini Live...")
                    await session.send_realtime_input(
                        text=f"El cliente acaba de responder la llamada. Salúdalo de inmediato con un tono cercano diciendo exactamente esta frase: '{Config.VOZ_SALUDO_INICIAL}'"
                    )
                
                await asyncio.gather(
                    self.live.enviar_audio(session, self._fuente_audio(), 16000),
                    self.live.recibir(
                        session,
                        on_audio=self._on_audio,
                        on_interrupted=self._on_interrupted,
                        on_input_transcription=self._on_input_transcription,
                        on_output_transcription=self._on_output_transcription,
                        on_turn_complete=self._on_turn_complete,
                        on_tool_response=self._on_tool_response,
                    ),
                )
        except Exception as e:
            self.log(f"[LIVE] Excepción en bucle principal: {e}")
        finally:
            self.detener()
            task_twilio.cancel()

        self.log(f"[LIVE] Sesión finalizada para {self.telefono}.")

    async def procesar_evento_twilio(self, msg_json):
        evento = msg_json.get("event")
        if evento == "media":
            payload = msg_json["media"]["payload"]
            self.recibir_mulaw(base64.b64decode(payload))
        elif evento == "mark":
            nombre_mark = msg_json["mark"]["name"]
            if nombre_mark == self._mark_nombre:
                self.log("[LIVE] Twilio confirmó la reproducción del audio final.")
                await self._colgar()
        elif evento == "stop":
            self.log("[LIVE] Stream detenido por Twilio.")
            self.detener()


async def gestionar_media_live(ws, cliente_texto, carta_md, horario_md, logger=print):
    logger("[LIVE] Conexión WebSocket de Twilio aceptada.")
    stream_sid = None
    telefono = None
    controlador = None
    call_logger = None

    try:
        while True:
            msg = await ws.receive_text()
            datos = json.loads(msg)
            evento = datos.get("event")
            
            if evento == "connected":
                logger("[LIVE] Twilio 'connected' event recibido, esperando 'start'...")
                continue
                
            if evento == "start":
                start = datos.get("start", {})
                stream_sid = start.get("streamSid") or datos.get("streamSid")
                params = start.get("customParameters", {}) or {}
                telefono = params.get("From") or params.get("telefono") or "desconocido"
                
                call_logger = get_call_logger(telefono)
                logger = lambda msg: call_logger.info(msg)
                
                logger(f"[LIVE] Start recibido: streamSid={stream_sid}, telefono={telefono}")
                
                controlador = ControladorTelefoniaLive(
                    ws, stream_sid, telefono, cliente_texto, carta_md, horario_md, logger=logger
                )
                
                tarea_ejecucion = asyncio.create_task(controlador.ejecutar())
                break
            else:
                logger(f"[LIVE] Evento inesperado esperando inicio: {evento}")
                return
        
        while controlador.activo:
            try:
                mensaje = await asyncio.wait_for(ws.receive_text(), timeout=1.0)
                await controlador.procesar_evento_twilio(json.loads(mensaje))
            except asyncio.TimeoutError:
                continue
    except Exception as e:
        logger(f"[LIVE] Error en bucle de WebSocket: {e}")
    finally:
        if controlador:
            controlador.detener()
        if call_logger:
            close_call_logger(call_logger)
