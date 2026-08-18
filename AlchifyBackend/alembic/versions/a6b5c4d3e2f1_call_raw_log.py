"""Store one raw log per call instead of transcript rows.

Revision ID: a6b5c4d3e2f1
Revises: 9d4e7f2a1b30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a6b5c4d3e2f1"
down_revision: Union[str, None] = "9d4e7f2a1b30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("llamadas", sa.Column("log_crudo", sa.Text(), nullable=True))

    # El historial previo no contiene el log completo, pero se conservan sus
    # transcripciones como texto de migración antes de retirar la tabla.
    op.execute(
        sa.text(
            """
            UPDATE llamadas AS l
            SET log_crudo = transcripciones.log_crudo
            FROM (
                SELECT
                    llamada_id,
                    string_agg(
                        '[' || to_char(ocurrido_en AT TIME ZONE 'Europe/Madrid', 'HH24:MI:SS') ||
                        '] [TRANSCRIPCIÓN MIGRADA] ' ||
                        CASE emisor
                            WHEN 'cliente' THEN 'Usuario'
                            ELSE 'Alchi'
                        END || ': ' || quote_literal(texto),
                        E'\n' ORDER BY orden
                    ) AS log_crudo
                FROM llamadas_mensajes
                GROUP BY llamada_id
            ) AS transcripciones
            WHERE l.id = transcripciones.llamada_id
            """
        )
    )
    op.drop_table("llamadas_mensajes")


def downgrade() -> None:
    raise RuntimeError(
        "La tabla llamadas_mensajes no se puede reconstruir automáticamente "
        "a partir de un log crudo."
    )
