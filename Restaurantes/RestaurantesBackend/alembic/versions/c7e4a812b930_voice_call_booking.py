"""Limit voice bookings to one per Twilio call."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "c7e4a812b930"
down_revision = "b9d2e3f4a5c6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "voice_call_bookings",
        sa.Column("restaurant_id", sa.String(64), sa.ForeignKey("restaurantes.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("call_sid", sa.String(34), primary_key=True),
        sa.Column("result", JSONB, nullable=True),
    )


def downgrade():
    op.drop_table("voice_call_bookings")
