"""Casos de uso del centro de notificaciones compartido por cuenta."""

from __future__ import annotations

import base64
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import and_, func, literal, or_, select
from sqlalchemy.dialects.postgresql import insert

from alchify.database.engine import get_db_session
from alchify.config import Config
from alchify.timezones import as_utc
from alchify.database.models import (
    MessageDelivery,
    NotificationEvent,
    NotificationRead,
    PushDelivery,
    PushSettings,
    PushSubscription,
)
from alchify.notifications.push import PushResult, check_expo_receipts, send_push
from alchify.reservations.domain import ReservationDomainError


logger = logging.getLogger(__name__)


class NotificationService:
    MAX_ATTEMPTS = 6

    @staticmethod
    def _cursor(event: NotificationEvent) -> str:
        raw = json.dumps({"created_at": event.created_at.isoformat(), "id": event.id}).encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    @staticmethod
    def _decode_cursor(raw: str | None) -> tuple[datetime, int] | None:
        if not raw:
            return None
        try:
            padded = raw + "=" * (-len(raw) % 4)
            value = json.loads(base64.urlsafe_b64decode(padded).decode())
            created_at = datetime.fromisoformat(value["created_at"])
            if created_at.tzinfo is None:
                raise ValueError
            return created_at, int(value["id"])
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
            raise ReservationDomainError("cursor_invalido", "El cursor no es válido.") from error

    @staticmethod
    def _public(event: NotificationEvent, read_at: datetime | None) -> dict[str, Any]:
        return {
            "id": event.id,
            "reserva_id": event.reservation_id,
            "pedido_id": event.pedido_id,
            "tipo_gestion": "pedido" if event.pedido_id else "reserva",
            "tipo": event.event_type,
            "origen": event.origin,
            "datos": event.snapshot,
            "creada_en": as_utc(event.created_at),
            "leida": read_at is not None,
            "leida_en": as_utc(read_at) if read_at is not None else None,
        }

    @staticmethod
    def _inbox_filter(tipo_gestion: str | None = None):
        # Agrupar antes de paginar: un cursor nunca debe rescatar eventos antiguos
        # de un pedido cuya actualización vigente está en una página anterior.
        ranked = select(
            NotificationEvent.id,
            func.row_number().over(
                partition_by=(NotificationEvent.restaurant_id, NotificationEvent.pedido_id),
                order_by=(NotificationEvent.created_at.desc(), NotificationEvent.id.desc()),
            ).label("position"),
        ).where(
            NotificationEvent.restaurant_id == Config.RESTAURANT_ID,
            NotificationEvent.pedido_id.is_not(None),
        ).subquery()
        latest_orders = NotificationEvent.id.in_(select(ranked.c.id).where(ranked.c.position == 1))
        if tipo_gestion == "pedido":
            return latest_orders
        if tipo_gestion == "reserva":
            return NotificationEvent.pedido_id.is_(None)
        return or_(NotificationEvent.pedido_id.is_(None), latest_orders)

    def list(self, user_id: int, *, limit: int, cursor: str | None,
             solo_accionables: bool = False, tipo_gestion: str | None = None) -> dict:
        decoded = self._decode_cursor(cursor)
        with get_db_session() as session:
            query = (
                select(NotificationEvent, NotificationRead.read_at)
                .outerjoin(
                    NotificationRead,
                    and_(
                        NotificationRead.event_id == NotificationEvent.id,
                        NotificationRead.restaurant_id == NotificationEvent.restaurant_id,
                        NotificationRead.user_id == user_id,
                    ),
                ).where(self._inbox_filter(tipo_gestion))
            )
            from alchify.database.models import Pedido, Reserva
            if solo_accionables:
                pedidos_ids = select(func.max(NotificationEvent.id)).join(Pedido, and_(
                    Pedido.id == NotificationEvent.pedido_id, Pedido.restaurant_id == NotificationEvent.restaurant_id,
                )).where(Pedido.estado.in_(("pendiente", "en_preparacion"))).group_by(Pedido.id)
                reservas_ids = select(func.max(NotificationEvent.id)).join(Reserva, and_(
                    Reserva.id == NotificationEvent.reservation_id, Reserva.restaurant_id == NotificationEvent.restaurant_id,
                )).where(Reserva.estado == "pendiente", Reserva.confirmacion_manual.is_(True)).group_by(Reserva.id)
                query = query.where(or_(NotificationEvent.id.in_(pedidos_ids), NotificationEvent.id.in_(reservas_ids)))
            if decoded:
                created_at, event_id = decoded
                query = query.where(
                    or_(
                        NotificationEvent.created_at < created_at,
                        and_(NotificationEvent.created_at == created_at, NotificationEvent.id < event_id),
                    )
                )
            rows = session.execute(
                query.order_by(NotificationEvent.created_at.desc(), NotificationEvent.id.desc()).limit(limit + 1)
            ).all()
            more = len(rows) > limit
            rows = rows[:limit]
            current = self._entidades_actuales(session, [event for event, _ in rows])
            return {
                "items": [dict(self._public(event, read_at), entidad_actual=current.get(event.id)) for event, read_at in rows],
                "next_cursor": self._cursor(rows[-1][0]) if more and rows else None,
            }

    @staticmethod
    def _entidades_actuales(session, events):
        from alchify.database.models import Pedido, Reserva
        from alchify.pedidos.service import acciones_pedido
        result = {}
        for model, column, kind in ((Pedido, NotificationEvent.pedido_id, "pedido"), (Reserva, NotificationEvent.reservation_id, "reserva")):
            ids = {getattr(event, "pedido_id" if kind == "pedido" else "reservation_id") for event in events} - {None}
            if not ids:
                continue
            entities = {row.id: row for row in session.scalars(select(model).where(model.restaurant_id == Config.RESTAURANT_ID, model.id.in_(ids)))}
            latest = dict(session.execute(select(column, func.max(NotificationEvent.id)).where(column.in_(ids)).group_by(column)).all())
            for event in events:
                entity_id = getattr(event, "pedido_id" if kind == "pedido" else "reservation_id")
                row = entities.get(entity_id)
                if row is None:
                    continue
                actions = acciones_pedido(row) if kind == "pedido" else (["aceptacion", "rechazo"] if row.confirmacion_manual and row.estado == "pendiente" else [])
                result[event.id] = {"tipo": kind, "id": row.id, "estado": row.estado,
                    "version": row.version if kind == "pedido" else as_utc(row.actualizado_en).isoformat(),
                    "modalidad": row.modalidad if kind == "pedido" else None,
                    "acciones": actions if latest.get(row.id) == event.id else []}
        return result

    def unread_count(self, user_id: int, *, tipo_gestion: str | None = None) -> int:
        with get_db_session() as session:
            return int(
                session.scalar(
                    select(func.count(NotificationEvent.id))
                    .outerjoin(
                        NotificationRead,
                        and_(
                            NotificationRead.event_id == NotificationEvent.id,
                            NotificationRead.restaurant_id == NotificationEvent.restaurant_id,
                            NotificationRead.user_id == user_id,
                        ),
                    )
                    .where(NotificationRead.event_id.is_(None), self._inbox_filter(tipo_gestion))
                )
                or 0
            )

    def mark_read(self, user_id: int, event_id: int) -> None:
        with get_db_session() as session:
            event = session.get(NotificationEvent, event_id)
            if event is None:
                raise ReservationDomainError("notificacion_no_encontrada", "La notificación no existe.")
            events = select(literal(Config.RESTAURANT_ID), NotificationEvent.id, literal(user_id)).where(
                NotificationEvent.restaurant_id == Config.RESTAURANT_ID,
            )
            if event.pedido_id is not None:
                # El límite es el aviso abierto, no el último existente al recibir
                # la petición: una actualización concurrente sigue sin leer.
                events = events.where(
                    NotificationEvent.pedido_id == event.pedido_id,
                    or_(NotificationEvent.created_at < event.created_at, and_(
                        NotificationEvent.created_at == event.created_at,
                        NotificationEvent.id <= event.id,
                    )),
                )
            else:
                events = events.where(NotificationEvent.id == event.id)
            session.execute(
                insert(NotificationRead)
                .from_select(["restaurant_id", "event_id", "user_id"], events)
                .on_conflict_do_nothing(index_elements=["restaurant_id", "event_id", "user_id"])
            )

    def mark_all_read(self, user_id: int) -> int:
        with get_db_session() as session:
            event_ids = session.execute(
                select(NotificationEvent.id)
                .outerjoin(
                    NotificationRead,
                    and_(NotificationRead.event_id == NotificationEvent.id, NotificationRead.user_id == user_id),
                )
                .where(NotificationRead.event_id.is_(None))
            ).scalars().all()
            if event_ids:
                session.execute(
                    insert(NotificationRead)
                    .values([{"restaurant_id": Config.RESTAURANT_ID, "event_id": event_id, "user_id": user_id} for event_id in event_ids])
                    .on_conflict_do_nothing(index_elements=["restaurant_id", "event_id", "user_id"])
                )
            return len(event_ids)

    def get_settings(self, user_id: int) -> dict:
        with get_db_session() as session:
            settings = session.get(PushSettings, user_id)
            return {
                "enabled": bool(settings.enabled) if settings else False,
                "sound": bool(settings.sound) if settings else True,
            }

    def update_settings(self, user_id: int, *, enabled: bool, sound: bool) -> dict:
        with get_db_session() as session:
            settings = session.get(PushSettings, user_id)
            if settings is None:
                settings = PushSettings(restaurant_id=Config.RESTAURANT_ID, user_id=user_id)
                session.add(settings)
            settings.enabled = enabled
            settings.sound = sound
        return {"enabled": enabled, "sound": sound}

    def subscribe(
        self,
        user_id: int,
        *,
        platform: str,
        endpoint: str,
        p256dh: str | None,
        auth: str | None,
    ) -> dict:
        if platform == "web" and (not p256dh or not auth):
            raise ReservationDomainError("suscripcion_invalida", "La suscripción web no contiene sus claves.")
        if platform == "expo" and not endpoint.startswith(("ExponentPushToken[", "ExpoPushToken[")):
            raise ReservationDomainError("suscripcion_invalida", "El token de Expo no es válido.")
        with get_db_session() as session:
            subscription = session.execute(
                select(PushSubscription).where(
                    PushSubscription.user_id == user_id,
                    PushSubscription.endpoint == endpoint,
                )
            ).scalar_one_or_none()
            if subscription is None:
                subscription = PushSubscription(restaurant_id=Config.RESTAURANT_ID, user_id=user_id, platform=platform, endpoint=endpoint)
                session.add(subscription)
            subscription.platform = platform
            subscription.p256dh = p256dh
            subscription.auth = auth
            subscription.active = True
            subscription.failure_count = 0
            settings = session.get(PushSettings, user_id)
            if settings is None:
                session.add(PushSettings(restaurant_id=Config.RESTAURANT_ID, user_id=user_id, enabled=True, sound=True))
            else:
                settings.enabled = True
            session.flush()
            return {"id": subscription.id, "platform": subscription.platform, "active": True}

    def subscription_status(self, user_id: int, *, platform: str, endpoint: str) -> dict:
        with get_db_session() as session:
            subscription = session.execute(
                select(PushSubscription).where(
                    PushSubscription.user_id == user_id,
                    PushSubscription.platform == platform,
                    PushSubscription.endpoint == endpoint,
                )
            ).scalar_one_or_none()
            settings = session.get(PushSettings, user_id)
            registered = bool(subscription and subscription.active)
            globally_enabled = bool(settings.enabled) if settings else False
            return {
                "id": subscription.id if subscription else None,
                "platform": platform,
                "registered": registered,
                "enabled": registered and globally_enabled,
            }

    def unsubscribe(self, user_id: int, subscription_id: int) -> None:
        with get_db_session() as session:
            subscription = session.get(PushSubscription, subscription_id)
            if subscription is None or subscription.user_id != user_id:
                raise ReservationDomainError("suscripcion_no_encontrada", "La suscripción no existe.")
            subscription.active = False

    def dispatch_pending(self, *, limit: int = 50) -> dict:
        self._check_expo_receipts(limit=100)
        # Las dos colas son independientes. Compartir un único cupo hacía que
        # un backlog de SMS/WhatsApp pudiera dejar los push sin procesar.
        messages = self._dispatch_message_pending(limit=limit)
        push = self._dispatch_push_pending(limit=limit)
        return {key: push[key] + messages[key] for key in ("claimed", "sent", "retried", "dead")}

    def _dispatch_push_pending(self, *, limit: int) -> dict:
        now = datetime.now(timezone.utc)
        stale = now - timedelta(minutes=5)
        with get_db_session() as session:
            due = session.execute(
                select(PushDelivery.id)
                .where(
                    PushDelivery.status.in_(("pending", "retry")),
                    PushDelivery.next_attempt_at <= now,
                    or_(PushDelivery.locked_at.is_(None), PushDelivery.locked_at < stale),
                )
                .order_by(PushDelivery.next_attempt_at.asc(), PushDelivery.id.asc())
                .with_for_update(skip_locked=True)
                .limit(limit)
            ).scalars().all()
            if due:
                deliveries = session.execute(
                    select(PushDelivery).where(PushDelivery.id.in_(due))
                ).scalars().all()
                for delivery in deliveries:
                    delivery.locked_at = now
                    delivery.attempts += 1

        sent = retried = dead = 0
        for delivery_id in due:
            result = self._deliver(delivery_id)
            sent += result == "sent"
            retried += result == "retry"
            dead += result == "dead"
        return {"claimed": len(due), "sent": sent, "retried": retried, "dead": dead}

    def _dispatch_message_pending(self, *, limit: int) -> dict:
        now = datetime.now(timezone.utc)
        stale = now - timedelta(minutes=5)
        with get_db_session() as session:
            # Un proceso caído después de reclamar un envío deja un resultado incierto.
            # No se reintenta a ciegas un POST que Twilio pudo haber aceptado.
            stale_rows = session.scalars(select(MessageDelivery).where(
                MessageDelivery.status == "sending", MessageDelivery.locked_at < stale,
            ).with_for_update(skip_locked=True)).all()
            for row in stale_rows:
                row.status, row.locked_at, row.last_error = "uncertain", None, "worker_interrumpido"
            due = session.execute(
                select(MessageDelivery.id)
                .where(
                    MessageDelivery.status.in_(("pending", "retry")),
                    MessageDelivery.next_attempt_at <= now,
                    or_(MessageDelivery.locked_at.is_(None), MessageDelivery.locked_at < stale),
                )
                .order_by(MessageDelivery.next_attempt_at.asc(), MessageDelivery.id.asc())
                .with_for_update(skip_locked=True)
                .limit(limit)
            ).scalars().all()
            if due:
                rows = session.execute(
                    select(MessageDelivery).where(MessageDelivery.id.in_(due))
                ).scalars().all()
                for delivery in rows:
                    delivery.locked_at = now
                    delivery.attempts += 1


        sent = retried = dead = 0
        for delivery_id in due:
            result = self._deliver_message(delivery_id)
            logger.info(
                "message_delivery_state delivery_id=%s status=%s",
                delivery_id,
                result,
            )
            sent += result == "sent"
            retried += result == "retry"
            dead += result == "dead"
        return {"claimed": len(due), "sent": sent, "retried": retried, "dead": dead}

    def _deliver_message(self, delivery_id: int) -> str:
        with get_db_session() as session:
            delivery = session.get(MessageDelivery, delivery_id)
            if delivery is None:
                return "dead"
            payload = dict(delivery.payload or {})
            if payload.get("kind", "").startswith("pedido_"):
                from alchify.pedidos.messaging import entregar
                # Persistir el intento justo antes de ejecutarlo, no al reclamar
                # todo un lote: el resto puede recuperarse si este worker cae.
                delivery.status = "sending"
                session.commit()
                return entregar(session, delivery)
            try:
                from alchify.messaging import service as messaging

                if payload.get("event_type") in {"cancelacion", "rechazo"}:
                    result = messaging.enviar_cancelacion_async(
                        payload.get("telefono"), payload.get("nombre"),
                        preferred_channel=delivery.channel,
                    )
                else:
                    fecha = str(payload.get("fecha") or "")
                    try:
                        fecha = datetime.strptime(fecha, "%Y-%m-%d").strftime("%d/%m/%Y")
                    except ValueError:
                        pass
                    observaciones = payload.get("observaciones")
                    if "observaciones" not in payload and delivery.event_id:
                        # Compatibilidad con mensajes encolados antes de incluir
                        # observaciones en el payload. Usar el evento original.
                        event = session.get(NotificationEvent, delivery.event_id)
                        if event is not None:
                            observaciones = (event.snapshot or {}).get("observaciones")
                    result = messaging.enviar_comprobante_reserva_async(
                        payload.get("nombre"), fecha, payload.get("hora"), payload.get("personas"),
                        payload.get("telefono"), payload.get("codigo_confirmacion"), payload.get("ubicacion", ""),
                        preferred_channel=delivery.channel,
                        observaciones=observaciones,
                    )
            except Exception as error:
                result = {"ok": False, "error": type(error).__name__, "permanent": False}

            result = result if isinstance(result, dict) else {
                "ok": False, "error": "resultado_proveedor_invalido", "permanent": False,
            }
            delivery.locked_at = None
            delivery.last_error = result.get("error")
            if result.get("ok"):
                delivery.status = "sent"
                delivery.channel = result.get("channel") or delivery.channel
                delivery.provider_sid = result.get("provider_sid")
                delivery.sent_at = datetime.now(timezone.utc)
                return "sent"
            if result.get("permanent") or delivery.attempts >= self.MAX_ATTEMPTS:
                delivery.status = "dead"
                return "dead"
            delivery.status = "retry"
            delay = min(3600, 30 * (2 ** max(0, delivery.attempts - 1)))
            delivery.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
            return "retry"

    def _check_expo_receipts(self, *, limit: int) -> None:
        with get_db_session() as session:
            rows = session.execute(
                select(PushDelivery, PushSubscription)
                .join(PushSubscription, PushSubscription.id == PushDelivery.subscription_id)
                .where(
                    PushDelivery.status == "sent",
                    PushDelivery.provider_ticket.is_not(None),
                    PushDelivery.last_error.is_(None),
                    PushSubscription.platform == "expo",
                )
                .limit(limit)
            ).all()
            ticket_ids = [delivery.provider_ticket for delivery, _subscription in rows]
        receipts = check_expo_receipts(ticket_ids)
        if not receipts:
            return
        with get_db_session() as session:
            for delivery, subscription in rows:
                receipt = receipts.get(delivery.provider_ticket)
                if not receipt:
                    continue
                stored_delivery = session.get(PushDelivery, delivery.id)
                stored_subscription = session.get(PushSubscription, subscription.id)
                error = receipt.get("details", {}).get("error")
                stored_delivery.last_error = error or "receipt_ok"
                if error == "DeviceNotRegistered":
                    stored_subscription.active = False

    def _deliver(self, delivery_id: int) -> str:
        with get_db_session() as session:
            row = session.execute(
                select(PushDelivery, NotificationEvent, PushSubscription, PushSettings)
                .join(NotificationEvent, NotificationEvent.id == PushDelivery.event_id)
                .join(PushSubscription, PushSubscription.id == PushDelivery.subscription_id)
                .join(PushSettings, PushSettings.user_id == PushSubscription.user_id)
                .where(PushDelivery.id == delivery_id)
            ).one_or_none()
            if row is None:
                return "dead"
            delivery, event, subscription, settings = row
            if not subscription.active or not settings.enabled:
                delivery.status = "dead"
                delivery.locked_at = None
                delivery.last_error = "destino_desactivado"
                return "dead"
            result: PushResult = send_push(subscription, event, sound=settings.sound)
            delivery.locked_at = None
            delivery.last_error = result.error
            delivery.provider_ticket = result.ticket
            if result.ok:
                delivery.status = "sent"
                delivery.sent_at = datetime.now(timezone.utc)
                subscription.failure_count = 0
                return "sent"
            subscription.failure_count += 1
            if result.invalid_destination or delivery.attempts >= self.MAX_ATTEMPTS:
                delivery.status = "dead"
                subscription.active = False if result.invalid_destination else subscription.active
                return "dead"
            delivery.status = "retry"
            delay = min(3600, 30 * (2 ** max(0, delivery.attempts - 1)))
            delivery.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
            return "retry"
