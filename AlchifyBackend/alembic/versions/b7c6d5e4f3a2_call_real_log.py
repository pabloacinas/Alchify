"""Add the complete terminal log to calls.

Revision ID: b7c6d5e4f3a2
Revises: a6b5c4d3e2f1
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b7c6d5e4f3a2"
down_revision: Union[str, None] = "a6b5c4d3e2f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("llamadas", sa.Column("log_real", sa.Text(), nullable=True))
    # Los registros ya almacenados eran el log de terminal completo.
    op.execute("UPDATE llamadas SET log_real = log_crudo WHERE log_crudo IS NOT NULL")


def downgrade() -> None:
    op.drop_column("llamadas", "log_real")
