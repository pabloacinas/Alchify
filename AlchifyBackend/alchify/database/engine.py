import contextlib
import logging
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, Session
from alchify.config import Config
from alchify.database import tenant as _tenant_guards  # registra eventos ORM

logger = logging.getLogger(__name__)

# Configuración del Engine
if not Config.DATABASE_URL:
    # No inicializamos el engine si no hay URL (ej. pruebas que no lo necesiten o utilidades)
    engine = None
    SessionLocal = None
else:
    engine = create_engine(
        Config.DATABASE_URL,
        pool_size=Config.DB_POOL_SIZE,
        max_overflow=Config.DB_MAX_OVERFLOW,
        pool_timeout=Config.DB_POOL_TIMEOUT,
        pool_recycle=Config.DB_POOL_RECYCLE,
        pool_pre_ping=True,
        connect_args={"options": "-c timezone=UTC"},
    )
    SessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        bind=engine,
    )

    @event.listens_for(SessionLocal, "after_begin")
    def _set_restaurant_context(session, transaction, connection):
        """Fija el tenant para los defaults PostgreSQL de identificadores locales."""

        if connection.dialect.name == "postgresql":
            connection.execute(
                text("SELECT set_config('app.restaurant_id', :restaurant_id, true)"),
                {"restaurant_id": Config.RESTAURANT_ID},
            )


@contextlib.contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """
    Factoría de sesiones/transacciones con context manager.
    Garantiza el rollback en caso de error y cierra la sesión al finalizar.
    """
    if SessionLocal is None:
        raise RuntimeError("DATABASE_URL no está configurada.")

    session = SessionLocal()
    session.info["restaurant_id"] = Config.RESTAURANT_ID
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def dispose_engine():
    """
    Cierre ordenado del pool de conexiones.
    Debe llamarse al apagar la aplicación.
    """
    if engine:
        logger.info("Cerrando engine de base de datos...")
        engine.dispose()
