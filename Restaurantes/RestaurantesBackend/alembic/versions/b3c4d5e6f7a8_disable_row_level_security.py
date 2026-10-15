"""Disable row-level security for the shared restaurant schema.

Revision ID: b3c4d5e6f7a8
Revises: a2b3c4d5e6f7
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b3c4d5e6f7a8"
down_revision: Union[str, None] = "a2b3c4d5e6f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TABLES = (
    "restaurantes",
    "ubicaciones",
    "mesas",
    "reservas",
    "reservas_mesas",
    "app_users",
    "refresh_sessions",
    "notification_events",
    "notification_reads",
    "push_settings",
    "push_subscriptions",
    "push_deliveries",
    "llamadas",
    "restaurant_schedule_periods",
    "restaurant_schedule_exceptions",
    "restaurant_resources",
)


def upgrade() -> None:
    """Keep tenant FKs and application filters, but remove PostgreSQL RLS."""
    for table in TABLES:
        op.execute(sa.text(f"DROP POLICY IF EXISTS tenant_isolation ON {table}"))
        op.execute(sa.text(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY"))
        op.execute(sa.text(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY"))


def downgrade() -> None:
    raise RuntimeError(
        "La reactivación de RLS requiere una migración explícita con políticas revisadas."
    )
