"""Cliente y configuración de sesión para Vertex AI Gemini Live."""

from google import genai
from google.genai import types

from alchify.config import Config


_cliente_live = None


def obtener_metadatos_economia_live() -> tuple[str, str]:
    """Devuelve el servicio y ámbito de precios del proveedor Live activo."""
    Config.validate_live_provider()
    if Config.GEMINI_LIVE_PROVIDER == "gemini_api":
        return "gemini-api-live", "global"
    return "vertex-ai-live", Config.GEMINI_LIVE_LOCATION


def obtener_cliente_live():
    """Crea o devuelve el cliente Live del proveedor configurado."""
    global _cliente_live
    if _cliente_live is None:
        Config.validate_live_provider()
        if Config.GEMINI_LIVE_PROVIDER == "gemini_api":
            _cliente_live = genai.Client(
                api_key=Config.GEMINI_API_KEY,
            )
        else:
            if not Config.GCP_PROJECT_ID:
                raise RuntimeError("GCP_PROJECT_ID es obligatorio para usar Gemini Live con Vertex AI")
            _cliente_live = genai.Client(
                vertexai=True,
                project=Config.GCP_PROJECT_ID,
                location=Config.GEMINI_LIVE_LOCATION,
                http_options=types.HttpOptions(api_version="v1beta1"),
            )
    return _cliente_live


def crear_configuracion_live(system_instruction, tools=None, session_handle=None):
    """Construye la configuración base speech-to-speech de una sesión Live."""
    if not system_instruction or not system_instruction.strip():
        raise ValueError("system_instruction no puede estar vacío")
    Config.validate_live_provider()

    # ``transparent`` es una extensión de Vertex AI. Gemini Developer API
    # admite reanudar sesiones mediante el handle, pero rechaza ese campo.
    session_resumption_args = {"handle": session_handle}
    if Config.GEMINI_LIVE_PROVIDER == "vertex":
        session_resumption_args["transparent"] = True

    speech_config_args = {
        "voice_config": types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(
                voice_name=Config.LIVE_VOICE_NAME,
            ),
        ),
    }
    # Gemini Developer API rechaza ``language_code`` para algunos modelos
    # Live nativos. Al omitirlo, el modelo detecta el idioma del audio.
    if Config.GEMINI_LIVE_PROVIDER == "vertex":
        speech_config_args["language_code"] = Config.LIVE_LANGUAGE

    if Config.GEMINI_LIVE_PROVIDER == "gemini_api":
        automatic_activity_detection = types.AutomaticActivityDetection(
            disabled=True,
        )
    else:
        automatic_activity_detection = types.AutomaticActivityDetection(
            start_of_speech_sensitivity=types.StartSensitivity.START_SENSITIVITY_LOW,
            end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_LOW,
            silence_duration_ms=Config.LIVE_SILENCE_DURATION_MS,
            prefix_padding_ms=200,
        )

    return types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        temperature=Config.TEMPERATURE,
        system_instruction=system_instruction,
        speech_config=types.SpeechConfig(**speech_config_args),
        realtime_input_config=types.RealtimeInputConfig(
            activity_handling=types.ActivityHandling.NO_INTERRUPTION,
            automatic_activity_detection=automatic_activity_detection,
        ),
        tools=tools or None,
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        session_resumption=types.SessionResumptionConfig(**session_resumption_args),
    )
