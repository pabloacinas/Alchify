"""Editable assistant booking limits."""
from alembic import op
import sqlalchemy as sa
revision = "a2c5d6e7f8b9"
down_revision = "f1b4c5d6e7a8"
branch_labels = depends_on = None

def upgrade():
    op.add_column("restaurantes", sa.Column("assistant_max_people", sa.Integer(), nullable=True))
    op.add_column("restaurantes", sa.Column("booking_notice_enabled", sa.Boolean(), nullable=True))
    op.add_column("restaurantes", sa.Column("booking_notice_minutes", sa.Integer(), nullable=True))
    op.create_check_constraint("restaurants_assistant_people_check", "restaurantes", "assistant_max_people >= 0")
    op.create_check_constraint("restaurants_booking_notice_check", "restaurantes", "booking_notice_minutes >= 0")
    op.create_check_constraint("restaurants_booking_notice_enabled_check", "restaurantes", "booking_notice_enabled IS NOT TRUE OR booking_notice_minutes IS NOT NULL AND booking_notice_minutes > 0")

def downgrade():
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM restaurantes WHERE assistant_max_people IS NOT NULL OR booking_notice_enabled IS NOT NULL OR booking_notice_minutes IS NOT NULL")).scalar_one():
        raise RuntimeError("No se puede revertir: hay límites guardados por restaurantes.")
    for name in ("restaurants_booking_notice_enabled_check", "restaurants_booking_notice_check", "restaurants_assistant_people_check"):
        op.drop_constraint(name, "restaurantes")
    for name in ("booking_notice_minutes", "booking_notice_enabled", "assistant_max_people"):
        op.drop_column("restaurantes", name)
