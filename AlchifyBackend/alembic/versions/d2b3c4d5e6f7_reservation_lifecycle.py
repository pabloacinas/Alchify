"""Extend reservation lifecycle and table assignment.

Revision ID: d2b3c4d5e6f7
Revises: c1a2b3d4e5f6
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d2b3c4d5e6f7"
down_revision: Union[str, None] = "c1a2b3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "reservas",
        sa.Column("modo_asignacion", sa.String(), server_default="automatica", nullable=False),
    )
    op.add_column(
        "reservas",
        sa.Column("origen", sa.String(), server_default="aplicacion", nullable=False),
    )
    op.add_column("reservas", sa.Column("finalizada_en", sa.DateTime(timezone=True), nullable=True))
    op.drop_constraint("reservas_estado_check", "reservas", type_="check")
    op.create_check_constraint(
        "reservas_estado_check",
        "reservas",
        "estado IN ('confirmada', 'cancelada', 'finalizada')",
    )
    op.create_check_constraint(
        "reservas_modo_asignacion_check",
        "reservas",
        "modo_asignacion IN ('automatica', 'manual')",
    )
    op.create_check_constraint(
        "reservas_origen_check",
        "reservas",
        "origen IN ('aplicacion', 'voz', 'asistente_textual', 'whatsapp')",
    )


def downgrade() -> None:
    op.execute("UPDATE reservas SET estado = 'cancelada' WHERE estado = 'finalizada'")
    op.drop_constraint("reservas_origen_check", "reservas", type_="check")
    op.drop_constraint("reservas_modo_asignacion_check", "reservas", type_="check")
    op.drop_constraint("reservas_estado_check", "reservas", type_="check")
    op.create_check_constraint(
        "reservas_estado_check",
        "reservas",
        "estado IN ('confirmada', 'cancelada')",
    )
    op.drop_column("reservas", "finalizada_en")
    op.drop_column("reservas", "origen")
    op.drop_column("reservas", "modo_asignacion")
