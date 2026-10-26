"""Adaptadores Web Push y Expo Push sin estado."""

from __future__ import annotations

import json
from dataclasses import dataclass

import httpx

from alchify_clinics.config import Config


@dataclass(frozen=True)
class PushResult:
    ok: bool
    error: str | None = None
    ticket: str | None = None
    invalid_destination: bool = False


def _payload(event, *, sound: bool) -> dict:
    data = event.snapshot
    titles = {
        "alta": "Nueva cita",
        "modificacion": "Cita modificada",
        "cancelacion": "Cita cancelada",
        "solicitud": "Cita por confirmar",
        "aceptacion": "Cita aceptada",
        "rechazo": "Cita rechazada",
    }
    return {
        "title": titles[event.event_type],
        "body": f"{data.get('nombre')} · {data.get('inicio')} · {data.get('codigo_confirmacion')}",
        "sound": "default" if sound else None,
        "data": {
            "cita_id": event.appointment_id,
            "notification_id": event.id,
            "event_type": event.event_type,
            "pendiente": data.get("estado") == "pendiente",
        },
    }


def _send_web(subscription, payload: dict) -> PushResult:
    if not Config.VAPID_PRIVATE_KEY:
        return PushResult(False, "vapid_no_configurado")
    try:
        from pywebpush import WebPushException, webpush

        webpush(
            subscription_info={
                "endpoint": subscription.endpoint,
                "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
            },
            data=json.dumps(payload),
            vapid_private_key=Config.VAPID_PRIVATE_KEY,
            vapid_claims={"sub": Config.VAPID_SUBJECT},
            timeout=10,
        )
        return PushResult(True)
    except WebPushException as error:
        status = getattr(getattr(error, "response", None), "status_code", None)
        return PushResult(
            False,
            f"web_push_{status or 'error'}",
            invalid_destination=status in {404, 410},
        )
    except Exception:
        return PushResult(False, "web_push_error")


def _send_expo(subscription, payload: dict) -> PushResult:
    headers = {"Content-Type": "application/json"}
    if Config.EXPO_ACCESS_TOKEN:
        headers["Authorization"] = f"Bearer {Config.EXPO_ACCESS_TOKEN}"
    try:
        response = httpx.post(
            "https://exp.host/--/api/v2/push/send",
            headers=headers,
            json={
                "to": subscription.endpoint,
                "title": payload["title"],
                "body": payload["body"],
                "sound": payload["sound"],
                "data": payload["data"],
                "priority": "high",
            },
            timeout=10,
        )
        response.raise_for_status()
        ticket = response.json().get("data", {})
        if ticket.get("status") == "ok":
            return PushResult(True, ticket=ticket.get("id"))
        error = (
            ticket.get("details", {}).get("error")
            or ticket.get("message")
            or "expo_error"
        )
        return PushResult(
            False, str(error), invalid_destination=error == "DeviceNotRegistered"
        )
    except (httpx.HTTPError, ValueError):
        return PushResult(False, "expo_transport_error")


def send_push(subscription, event, *, sound: bool) -> PushResult:
    payload = _payload(event, sound=sound)
    return (
        _send_web(subscription, payload)
        if subscription.platform == "web"
        else _send_expo(subscription, payload)
    )


def check_expo_receipts(ticket_ids: list[str]) -> dict[str, dict]:
    """Consulta receipts; Expo puede tardar, por lo que ausencias se conservan para otra pasada."""
    if not ticket_ids:
        return {}
    headers = {"Content-Type": "application/json"}
    if Config.EXPO_ACCESS_TOKEN:
        headers["Authorization"] = f"Bearer {Config.EXPO_ACCESS_TOKEN}"
    try:
        response = httpx.post(
            "https://exp.host/--/api/v2/push/getReceipts",
            headers=headers,
            json={"ids": ticket_ids},
            timeout=10,
        )
        response.raise_for_status()
        return response.json().get("data", {})
    except (httpx.HTTPError, ValueError):
        return {}
