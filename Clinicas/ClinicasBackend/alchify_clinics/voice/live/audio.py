"""Contratos de audio PCM usados por Gemini Live."""

from google.genai import types


PCM16_BYTES_POR_MUESTRA = 2


def tamano_frame_pcm(sample_rate, duracion_ms, canales=1):
    """Devuelve el tamaño exacto de un frame PCM16 para la duración indicada."""
    if sample_rate <= 0 or duracion_ms <= 0 or canales <= 0:
        raise ValueError("sample_rate, duracion_ms y canales deben ser positivos")

    bytes_frame = sample_rate * duracion_ms * canales * PCM16_BYTES_POR_MUESTRA
    if bytes_frame % 1000:
        raise ValueError("La duración no produce un número entero de bytes PCM16")
    return bytes_frame // 1000


def iterar_frames_pcm(pcm_bytes, sample_rate, duracion_ms, incluir_parcial=True):
    """Divide PCM16 en frames conservando opcionalmente el último frame parcial."""
    tamano = tamano_frame_pcm(sample_rate, duracion_ms)
    limite = (
        len(pcm_bytes) if incluir_parcial else len(pcm_bytes) - len(pcm_bytes) % tamano
    )
    for inicio in range(0, limite, tamano):
        frame = pcm_bytes[inicio : inicio + tamano]
        if frame:
            yield frame


def crear_blob_pcm(pcm_bytes, sample_rate):
    """Crea el blob PCM16 con el MIME type exigido por Gemini Live."""
    if not pcm_bytes:
        raise ValueError("El audio PCM no puede estar vacío")
    if sample_rate <= 0:
        raise ValueError("sample_rate debe ser positivo")
    if len(pcm_bytes) % PCM16_BYTES_POR_MUESTRA:
        raise ValueError("PCM16 debe contener un número par de bytes")

    return types.Blob(
        data=pcm_bytes,
        mime_type=f"audio/pcm;rate={sample_rate}",
    )
