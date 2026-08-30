"""Registra en el historial los cambios de reserva hechos desde la aplicación.

Revision ID: d5e6f7a8b9c0
Revises: c4d5e6f7a8b9
"""

from typing import Sequence, Union

from alembic import op


revision: str = "d5e6f7a8b9c0"
down_revision: Union[str, None] = "c4d5e6f7a8b9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("notification_events_origin_check", "notification_events", type_="check")
    op.create_check_constraint(
        "notification_events_origin_check",
        "notification_events",
        "origin IN ('aplicacion', 'voz', 'asistente_textual', 'whatsapp')",
    )


def downgrade() -> None:
    op.execute("DELETE FROM notification_events WHERE origin = 'aplicacion'")
    op.drop_constraint("notification_events_origin_check", "notification_events", type_="check")
    op.create_check_constraint(
        "notification_events_origin_check",
        "notification_events",
        "origin IN ('voz', 'asistente_textual', 'whatsapp')",
    )
