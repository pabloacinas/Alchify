"""Normalize historical requests and restrict reservation service modes.

Revision ID: e0a3b4c5d6f7
Revises: d9f2a3b4c5e6
"""

from alembic import op


revision = "e0a3b4c5d6f7"
down_revision = "d9f2a3b4c5e6"
branch_labels = depends_on = None


def upgrade():
    # Prevent writes between normalization and installation of the new constraint.
    op.execute("LOCK TABLE reservas IN ACCESS EXCLUSIVE MODE")
    op.execute(
        "UPDATE reservas SET modo_servicio = 'complete', confirmacion_manual = true "
        "WHERE modo_servicio = 'basic'"
    )
    op.drop_constraint("reservas_modo_servicio_check", "reservas", type_="check")
    op.create_check_constraint(
        "reservas_modo_servicio_check", "reservas",
        "modo_servicio IN ('complete', 'integrated')",
    )


def downgrade():
    # Restore the previous schema without guessing the origin of normalized rows.
    # Their manual-confirmation marker and state remain intact.
    op.drop_constraint("reservas_modo_servicio_check", "reservas", type_="check")
    op.create_check_constraint(
        "reservas_modo_servicio_check", "reservas",
        "modo_servicio IN ('basic', 'complete', 'integrated')",
    )
