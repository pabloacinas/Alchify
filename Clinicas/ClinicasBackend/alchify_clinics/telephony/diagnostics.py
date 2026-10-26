"""Diagnóstico correlacionable sin audio, transcripciones ni credenciales."""

import json
import os
import re
import traceback
from datetime import datetime, timezone

from alchify_clinics.config import Config


def safe_text(value: object) -> str:
    text = str(value)[:4000]
    text = re.sub(r"(?i)(bearer\s+)[\w.\-]+", r"\1[redacted]", text)
    text = re.sub(
        r"(?i)((?:api[_-]?key|key|token|password|secret|authorization|handle)[\"']?\s*[=:]\s*[\"']?)[^\"'\s,;}]+",
        r"\1[redacted]",
        text,
    )
    text = re.sub(r"AIza[\w-]{30,}", "[redacted]", text)
    text = re.sub(r"\+\d{7,15}|(?<!\d)\d{9}(?!\d)", "[phone]", text)
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[email]", text)
    return text


# Solo campos documentados del error Google RPC: nunca volcar requests,
# respuestas HTTP completas, headers de autenticación ni variables de entorno.
_ERROR_FIELDS = frozenset(
    {
        "error",
        "code",
        "status",
        "message",
        "details",
        "@type",
        "reason",
        "domain",
        "violations",
        "subject",
        "description",
        "quotaMetric",
        "quotaId",
        "quotaValue",
        "quotaDimensions",
        "quota_metric",
        "quota_id",
        "quota_value",
        "quota_dimensions",
        "retryDelay",
        "retry_delay",
        "metadata",
        "service",
        "consumer",
        "model",
        "location",
        "region",
        "limit",
        "quota_limit",
        "quota_limit_value",
        "quota_location",
        "requestId",
    }
)


def _safe_details(value, depth=0):
    if depth > 8:
        return "[truncated]"
    if isinstance(value, dict):
        return {
            key: _safe_details(item, depth + 1)
            for key, item in value.items()
            if key in _ERROR_FIELDS
        }
    if isinstance(value, list):
        return [_safe_details(item, depth + 1) for item in value[:10]]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return safe_text(value)


def error_details(error: Exception) -> dict:
    result = {"type": type(error).__name__, "message": safe_text(error)}
    for key in ("code", "status", "reason"):
        value = getattr(error, key, None)
        if value is not None:
            result[key] = _safe_details(value)
    for key in ("rcvd", "sent"):
        close = getattr(error, key, None)
        if close is not None:
            result[key] = {
                "code": getattr(close, "code", None),
                "reason": safe_text(getattr(close, "reason", "")),
            }
    details = getattr(error, "details", None)
    if isinstance(details, (dict, list)):
        result["google_rpc"] = _safe_details(details)
        # APIError.__str__ contiene la respuesta completa; conservar solo su
        # mensaje público y los campos RPC autorizados.
        result["message"] = safe_text(getattr(error, "message", type(error).__name__))
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", None)
    if headers is not None:
        result["response_headers"] = {
            name: safe_text(headers[name])
            for name in ("x-request-id", "x-goog-request-id", "retry-after")
            if name in headers
        }
    result["stack"] = [
        {
            "file": frame.filename.replace("\\", "/").rsplit("/", 1)[-1],
            "line": frame.lineno,
            "function": frame.name,
        }
        for frame in traceback.extract_tb(error.__traceback__)[-12:]
    ]
    cause = error.__cause__ or (
        None if error.__suppress_context__ else error.__context__
    )
    if cause is not None:
        result["cause"] = {"type": type(cause).__name__, "message": safe_text(cause)}
    return result


def emit_diagnostic(event: str, *, severity: str = "INFO", **fields) -> str:
    record = {
        "severity": severity,
        "message": f"Telephony: {event}",
        "event": event,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "clinic_id": Config.CLINIC_ID,
        "service": os.getenv("K_SERVICE"),
        "revision": os.getenv("K_REVISION"),
        "process_id": os.getpid(),
        **fields,
    }
    encoded = json.dumps(record, ensure_ascii=False, default=str)
    print(encoded, flush=True)  # Cloud Logging interpreta jsonPayload y severity.
    return encoded
