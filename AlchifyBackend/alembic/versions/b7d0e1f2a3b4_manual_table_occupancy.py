"""Distinguish walk-in table occupancy from customer reservations."""
from alembic import op
import sqlalchemy as sa

revision = "b7d0e1f2a3b4"
down_revision = "ab13c4d5e6f7"
branch_labels = depends_on = None


def upgrade():
    op.add_column("reservas", sa.Column("tipo", sa.String(24), nullable=False, server_default="reserva"))
    op.create_check_constraint("reservas_tipo_check", "reservas", "tipo IN ('reserva', 'ocupacion_manual')")


def downgrade():
    # Do not erase walk-in history or silently turn it into customer bookings.
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM reservas WHERE tipo = 'ocupacion_manual') THEN
                RAISE EXCEPTION 'Cannot downgrade while manual occupancy records exist; archive them explicitly first';
            END IF;
        END $$;
    """)
    op.drop_constraint("reservas_tipo_check", "reservas", type_="check")
    op.drop_column("reservas", "tipo")
