"""Cliente y configuración de sesión para Vertex AI Gemini Live."""

from google import genai
from google.genai import types

try:
    from NucleoAlchi.config import Config
except ImportError:
    from config import Config


_cliente_live = None


def obtener_cliente_live():
    """Crea o devuelve el cliente Live para Vertex AI Gemini Live."""
    global _cliente_live
    if _cliente_live is None:
        if not Config.GCP_PROJECT_ID:
            raise RuntimeError("GCP_PROJECT_ID es obligatorio para usar Gemini Live")
        _cliente_live = genai.Client(
            vertexai=True,
            project=Config.GCP_PROJECT_ID,
            location=Config.GCP_LOCATION,
            http_options=types.HttpOptions(api_version="v1beta1"),
        )
    return _cliente_live


def crear_configuracion_live(system_instruction, tools=None, session_handle=None):
    """Construye la configuración base speech-to-speech de una sesión Live."""
    if not system_instruction or not system_instruction.strip():
        raise ValueError("system_instruction no puede estar vacío")

    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        temperature=Config.TEMPERATURE,
        system_instruction=system_instruction,
        speech_config=types.SpeechConfig(
            language_code=Config.LIVE_LANGUAGE,
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                    voice_name=Config.LIVE_VOICE_NAME,
                ),
            ),
        ),
        realtime_input_config=types.RealtimeInputConfig(
            activity_handling=types.ActivityHandling.NO_INTERRUPTION,
            automatic_activity_detection=types.AutomaticActivityDetection(
                start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_LOW,
                end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_LOW,
                silence_duration_ms=1000,
                prefix_padding_ms=200,
            ),
        ),
        tools=tools or None,
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        session_resumption=types.SessionResumptionConfig(
            handle=session_handle,
            transparent=True,
        ),
    )