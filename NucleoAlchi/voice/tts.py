"""Text-to-Speech con Cloud TTS y Edge TTS usando un único modelo de voz."""
from google.cloud import texttospeech as tts
import asyncio
import audioop

from config import Config

_cliente = None


def _get_cliente():
    global _cliente
    if _cliente is None:
        _cliente = tts.TextToSpeechClient()
    return _cliente


def _voz_streaming():
    return tts.VoiceSelectionParams(
        language_code=Config.TTS_LANGUAGE,
        name=Config.VOZ_GOOGLE_CLOUD_TTS,
    )


def _audio_config_streaming():
    # streaming_synthesize solo admite PCM (raw int16 sin cabecera) a 24kHz
    return tts.StreamingAudioConfig(
        audio_encoding=tts.AudioEncoding.PCM,
        sample_rate_hertz=Config.TTS_SAMPLE_RATE,
    )


def _sintetizar_streaming_edge(frases_iter, reproductor, cancel_event):
    import edge_tts
    import miniaudio
    
    async def async_edge():
        for frase in frases_iter:
            if cancel_event is not None and cancel_event.is_set():
                return
            if not frase.strip():
                continue
                
            com = edge_tts.Communicate(frase, getattr(Config, "VOZ_EDGE_TTS", "es-ES-AlvaroNeural"))
            data = b""
            async for chunk in com.stream():
                if cancel_event is not None and cancel_event.is_set():
                    return
                if chunk["type"] == "audio":
                    data += chunk["data"]
            
            if data:
                try:
                    decoded = miniaudio.decode(data)
                    pcm16 = decoded.samples
                    if decoded.nchannels == 2:
                        pcm16 = audioop.tomono(pcm16, 2, 0.5, 0.5)
                    
                    if decoded.sample_rate != Config.TTS_SAMPLE_RATE:
                        pcm16, _ = audioop.ratecv(pcm16, 2, 1, decoded.sample_rate, Config.TTS_SAMPLE_RATE, None)
                    reproductor.reproducir(pcm16)
                except Exception as e:
                    print(f"Error decodificando audio edge-tts: {e}")

    # Ejecutar el coroutine en un nuevo event loop sincrónico
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(async_edge())
    finally:
        loop.close()


def sintetizar_streaming(frases_iter, reproductor, cancel_event=None, on_primer_frame=None):
    """Toma un iterable de frases y va alimentando el reproductor PCM."""
    engine = getattr(Config, "TTS_ENGINE", "google")
    if engine == "edge-tts":
        _sintetizar_streaming_edge(frases_iter, reproductor, cancel_event)
    else:
        cliente = _get_cliente()
        _streaming_chirp(cliente, frases_iter, reproductor, cancel_event, on_primer_frame=on_primer_frame)


def _streaming_chirp(cliente, frases_iter, reproductor, cancel_event, on_primer_frame=None):
    iterator = iter(frases_iter)
    try:
        primera_frase = next(iterator)
    except StopIteration:
        return

    config = tts.StreamingSynthesizeConfig(
        voice=_voz_streaming(),
        streaming_audio_config=_audio_config_streaming(),
    )
    config_req = tts.StreamingSynthesizeRequest(streaming_config=config)

    def requests():
        yield config_req
        if not (cancel_event is not None and cancel_event.is_set()):
            if primera_frase.strip():
                yield tts.StreamingSynthesizeRequest(
                    input=tts.StreamingSynthesisInput(text=primera_frase)
                )
        for frase in iterator:
            if cancel_event is not None and cancel_event.is_set():
                return
            if not frase.strip():
                continue
            yield tts.StreamingSynthesizeRequest(
                input=tts.StreamingSynthesisInput(text=frase)
            )

    try:
        for response in cliente.streaming_synthesize(requests=requests()):
            if cancel_event is not None and cancel_event.is_set():
                return
            if response.audio_content:
                reproductor.reproducir(response.audio_content)
                if on_primer_frame:
                    on_primer_frame()
                    on_primer_frame = None
    except Exception as e:
        print(f"\n[TTS Google] Error en streaming_synthesize: {e}")


def hablar_texto(texto, reproductor):
    """Helper síncrono para frases sueltas (saludos, errores)."""
    sintetizar_streaming(iter([texto]), reproductor)


def _sintetizar_telefonia_edge(texto):
    import edge_tts
    import miniaudio
    
    async def async_sintetizar():
        com = edge_tts.Communicate(texto, getattr(Config, "VOZ_EDGE_TTS", "es-ES-AlvaroNeural"))
        data = b""
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                data += chunk["data"]
        return data
        
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        mp3_data = loop.run_until_complete(async_sintetizar())
    finally:
        loop.close()

    if not mp3_data:
        return b""
        
    try:
        decoded = miniaudio.decode(mp3_data)
        pcm16 = decoded.samples
        if decoded.nchannels == 2:
            pcm16 = audioop.tomono(pcm16, 2, 0.5, 0.5)
        
        if decoded.sample_rate != Config.TELEFONIA_SAMPLE_RATE:
            pcm16, _ = audioop.ratecv(pcm16, 2, 1, decoded.sample_rate, Config.TELEFONIA_SAMPLE_RATE, None)
            
        return audioop.lin2ulaw(pcm16, 2)
    except Exception as e:
        print(f"Error decodificando audio edge-tts para telefonia: {e}")
        return b""


