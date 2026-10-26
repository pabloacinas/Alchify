"""Publicación push compartida dentro de la transacción de la entidad."""
from sqlalchemy import and_, select
from alchify.config import Config
from alchify.database.models import PushSettings, PushSubscription, PushDelivery


def encolar_push(session, event):
    subscriptions = session.scalars(select(PushSubscription).join(PushSettings, and_(
        PushSettings.restaurant_id == PushSubscription.restaurant_id,
        PushSettings.user_id == PushSubscription.user_id,
    )).where(PushSubscription.restaurant_id == Config.RESTAURANT_ID,
        PushSubscription.active.is_(True), PushSettings.enabled.is_(True))).all()
    session.add_all([PushDelivery(restaurant_id=Config.RESTAURANT_ID, event_id=event.id, subscription_id=x.id) for x in subscriptions])
