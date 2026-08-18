"""Add database-side defaults for reservation and table state.

Revision ID: 2c0c4e9f6d1a
Revises: bf9923567d6f
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "2c0c4e9f6d1a"
down_revision: Union[str, None] = "bf9923567d6f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "mesas",
        "activa",
        existing_type=sa.Boolean(),
        server_default=sa.text("true"),
        existing_nullable=False,
    )
    op.alter_column(
        "reservas",
        "estado",
        existing_type=sa.String(),
        server_default=sa.text("'confirmada'"),
        existing_nullable=False,
    )


def downgrade() -> None:
    op.alter_column(
        "reservas",
        "estado",
        existing_type=sa.String(),
        server_default=None,
        existing_nullable=False,
    )
    op.alter_column(
        "mesas",
        "activa",
        existing_type=sa.Boolean(),
        server_default=None,
        existing_nullable=False,
    )
