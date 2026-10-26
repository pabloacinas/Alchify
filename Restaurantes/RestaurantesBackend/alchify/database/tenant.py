"""Guardas ORM de aislamiento por restaurante.

Estas reglas aplican el ámbito del servicio también en SQLite/tests y evitan
depender de que cada consumidor recuerde el filtro explícito.
"""

from __future__ import annotations

from sqlalchemy import event
from sqlalchemy.orm import Session, with_loader_criteria

from alchify.config import Config
from alchify.database.models import (
    Pedido, PedidoLinea, ProductoPedido, AppUser, Llamada, Mesa, MessageDelivery, NotificationEvent,
    NotificationRead, PushDelivery, PushSettings, PushSubscription,
    RefreshSession, Reserva, ReservaMesa, Restaurant,
    RestaurantResource, RestaurantScheduleException,
    RestaurantSchedulePeriod, Ubicacion,
)


TENANT_MODELS = (
    Pedido, PedidoLinea, ProductoPedido, Ubicacion, Mesa, Reserva, ReservaMesa, AppUser, RefreshSession,
    NotificationEvent, NotificationRead, MessageDelivery, PushSettings, PushSubscription,
    PushDelivery, Llamada, RestaurantResource,
    RestaurantSchedulePeriod, RestaurantScheduleException,
)


def restaurant_id_for(session: Session) -> str:
    return str(session.info.get("restaurant_id") or Config.RESTAURANT_ID)


@event.listens_for(Session, "do_orm_execute")
def _scope_orm_statement(execute_state):
    if execute_state.execution_options.get("skip_tenant_scope"):
        return
    restaurant_id = restaurant_id_for(execute_state.session)
    statement = execute_state.statement
    if execute_state.is_select:
        statement = statement.options(
            with_loader_criteria(
                Restaurant,
                lambda model: model.id == restaurant_id,
                include_aliases=True,
            )
        )
        for model in TENANT_MODELS:
            statement = statement.options(
                with_loader_criteria(
                    model,
                    lambda tenant_model: tenant_model.restaurant_id == restaurant_id,
                    include_aliases=True,
                )
            )
        execute_state.statement = statement
    elif execute_state.is_update or execute_state.is_delete:
        table = getattr(statement, "table", None)
        if table is not None and "restaurant_id" in table.c:
            execute_state.statement = statement.where(table.c.restaurant_id == restaurant_id)


@event.listens_for(Session, "before_flush")
def _populate_restaurant_id(session, flush_context, instances):
    restaurant_id = restaurant_id_for(session)
    for instance in session.new:
        if isinstance(instance, TENANT_MODELS) and not instance.restaurant_id:
            instance.restaurant_id = restaurant_id