def _sintetizar_telefonia_google(texto):
    cliente = _get_cliente()
    voz = tts.VoiceSelectionParams(
        language_code=Config.TTS_LANGUAGE,
        name=Config.VOZ_GOOGLE_CLOUD_TTS,
    )
    audio_cfg = tts.AudioConfig(
        audio_encoding=tts.AudioEncoding.LINEAR16,
        sample_rate_hertz=Config.TELEFONIA_SAMPLE_RATE,
    )
    resp = cliente.synthesize_speech(
        input=tts.SynthesisInput(text=texto),
        voice=voz,
        audio_config=audio_cfg,
    )
    
    pcm16 = resp.audio_content
    # Extraer los frames correctamente leyendo la cabecera WAV si la hay
    if pcm16[:4] == b"RIFF":
        import wave
        import io
        with wave.open(io.BytesIO(pcm16), "rb") as w:
            pcm16 = w.readframes(w.getnframes())
            if w.getframerate() != Config.TELEFONIA_SAMPLE_RATE:
                pcm16, _ = audioop.ratecv(pcm16, 2, 1, w.getframerate(), Config.TELEFONIA_SAMPLE_RATE, None)
    
    # PCM16 mono -> mu-law (1 byte por muestra).
    return audioop.lin2ulaw(pcm16, 2)


def sintetizar_telefonia(texto):
    """Sintetiza una frase y la devuelve como bytes mu-law (PCMU) a 8 kHz.

    Twilio Media Streams espera audio mu-law mono a 8 kHz.
    """
    if not texto or not texto.strip():
        return b""

    engine = getattr(Config, "TTS_ENGINE", "google")
    if engine == "edge-tts":
        return _sintetizar_telefonia_edge(texto)
    else:
        return _sintetizar_telefonia_google(texto)

def _sintetizar_streaming_telefonia_google(cliente, frases_iter, outbound_queue, activo_checker, logger=None, on_primer_frame=None):
    iterator = iter(frases_iter)
    try:
        primera_frase = next(iterator)
    except StopIteration:
        return

    config = tts.StreamingSynthesizeConfig(
        voice=_voz_streaming(),
        streaming_audio_config=_audio_config_streaming(),
    )
    config_req = tts.StreamingSynthesizeRequest(streaming_config=config)

    def requests():
        yield config_req
        if not (activo_checker and not activo_checker()):
            if primera_frase.strip():
                yield tts.StreamingSynthesizeRequest(
                    input=tts.StreamingSynthesisInput(text=primera_frase)
                )
        for frase in iterator:
            if activo_checker and not activo_checker():
                return
            if not frase.strip():
                continue
            yield tts.StreamingSynthesizeRequest(
                input=tts.StreamingSynthesisInput(text=frase)
            )

    try:
        buffer_8k = b""
        state = None
        
        for response in cliente.streaming_synthesize(requests=requests()):
            if activo_checker and not activo_checker():
                return
            pcm24 = response.audio_content
            if pcm24:
                # 1. Resamplear PCM 24kHz -> 8kHz
                pcm8, state = audioop.ratecv(pcm24, 2, 1, Config.TTS_SAMPLE_RATE, Config.TELEFONIA_SAMPLE_RATE, state)
                # 2. Convertir PCM 8kHz mono -> Mu-Law 8kHz
                mulaw = audioop.lin2ulaw(pcm8, 2)
                buffer_8k += mulaw
                
                # 3. Trocear y encolar
                while len(buffer_8k) >= Config.TELEFONIA_FRAME_BYTES:
                    frame = buffer_8k[:Config.TELEFONIA_FRAME_BYTES]
                    buffer_8k = buffer_8k[Config.TELEFONIA_FRAME_BYTES:]
                    outbound_queue.put(frame)
                    if on_primer_frame:
                        on_primer_frame()
                        on_primer_frame = None
                    
        if buffer_8k:
            outbound_queue.put(buffer_8k)
            
    except Exception as e:
        msg = f"\n[TTS Google] Error en streaming_synthesize telefonia: {e}"
        if logger:
            logger.error(msg)
        else:
            print(msg)

def sintetizar_streaming_telefonia(frases_iter, outbound_queue, activo_checker=None, logger=None, on_primer_frame=None):
    engine = getattr(Config, "TTS_ENGINE", "google")
    if engine == "edge-tts":
        for frase in frases_iter:
            if activo_checker and not activo_checker():
                break
            mulaw = _sintetizar_telefonia_edge(frase)
            for i in range(0, len(mulaw), Config.TELEFONIA_FRAME_BYTES):
                outbound_queue.put(mulaw[i:i+Config.TELEFONIA_FRAME_BYTES])
                if on_primer_frame:
                    on_primer_frame()
                    on_primer_frame = None
    else:
        cliente = _get_cliente()
        _sintetizar_streaming_telefonia_google(cliente, frases_iter, outbound_queue, activo_checker, logger=logger, on_primer_frame=on_primer_frame)
