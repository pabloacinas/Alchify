"""Put the call primary key first and store latency in seconds.

Revision ID: 8c2f6a1d4e30
Revises: 7b8d1e4c9a20
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8c2f6a1d4e30"
down_revision: Union[str, None] = "7b8d1e4c9a20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # PostgreSQL does not support changing the physical order of columns.
    # Recreate the small calls table with the desired order while preserving
    # its rows and the integer identifiers referenced by messages.
    op.create_table(
        "llamadas_reordenada",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("reserva_id", sa.BigInteger(), nullable=True),
        sa.Column("telefono", sa.String(), nullable=False),
        sa.Column("iniciada_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finalizada_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estado", sa.String(), server_default=sa.text("'en_curso'"), nullable=False),
        sa.Column("codigo_reserva", sa.String(), nullable=True),
        sa.Column("latencia_saludo_inicial_s", sa.Float(), nullable=True),
        sa.Column("latencia_media_turno_s", sa.Float(), nullable=True),
        sa.Column("latencia_min_turno_s", sa.Float(), nullable=True),
        sa.Column("latencia_max_turno_s", sa.Float(), nullable=True),
        sa.Column("numero_turnos", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.CheckConstraint(
            "estado IN ('en_curso', 'completada', 'error', 'abandonada')",
            name="llamadas_estado_check",
        ),
        sa.CheckConstraint("numero_turnos >= 0", name="llamadas_numero_turnos_check"),
        sa.ForeignKeyConstraint(
            ["reserva_id"],
            ["reservas.id"],
            name="fk_llamadas_reserva_id",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute(
        sa.text(
            """
            INSERT INTO llamadas_reordenada (
                id, reserva_id, telefono, iniciada_en, finalizada_en, estado,
                codigo_reserva, latencia_saludo_inicial_s,
                latencia_media_turno_s, latencia_min_turno_s,
                latencia_max_turno_s, numero_turnos
            )
            SELECT
                id, reserva_id, telefono, iniciada_en, finalizada_en, estado,
                codigo_reserva, latencia_saludo_inicial_ms / 1000.0,
                latencia_media_turno_ms / 1000.0,
                latencia_min_turno_ms / 1000.0,
                latencia_max_turno_ms / 1000.0, numero_turnos
            FROM llamadas
            """
        )
    )

    op.drop_constraint("fk_llamadas_mensajes_llamada_id", "llamadas_mensajes", type_="foreignkey")
    op.drop_table("llamadas")
    op.rename_table("llamadas_reordenada", "llamadas")

    op.execute(
        sa.text(
            """
            SELECT setval(
                pg_get_serial_sequence('llamadas', 'id'),
                COALESCE(MAX(id), 1),
                MAX(id) IS NOT NULL
            )
            FROM llamadas
            """
        )
    )
    op.create_foreign_key(
        "fk_llamadas_mensajes_llamada_id",
        "llamadas_mensajes",
        "llamadas",
        ["llamada_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_llamadas_telefono_inicio", "llamadas", ["telefono", "iniciada_en"])
    op.create_index("ix_llamadas_reserva_id", "llamadas", ["reserva_id"])


def downgrade() -> None:
    raise RuntimeError(
        "La migración de orden físico y unidades de latencia no admite "
        "downgrade automático sin perder la conversión de segundos."
    )
