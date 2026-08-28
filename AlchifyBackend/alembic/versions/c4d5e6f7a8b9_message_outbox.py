"""Add transactional SMS/WhatsApp outbox for voice reservations.

Revision ID: c4d5e6f7a8b9
Revises: b3c4d5e6f7a8
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "c4d5e6f7a8b9"
down_revision: Union[str, None] = "b3c4d5e6f7a8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "message_deliveries",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("event_id", sa.BigInteger(), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=16), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("provider_sid", sa.String(length=255), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("channel IN ('sms', 'whatsapp')", name="message_deliveries_channel_check"),
        sa.CheckConstraint("status IN ('pending', 'retry', 'sent', 'dead')", name="message_deliveries_status_check"),
        sa.CheckConstraint("attempts >= 0", name="message_deliveries_attempts_check"),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurantes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["restaurant_id", "event_id"],
            ["notification_events.restaurant_id", "notification_events.id"],
            name="fk_message_deliveries_restaurant_event",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("restaurant_id", "id", name="uq_message_deliveries_restaurant_id"),
        sa.UniqueConstraint("restaurant_id", "event_id", "channel", name="uq_message_deliveries_event_channel"),
    )
    op.create_index(
        "ix_message_deliveries_due", "message_deliveries",
        ["restaurant_id", "status", "next_attempt_at"], unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_message_deliveries_due", table_name="message_deliveries")
    op.drop_table("message_deliveries")
