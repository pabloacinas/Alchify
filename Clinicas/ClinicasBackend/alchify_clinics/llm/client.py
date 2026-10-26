from google import genai
from google.genai.types import HttpOptions

from alchify_clinics.config import Config


_cliente_instancia = None


def obtener_cliente():
    global _cliente_instancia
    if _cliente_instancia is None:
        _cliente_instancia = genai.Client(
            vertexai=True,
            project=Config.GCP_PROJECT_ID,
            location=Config.GEMINI_TEXT_LOCATION,
            http_options=HttpOptions(api_version="v1"),
        )
    return _cliente_instancia
