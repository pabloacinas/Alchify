"""Add an explicit optimistic revision to WhatsApp sessions.

Revision ID: 3e4f5a6b7c81
Revises: 2d3e4f5a6b70
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "3e4f5a6b7c81"
down_revision: Union[str, None] = "2d3e4f5a6b70"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "whatsapp_chat_sessions",
        sa.Column("turn_revision", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.create_check_constraint(
        "whatsapp_chat_turn_revision_check",
        "whatsapp_chat_sessions",
        "turn_revision >= 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "whatsapp_chat_turn_revision_check",
        "whatsapp_chat_sessions",
        type_="check",
    )
    op.drop_column("whatsapp_chat_sessions", "turn_revision")
