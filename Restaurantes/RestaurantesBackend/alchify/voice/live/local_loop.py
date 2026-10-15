"""Bucle full-duplex de Gemini Live para micrófono y altavoz locales."""

import asyncio

from alchify.config import Config
from alchify.voice.local_audio import MicrofonoStream, ReproductorPCM
from alchify.restaurant.runtime import get_restaurant_config

from .client import crear_configuracion_live, obtener_cliente_live
from .orchestrator import LiveTurnOrchestrator
from .reservations import LiveReservationContext
from .session import GeminiLiveSession
from .tools import obtener_herramientas_live


def _siguiente_chunk(iterador):
    try:
        return next(iterador)
    except StopIteration:
        return None


async def _fuente_microfono(microfono):
    iterador = iter(microfono.chunks())
    while True:
        chunk = await asyncio.to_thread(_siguiente_chunk, iterador)
        if chunk is None:
            return
        yield chunk


async def _ejecutar_bucle_live(
    cliente_texto,
    carta_md,
    horario_md,
    procesar_turno,
    system_instruction,
):
    reservation_context = LiveReservationContext()
    reproductor = ReproductorPCM(sample_rate=Config.LIVE_OUTPUT_SAMPLE_RATE)
    print(f"[Salida de audio: {reproductor.nombre_dispositivo}]", flush=True)
    
    cliente_live = obtener_cliente_live()
    
    config = crear_configuracion_live(
        system_instruction,
        tools=obtener_herramientas_live(),
    )
    
    orchestrator = LiveTurnOrchestrator(
        gestor=reservation_context,
        logger=print
    )
    
    adaptador = GeminiLiveSession(
        cliente_live,
        Config.GEMINI_LIVE_MODEL,
        config,
        orchestrator=orchestrator,
        require_tool_before_audio=False, # Now Gemini speaks directly
    )
    transcripcion_salida = []

    def on_interrupted():
        reproductor.cancelar()

    def on_audio(pcm_bytes):
        reproductor.reanudar()
        reproductor.reproducir(pcm_bytes)

    def on_input_transcription(texto, final):
        if final and texto.strip():
            orchestrator.registrar_turno_cliente(texto)
            if orchestrator.debe_retener_audio_proximo_turno():
                adaptador.retener_siguiente_respuesta_para_herramienta()
            print(f"\nTú: {texto.strip()}")

    def on_output_transcription(texto, final):
        if texto:
            transcripcion_salida.append(texto)
            print(texto, end="\n" if final else "", flush=True)
        if final:
            locucion = "".join(transcripcion_salida).strip()
            transcripcion_salida.clear()
            if locucion:
                orchestrator.registrar_turno_asistente(locucion)

    blocksize = Config.LIVE_INPUT_SAMPLE_RATE * Config.LIVE_INPUT_CHUNK_MS // 1000
    try:
        with MicrofonoStream(
            sample_rate=Config.LIVE_INPUT_SAMPLE_RATE,
            blocksize=blocksize,
        ) as microfono:
            async with adaptador.conectar() as session:
                print("[Gemini Live conectado. Escuchando...]", flush=True)
                
                # Opcional: Mandamos un estímulo inicial en texto para que salude
                await session.send_realtime_input(text="El usuario acaba de conectarse a la llamada. Salúdale brevemente.")
                
                await asyncio.gather(
                    adaptador.enviar_audio(
                        session,
                        _fuente_microfono(microfono),
                        Config.LIVE_INPUT_SAMPLE_RATE,
                    ),
                    adaptador.recibir(
                        session,
                        on_audio=on_audio,
                        on_interrupted=on_interrupted,
                        on_input_transcription=on_input_transcription,
                        on_output_transcription=on_output_transcription,
                    ),
                )
    finally:
        reproductor.cerrar()


def iniciar_bucle_voz_live(
    cliente_texto,
    carta_md,
    horario_md,
    procesar_turno,
    system_instruction,
):
    """Punto de entrada síncrono para el modo de terminal existente."""
    print("\n" + "=" * 60)
    print(f"  ASISTENTE {get_restaurant_config().assistant_name.upper()} - GEMINI LIVE  ")
    print("=" * 60 + "\n")
    try:
        asyncio.run(
            _ejecutar_bucle_live(
                cliente_texto,
                carta_md,
                horario_md,
                procesar_turno,
                system_instruction,
            )
        )
    except KeyboardInterrupt:
        print("\nAdiós.")
    except Exception as exc:
        print(f"\n[VOZ LIVE] Error: {exc}")
