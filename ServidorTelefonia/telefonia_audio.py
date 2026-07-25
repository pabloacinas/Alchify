"""Adaptador de audio entre Twilio Media Streams y Gemini Live.

Twilio envía y espera audio mu-law (PCMU) mono a 8 kHz, troceado en frames de
20 ms (160 bytes) y codificado en base64 dentro de mensajes JSON por WebSocket.

Este módulo ofrece helpers para trocear y convertir audio entre mu-law 8 kHz y PCM16 para Gemini Live.
"""
import audioop

try:
    from NucleoAlchi.config import Config
except ImportError:
    from config import Config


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
