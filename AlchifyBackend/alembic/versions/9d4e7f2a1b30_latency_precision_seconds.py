"""Store call latency with two decimal places in seconds.

Revision ID: 9d4e7f2a1b30
Revises: 8c2f6a1d4e30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9d4e7f2a1b30"
down_revision: Union[str, None] = "8c2f6a1d4e30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for column in (
        "latencia_saludo_inicial_s",
        "latencia_media_turno_s",
        "latencia_min_turno_s",
        "latencia_max_turno_s",
    ):
        op.alter_column(
            "llamadas",
            column,
            existing_type=sa.Float(),
            type_=sa.Numeric(10, 2),
            postgresql_using=f"ROUND({column}::numeric, 2)",
        )


def downgrade() -> None:
    for column in (
        "latencia_saludo_inicial_s",
        "latencia_media_turno_s",
        "latencia_min_turno_s",
        "latencia_max_turno_s",
    ):
        op.alter_column(
            "llamadas",
            column,
            existing_type=sa.Numeric(10, 2),
            type_=sa.Float(),
            postgresql_using=f"{column}::double precision",
        )
