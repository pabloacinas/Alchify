"""Adaptador de audio entre Twilio Media Streams y Gemini Live.

Twilio envía y espera audio mu-law (PCMU) mono a 8 kHz, troceado en frames de
20 ms (160 bytes) y codificado en base64 dentro de mensajes JSON por WebSocket.

Este módulo ofrece helpers para trocear y convertir audio entre mu-law 8 kHz y PCM16 para Gemini Live.
"""
import audioop
import io
import wave
from pathlib import Path

from alchify.config import Config
from alchify.restaurant.runtime import _greeting_period, get_restaurant_config


def trocear_frames(datos_mulaw, tam_frame=None):
    """Divide bytes mu-law en frames de tamaño fijo (20 ms por defecto).

    El último frame se rellena con silencio mu-law (0xFF) para completar 20 ms.
    """
    tam = tam_frame or Config.TELEFONIA_FRAME_BYTES
    for inicio in range(0, len(datos_mulaw), tam):
        frame = datos_mulaw[inicio:inicio + tam]
        if len(frame) < tam:
            frame = frame + b"\xff" * (tam - len(frame))
        yield frame


def es_silencio_mulaw(frame_mulaw, umbral_rms=500):
    """Indica si un frame mu-law contiene silencio o audio residual mínimo."""

    if not frame_mulaw:
        return True
    pcm = audioop.ulaw2lin(frame_mulaw, 2)
    return audioop.rms(pcm, 2) <= umbral_rms


_CACHE_SALUDO_MULAW = {}


def cargar_aviso_error_mulaw():
    """Aviso incluido en la imagen; no necesita Gemini, Storage ni un sintetizador."""
    with wave.open(str(Path(__file__).with_name('assets') / 'error_conexion.wav'), 'rb') as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, 8000):
            raise ValueError('El aviso local debe ser PCM16 mono a 8 kHz')
        return list(trocear_frames(audioop.lin2ulaw(wav.readframes(wav.getnframes()), 2)))


def cargar_saludo_mulaw(nombre_voz=None):
    """Carga el audio pregrabado del saludo inicial, lo convierte a mu-law 8kHz y devuelve una lista de frames."""
    if not nombre_voz:
        nombre_voz = Config.LIVE_VOICE_NAME
    config = get_restaurant_config()
    period = _greeting_period(timezone=config.timezone)
    voz_key = f"{config.restaurant_id}:{nombre_voz.lower()}:{period}"
    if voz_key in _CACHE_SALUDO_MULAW:
        return _CACHE_SALUDO_MULAW[voz_key]

    try:
        greeting_wav = config.greeting_wavs.get(period)
        if greeting_wav is None:
            raise RuntimeError(f"No hay saludo disponible para {period}")
        with wave.open(io.BytesIO(greeting_wav), "rb") as wf:
            framerate = wf.getframerate()
            nchannels = wf.getnchannels()
            sampwidth = wf.getsampwidth()
            frames = wf.readframes(wf.getnframes())

        if nchannels == 2:
            frames = audioop.tomono(frames, sampwidth, 0.5, 0.5)

        if sampwidth != 2:
            frames = audioop.lin2lin(frames, sampwidth, 2)

        if framerate != Config.TELEFONIA_SAMPLE_RATE:
            frames, _ = audioop.ratecv(frames, 2, 1, framerate, Config.TELEFONIA_SAMPLE_RATE, None)

        mulaw_data = audioop.lin2ulaw(frames, 2)

        lista_frames = list(trocear_frames(mulaw_data))
        _CACHE_SALUDO_MULAW[voz_key] = lista_frames
        return lista_frames
    except Exception as e:
        print(f"[TELEFONIA AUDIO] Error cargando saludo pregrabado: {e}")
        return []


class TwilioToLiveAudio:
    """Convierte streaming mu-law 8 kHz de Twilio a PCM16 16 kHz para Live."""

    def __init__(self):
        self._rate_state = None

    def convertir(self, datos_mulaw):
        if not datos_mulaw:
            return b""
        pcm_8k = audioop.ulaw2lin(datos_mulaw, 2)
        pcm_16k, self._rate_state = audioop.ratecv(
            pcm_8k,
            2,
            1,
            Config.TELEFONIA_SAMPLE_RATE,
            Config.LIVE_INPUT_SAMPLE_RATE,
            self._rate_state,
        )
        return pcm_16k

    def reset(self):
        self._rate_state = None


class LiveToTwilioAudio:
    """Convierte PCM16 24 kHz de Live a frames mu-law 8 kHz de Twilio."""

    def __init__(self, frame_bytes=None):
        self.frame_bytes = frame_bytes or Config.TELEFONIA_FRAME_BYTES
        self._rate_state = None
        self._pendiente = bytearray()

    def convertir(self, pcm_24k):
        if not pcm_24k:
            return []
        if len(pcm_24k) % 2:
            raise ValueError("El audio PCM16 de Gemini Live debe tener bytes pares")

        pcm_8k, self._rate_state = audioop.ratecv(
            pcm_24k,
            2,
            1,
            Config.LIVE_OUTPUT_SAMPLE_RATE,
            Config.TELEFONIA_SAMPLE_RATE,
            self._rate_state,
        )
        self._pendiente.extend(audioop.lin2ulaw(pcm_8k, 2))

        frames = []
        while len(self._pendiente) >= self.frame_bytes:
            frames.append(bytes(self._pendiente[:self.frame_bytes]))
            del self._pendiente[:self.frame_bytes]
        return frames

    def reset(self):
        self._rate_state = None
        self._pendiente.clear()
