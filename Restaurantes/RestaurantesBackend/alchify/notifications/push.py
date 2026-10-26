"""Adaptadores Web Push y Expo Push sin estado."""

from __future__ import annotations

import json
from dataclasses import dataclass

import httpx

from alchify.config import Config


@dataclass(frozen=True)
class PushResult:
    ok: bool
    error: str | None = None
    ticket: str | None = None
    invalid_destination: bool = False


def _payload(event, *, sound: bool) -> dict:
    data = event.snapshot
    if getattr(event, "pedido_id", None):
        labels = {"pendiente": "Pedido pendiente", "en_preparacion": "Pedido en preparación", "rechazado": "Pedido rechazado", "enviado": "Pedido enviado", "listo_para_recoger": "Pedido listo para recoger"}
        return {"title": labels[data["estado"]], "body": f"{data['referencia']} · {data['modalidad']} · {data['nombre']}",
                "sound": "default" if sound else None,
                "data": {"pedido_id": event.pedido_id, "notification_id": event.id, "event_type": event.event_type}}
    mesas = ", ".join(str(item["id"]) for item in data["mesas"]) if data.get("mesas") else ", ".join(str(value) for value in data.get("mesa_ids", [])) or "sin asignar"
    ubicacion = data.get("ubicacion") or data.get("ubicacion_id") or "sin zona"
    codigo = str(data.get("codigo_confirmacion") or "").strip()
    titles = {
        "alta": "Nueva reserva de Alchify",
        "modificacion": "Reserva modificada por Alchify",
        "cancelacion": "Reserva cancelada por Alchify",
        "solicitud": "Nueva solicitud por confirmar",
        "aceptacion": "Solicitud aceptada",
        "rechazo": "Solicitud rechazada",
    }
    body = (
        f"{data.get('nombre')} · {data.get('telefono')} · {data.get('fecha')} {data.get('hora')} · "
        f"{data.get('personas')} pax · zona {ubicacion} · mesas {mesas}"
    )
    if codigo:
        body += f" · código {codigo}"
    notes = str(data.get("observaciones") or "").strip()
    title = titles[event.event_type]
    if notes:
        title = f"⚠️ CON OBSERVACIONES · {title}"
        preview = notes if len(notes) <= 160 else notes[:159] + "…"
        body += f" · Observaciones: {preview}"
    return {
        "title": title,
        "body": body,
        "sound": "default" if sound else None,
        "data": {
            "reserva_id": event.reservation_id,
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
        return PushResult(False, f"web_push_{status or 'error'}", invalid_destination=status in {404, 410})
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
        error = ticket.get("details", {}).get("error") or ticket.get("message") or "expo_error"
        return PushResult(False, str(error), invalid_destination=error == "DeviceNotRegistered")
    except (httpx.HTTPError, ValueError):
        return PushResult(False, "expo_transport_error")


def send_push(subscription, event, *, sound: bool) -> PushResult:
    payload = _payload(event, sound=sound)
    return _send_web(subscription, payload) if subscription.platform == "web" else _send_expo(subscription, payload)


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
