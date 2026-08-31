"""Compatibilidad para crear el primer usuario de un restaurante ya dado de alta.

El esquema y el inventario no se siembran desde la imagen. En producción se
gestionan mediante la transacción SQL documentada de onboarding.
"""

import logging
import os
from contextlib import nullcontext

from sqlalchemy import select

from alchify.auth.security import hash_password
from alchify.billing.sample_data import ensure_example_billing
from alchify.config import Config
from alchify.database.engine import get_db_session
from alchify.database.models import AppUser, Restaurant
from sqlalchemy.orm import Session


logger = logging.getLogger(__name__)


def seed_database(session_context=None):
    username = os.getenv("INITIAL_APP_USERNAME", "").strip().lower()
    password = os.getenv("INITIAL_APP_PASSWORD", "")
    if not username or not password:
        raise RuntimeError("INITIAL_APP_USERNAME e INITIAL_APP_PASSWORD son obligatorios")
    context = nullcontext(session_context) if isinstance(session_context, Session) else (session_context or get_db_session())
    with context as session:
        restaurant = session.execute(
            select(Restaurant).where(Restaurant.id == Config.RESTAURANT_ID)
        ).scalar_one_or_none()
        if restaurant is None:
            raise RuntimeError("El restaurante debe darse de alta antes de crear usuarios")
        user = session.execute(
            select(AppUser).where(
                AppUser.restaurant_id == Config.RESTAURANT_ID,
                AppUser.username == username,
            )
        ).scalar_one_or_none()
        if user is None:
            session.add(AppUser(
                restaurant_id=Config.RESTAURANT_ID,
                username=username,
                password_hash=hash_password(password),
                active=True,
            ))
        ensure_example_billing(session)
    logger.info("Usuario inicial creado o ya existente para restaurant_id=%s", Config.RESTAURANT_ID)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    seed_database()
