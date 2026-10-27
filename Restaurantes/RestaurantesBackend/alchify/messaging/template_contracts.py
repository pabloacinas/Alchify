"""Contratos compartidos por los envíos y la auditoría de plantillas Twilio."""

import re


RESERVATION_TEMPLATE = "TWILIO_WHATSAPP_CONTENT_SID_COMPROBANTE_CHATBOT"
CANCELLATION_TEMPLATE = "TWILIO_WHATSAPP_CONTENT_SID_CANCELACION"
TEMPLATE_FIELDS = {
    RESERVATION_TEMPLATE: ("nombre", "restaurante", "fecha", "hora", "personas", "codigo", "ubicacion", "observaciones_y_ayuda"),
    CANCELLATION_TEMPLATE: ("nombre", "restaurante"),
    **{
        f"TWILIO_WHATSAPP_CONTENT_SID_PEDIDO_{modalidad}_{evento}":
            ("nombre", "referencia", "restaurante", "total") if evento == "ACEPTADO"
            else ("nombre", "referencia", "restaurante")
        for modalidad, eventos in {
            "RECOGIDA": ("ACEPTADO", "RECHAZADO", "LISTO"),
            "DOMICILIO": ("ACEPTADO", "RECHAZADO", "ENVIADO"),
        }.items()
        for evento in eventos
    },
}


def template_keys(setting: str) -> set[str]:
    return {str(index) for index in range(1, len(TEMPLATE_FIELDS[setting]) + 1)}


def normalize_variables(setting: str, variables: dict) -> dict[str, str]:
    """Nunca dejar que Twilio sustituya una variable por su ejemplo de aprobación."""
    if not isinstance(variables, dict) or set(variables) != template_keys(setting):
        raise ValueError("variables_plantilla_invalidas")
    normalized = {}
    for key, value in variables.items():
        if value is None or isinstance(value, (dict, list, bool)):
            raise ValueError("variables_plantilla_invalidas")
        text = " ".join(str(value).split())
        if not text or len(text) > 1600:
            raise ValueError("variables_plantilla_invalidas")
        normalized[key] = text
    return normalized


def audit_template(setting: str, content: dict) -> list[str]:
    """Compara el cuerpo real y sus defaults sin usarlos como datos del cliente."""
    expected = template_keys(setting)
    body = content.get("types", {}).get("twilio/text", {}).get("body")
    if not isinstance(body, str):
        return ["La plantilla debe tener un cuerpo twilio/text."]
    placeholders = set(re.findall(r"{{\s*([^{}]+?)\s*}}", body))
    errors = []
    if placeholders != expected:
        errors.append(f"Variables del cuerpo: {sorted(placeholders)}; esperadas: {sorted(expected)}.")
    defaults = content.get("variables") or {}
    if not isinstance(defaults, dict) or set(defaults) != expected:
        errors.append("Los ejemplos/defaults no coinciden con las variables del contrato.")
    return errors
