"""Add call transfer support to calls.

Revision ID: f1a2b3c4d5e6
Revises: 90ef90e754b8
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, None] = "90ef90e754b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("llamadas", sa.Column("call_sid", sa.String(), nullable=True))
    op.add_column("llamadas", sa.Column("transferida_a", sa.String(), nullable=True))
    op.drop_constraint("llamadas_estado_check", "llamadas", type_="check")
    op.create_check_constraint(
        "llamadas_estado_check",
        "llamadas",
        "estado IN ('en_curso', 'completada', 'error', 'abandonada', 'transferida')",
    )


def downgrade() -> None:
    op.execute("UPDATE llamadas SET estado = 'completada' WHERE estado = 'transferida'")
    op.drop_constraint("llamadas_estado_check", "llamadas", type_="check")
    op.create_check_constraint(
        "llamadas_estado_check",
        "llamadas",
        "estado IN ('en_curso', 'completada', 'error', 'abandonada')",
    )
    op.drop_column("llamadas", "transferida_a")
    op.drop_column("llamadas", "call_sid")
