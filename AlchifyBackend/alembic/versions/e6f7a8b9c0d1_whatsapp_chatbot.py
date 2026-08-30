"""Add persistent WhatsApp chatbot sessions.

Revision ID: e6f7a8b9c0d1
Revises: d5e6f7a8b9c0
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "e6f7a8b9c0d1"
down_revision: Union[str, None] = "d5e6f7a8b9c0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "whatsapp_chat_sessions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("phone_normalized", sa.String(length=32), nullable=False),
        sa.Column("state", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("history", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("processed_message_sids", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("last_response", sa.Text(), nullable=True),
        sa.Column("rate_window_started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("rate_message_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("rate_message_count >= 0", name="whatsapp_chat_rate_count_check"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurantes.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("restaurant_id", "phone_normalized", name="uq_whatsapp_chat_session_phone"),
    )
    op.create_index(
        "ix_whatsapp_chat_sessions_expiry",
        "whatsapp_chat_sessions",
        ["restaurant_id", "expires_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_whatsapp_chat_sessions_expiry", table_name="whatsapp_chat_sessions")
    op.drop_table("whatsapp_chat_sessions")
