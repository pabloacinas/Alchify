"""Bucle full-duplex de Gemini Live para micrófono y altavoz locales."""

import asyncio

try:
    from NucleoAlchi.config import Config
    from NucleoAlchi.reservas import GestorReservas
    from NucleoAlchi.voice.audio_io import MicrofonoStream, ReproductorPCM
except ImportError:
    from config import Config
    from reservas import GestorReservas
    from voice.audio_io import MicrofonoStream, ReproductorPCM

from .client import crear_configuracion_live, obtener_cliente_live
from .orchestrator import LiveTurnOrchestrator, crear_herramienta_procesar_turno
from .session import GeminiLiveSession


INSTRUCCIONES_PUENTE = """

Reglas obligatorias de ejecución:
- Para CADA turno del usuario llama a procesar_turno_alchi con su transcripción literal.
- No respondas usando conocimiento propio ni anticipes una respuesta antes de la herramienta.
- Cuando la herramienta responda, pronuncia exactamente el campo 'texto', sin resumirlo,
  reformularlo, añadir comentarios ni mencionar herramientas o datos internos.
"""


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
    gestor = GestorReservas(llm_client=cliente_texto)
    historial = []
    reproductor = ReproductorPCM(sample_rate=Config.LIVE_OUTPUT_SAMPLE_RATE)
    print(f"[Salida de audio: {reproductor.nombre_dispositivo}]", flush=True)
    cliente_live = obtener_cliente_live()
    herramienta = crear_herramienta_procesar_turno()
    config = crear_configuracion_live(
        system_instruction + INSTRUCCIONES_PUENTE,
        tools=[herramienta],
    )
    orchestrator = LiveTurnOrchestrator(
        cliente_texto,
        carta_md,
        horario_md,
        gestor,
        historial,
        procesador_turno=procesar_turno,
    )
    adaptador = GeminiLiveSession(
        cliente_live,
        Config.GEMINI_LIVE_MODEL,
        config,
        orchestrator=orchestrator,
        require_tool_before_audio=True,
    )

    def on_interrupted():
        reproductor.cancelar()

    def on_audio(pcm_bytes):
        reproductor.reanudar()
        reproductor.reproducir(pcm_bytes)

    def on_input_transcription(texto, final):
        if final and texto.strip():
            print(f"\nTú: {texto.strip()}")

    def on_output_transcription(texto, final):
        if texto:
            print(texto, end="\n" if final else "", flush=True)

    blocksize = Config.LIVE_INPUT_SAMPLE_RATE * Config.LIVE_INPUT_CHUNK_MS // 1000
    try:
        with MicrofonoStream(
            sample_rate=Config.LIVE_INPUT_SAMPLE_RATE,
            blocksize=blocksize,
        ) as microfono:
            async with adaptador.conectar() as session:
                print("[Gemini Live conectado. Escuchando...]", flush=True)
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
    print("  ASISTENTE ALCHI - GEMINI LIVE  ")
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