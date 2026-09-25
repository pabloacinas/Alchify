"""Editable assistant voice, greeting and transfer settings.

Revision ID: e4a7b8c9d0e1
Revises: d9e0f1a2b3c4
"""

from alembic import op
import sqlalchemy as sa


revision = "e4a7b8c9d0e1"
down_revision = "d9e0f1a2b3c4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("restaurantes", sa.Column("assistant_voice", sa.String(32), nullable=True))
    op.add_column("restaurantes", sa.Column("assistant_dynamic_greeting", sa.Boolean(), nullable=True))
    op.add_column("restaurantes", sa.Column("assistant_transfer_phone", sa.String(16), nullable=True))
    op.add_column("restaurantes", sa.Column("assistant_transfer_enabled", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("restaurantes", "assistant_transfer_enabled")
    op.drop_column("restaurantes", "assistant_transfer_phone")
    op.drop_column("restaurantes", "assistant_dynamic_greeting")
    op.drop_column("restaurantes", "assistant_voice")
