"""Add call history and conversation transcripts.

Revision ID: 5f4e2c9a7b11
Revises: 2c0c4e9f6d1a
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "5f4e2c9a7b11"
down_revision: Union[str, None] = "2c0c4e9f6d1a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "llamadas",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("restaurante_id", sa.String(), server_default=sa.text("'default'"), nullable=False),
        sa.Column("twilio_call_sid", sa.String(), nullable=True),
        sa.Column("stream_sid", sa.String(), nullable=True),
        sa.Column("telefono", sa.String(), nullable=False),
        sa.Column("telefono_normalizado", sa.String(), nullable=False),
        sa.Column("iniciada_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finalizada_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estado", sa.String(), server_default=sa.text("'en_curso'"), nullable=False),
        sa.Column("codigo_reserva", sa.String(), nullable=True),
        sa.Column("latencia_saludo_inicial_ms", sa.Float(), nullable=True),
        sa.Column("latencia_media_turno_ms", sa.Float(), nullable=True),
        sa.Column("latencia_min_turno_ms", sa.Float(), nullable=True),
        sa.Column("latencia_max_turno_ms", sa.Float(), nullable=True),
        sa.Column("numero_turnos", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.CheckConstraint(
            "estado IN ('en_curso', 'completada', 'error', 'abandonada')",
            name="llamadas_estado_check",
        ),
        sa.CheckConstraint("numero_turnos >= 0", name="llamadas_numero_turnos_check"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("twilio_call_sid", name="uq_llamadas_twilio_call_sid"),
        sa.UniqueConstraint("stream_sid", name="uq_llamadas_stream_sid"),
    )
    op.create_index(
        "ix_llamadas_restaurante_inicio",
        "llamadas",
        ["restaurante_id", "iniciada_en"],
    )
    op.create_index(
        "ix_llamadas_restaurante_telefono_inicio",
        "llamadas",
        ["restaurante_id", "telefono_normalizado", "iniciada_en"],
    )

    op.create_table(
        "llamadas_mensajes",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("llamada_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("ocurrido_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("emisor", sa.String(), nullable=False),
        sa.Column("texto", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "emisor IN ('cliente', 'asistente')",
            name="llamadas_mensajes_emisor_check",
        ),
        sa.CheckConstraint("orden >= 0", name="llamadas_mensajes_orden_check"),
        sa.ForeignKeyConstraint(["llamada_id"], ["llamadas.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_llamadas_mensajes_llamada_orden",
        "llamadas_mensajes",
        ["llamada_id", "orden"],
    )


def downgrade() -> None:
    op.drop_index("ix_llamadas_mensajes_llamada_orden", table_name="llamadas_mensajes")
    op.drop_table("llamadas_mensajes")
    op.drop_index("ix_llamadas_restaurante_telefono_inicio", table_name="llamadas")
    op.drop_index("ix_llamadas_restaurante_inicio", table_name="llamadas")
    op.drop_table("llamadas")
