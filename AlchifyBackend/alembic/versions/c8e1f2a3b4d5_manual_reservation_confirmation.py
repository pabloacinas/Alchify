"""Separate manual reservation approval from the retired basic mode.

Revision ID: c8e1f2a3b4d5
Revises: a6c9d0e1f2a3
"""

from alembic import op
import sqlalchemy as sa

revision = "c8e1f2a3b4d5"
down_revision = "a6c9d0e1f2a3"
branch_labels = depends_on = None


def upgrade():
    op.add_column("reservas", sa.Column("confirmacion_manual", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.execute("UPDATE reservas SET confirmacion_manual = true WHERE modo_servicio = 'basic'")


def downgrade():
    # Dropping this marker would hide new requests from the former basic inbox.
    count = op.get_bind().execute(sa.text(
        "SELECT COUNT(*) FROM reservas WHERE confirmacion_manual AND modo_servicio <> 'basic'"
    )).scalar_one()
    if count:
        raise RuntimeError("No se puede revertir: existen solicitudes de confirmación manual creadas en complete.")
    op.drop_column("reservas", "confirmacion_manual")
