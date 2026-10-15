"""Use integer call ids and link calls to reservations.

Revision ID: 7b8d1e4c9a20
Revises: 5f4e2c9a7b11
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7b8d1e4c9a20"
down_revision: Union[str, None] = "5f4e2c9a7b11"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create a new identity key first so existing calls/messages can be
    # migrated without losing their conversation history.
    op.add_column(
        "llamadas",
        sa.Column("id_nuevo", sa.BigInteger(), sa.Identity(always=False), nullable=False),
    )
    op.add_column("llamadas_mensajes", sa.Column("llamada_id_nuevo", sa.BigInteger(), nullable=True))
    op.execute(
        sa.text(
            """
            UPDATE llamadas_mensajes AS m
            SET llamada_id_nuevo = l.id_nuevo
            FROM llamadas AS l
            WHERE m.llamada_id = l.id
            """
        )
    )

    op.drop_index("ix_llamadas_mensajes_llamada_orden", table_name="llamadas_mensajes")
    op.drop_constraint("llamadas_mensajes_llamada_id_fkey", "llamadas_mensajes", type_="foreignkey")
    op.drop_constraint("llamadas_pkey", "llamadas", type_="primary")

    op.drop_index("ix_llamadas_restaurante_telefono_inicio", table_name="llamadas")
    op.drop_index("ix_llamadas_restaurante_inicio", table_name="llamadas")
    op.drop_constraint("uq_llamadas_twilio_call_sid", "llamadas", type_="unique")
    op.drop_constraint("uq_llamadas_stream_sid", "llamadas", type_="unique")

    op.drop_column("llamadas_mensajes", "llamada_id")
    op.alter_column("llamadas_mensajes", "llamada_id_nuevo", new_column_name="llamada_id", nullable=False)

    op.drop_column("llamadas", "id")
    op.alter_column("llamadas", "id_nuevo", new_column_name="id", nullable=False)
    op.create_primary_key("llamadas_pkey", "llamadas", ["id"])

    op.create_foreign_key(
        "fk_llamadas_mensajes_llamada_id",
        "llamadas_mensajes",
        "llamadas",
        ["llamada_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_llamadas_mensajes_llamada_orden",
        "llamadas_mensajes",
        ["llamada_id", "orden"],
    )

    op.drop_column("llamadas", "restaurante_id")
    op.drop_column("llamadas", "twilio_call_sid")
    op.drop_column("llamadas", "stream_sid")
    op.drop_column("llamadas", "telefono_normalizado")

    op.add_column("llamadas", sa.Column("reserva_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        "fk_llamadas_reserva_id",
        "llamadas",
        "reservas",
        ["reserva_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_llamadas_telefono_inicio", "llamadas", ["telefono", "iniciada_en"])
    op.create_index("ix_llamadas_reserva_id", "llamadas", ["reserva_id"])


def downgrade() -> None:
    raise RuntimeError(
        "La migración de llamadas UUID a identidad BIGINT no admite downgrade "
        "automático porque los identificadores anteriores se eliminaron."
    )
