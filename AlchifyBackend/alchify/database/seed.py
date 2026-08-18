import logging
import os
from contextlib import nullcontext

from sqlalchemy import select, text
from sqlalchemy.orm import Session
from alchify.database.engine import get_db_session
from alchify.database.models import AppUser, Ubicacion, Mesa
from alchify.auth.security import hash_password
from restaurant.config import LOCATIONS, TABLES

logger = logging.getLogger(__name__)

def seed_database(session_context=None):
    """
    Carga idempotente de ubicaciones y mesas desde la configuración estática.
    Las mesas y ubicaciones existentes no se tocan. Las nuevas se insertan.
    Las eliminadas de la config se ignoran (para mantener historial de reservas).
    """
    logger.info("Sincronizando ubicaciones y mesas con la base de datos...")
    try:
        if isinstance(session_context, Session):
            context = nullcontext(session_context)
        else:
            context = session_context or get_db_session()
        with context as session:
            # 1. Sincronizar ubicaciones
            for loc in LOCATIONS:
                ubicacion = session.execute(
                    select(Ubicacion).where(Ubicacion.id == loc["id"])
                ).scalar_one_or_none()

                if ubicacion:
                    ubicacion.nombre = loc["nombre"]
                else:
                    session.add(Ubicacion(id=loc["id"], nombre=loc["nombre"]))

            session.flush()

            # 2. Sincronizar mesas
            for t in TABLES:
                mesa = session.execute(
                    select(Mesa).where(Mesa.id == t["id"])
                ).scalar_one_or_none()

                if mesa:
                    mesa.ubicacion_id = t["ubicacion_id"]
                    mesa.capacidad = t["capacidad"]
                else:
                    session.add(Mesa(
                        id=t["id"],
                        ubicacion_id=t["ubicacion_id"],
                        capacidad=t["capacidad"],
                        activa=True
                    ))

            session.flush()
            # Las mesas tienen IDs estables en la configuración, pero la columna
            # sigue siendo Identity para futuras altas. Sincronizar la secuencia
            # evita que el siguiente INSERT automático colisione con un ID seed.
            session.execute(
                text(
                    """
                    SELECT setval(
                        pg_get_serial_sequence('mesas', 'id'),
                        COALESCE(MAX(id), 1),
                        MAX(id) IS NOT NULL
                    )
                    FROM mesas
                    """
                )
            )

            username = os.getenv("INITIAL_APP_USERNAME", "alchiburger").strip().lower()
            password = os.getenv("INITIAL_APP_PASSWORD", "alchiburger")
            user = session.execute(
                select(AppUser).where(AppUser.username == username)
            ).scalar_one_or_none()
            if user is None:
                session.add(
                    AppUser(
                        username=username,
                        password_hash=hash_password(password),
                        active=True,
                    )
                )

        logger.info("Sincronización de base de datos completada con éxito.")
    except Exception as e:
        logger.error(f"Error al sincronizar base de datos: {e}")
        raise


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    seed_database()
