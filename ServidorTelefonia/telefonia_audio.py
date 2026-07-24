"""Adaptador de audio entre Twilio Media Streams y el pipeline de voz de Alchi.

Twilio envía y espera audio mu-law (PCMU) mono a 8 kHz, troceado en frames de
20 ms (160 bytes) y codificado en base64 dentro de mensajes JSON por WebSocket.

Este módulo ofrece:
- `TwilioInboundStream`: una cola de bytes mu-law que expone `.chunks()`, la
  misma interfaz que `MicrofonoStream`, para poder reutilizar `transcribir_streaming`.
- helpers para trocear audio mu-law en frames listos para enviar a Twilio.
"""
import audioop
import queue

try:
    from NucleoAlchi.config import Config
except ImportError:
    from config import Config


# Sentinela para indicar que la llamada ha terminado y `.chunks()` debe parar.
_FIN = object()


class TwilioInboundStream:
    """Cola thread-safe de audio mu-law entrante con interfaz tipo MicrofonoStream.

    El handler WebSocket (asyncio) llama a `put()` con cada frame recibido de
    Twilio; el hilo de la llamada consume el audio mediante `chunks()`, que es
    un generador bloqueante igual que el del micrófono local.
    """

    def __init__(self):
        self._cola = queue.Queue()
        self._cerrado = False

    def put(self, datos_mulaw):
        """Encola un frame de audio mu-law recibido de Twilio."""
        if not self._cerrado and datos_mulaw:
            self._cola.put(datos_mulaw)

    def clear(self):
        """Descarta el audio acumulado (p. ej. el captado mientras el bot hablaba)."""
        try:
            while True:
                self._cola.get_nowait()
        except queue.Empty:
            pass

    def close(self):
        """Marca el stream como cerrado y desbloquea cualquier `chunks()` activo."""
        self._cerrado = True
        self._cola.put(_FIN)

    def chunks(self):
        """Generador bloqueante de bytes mu-law hasta cierre o inactividad larga."""
        while True:
            try:
                item = self._cola.get(timeout=30.0)
            except queue.Empty:
                return
            if item is _FIN or self._cerrado:
                return
            yield item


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
