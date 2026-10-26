from alembic import context
from sqlalchemy import create_engine, pool
from alchify_clinics.config import Config
from alchify_clinics.database.models import Base

if not Config.DATABASE_URL:
    raise RuntimeError("DATABASE_URL or Cloud SQL DB_* required")
if context.is_offline_mode():
    context.configure(
        url=Config.DATABASE_URL, target_metadata=Base.metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(Config.DATABASE_URL, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
