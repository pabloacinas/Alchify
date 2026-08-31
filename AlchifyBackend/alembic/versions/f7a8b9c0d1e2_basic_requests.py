"""Add basic-mode reservation requests.

Revision ID: f7a8b9c0d1e2
Revises: e6f7a8b9c0d1
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f7a8b9c0d1e2"
down_revision: Union[str, None] = "e6f7a8b9c0d1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("reservas_estado_check", "reservas", type_="check")
    op.drop_constraint("reservas_modo_asignacion_check", "reservas", type_="check")
    op.drop_constraint("notification_events_type_check", "notification_events", type_="check")
    op.alter_column("reservas", "codigo_confirmacion", existing_type=sa.String(), nullable=True)
    op.add_column("reservas", sa.Column("modo_servicio", sa.String(length=16), server_default="complete", nullable=False))
    op.add_column("reservas", sa.Column("observaciones", sa.Text(), nullable=True))
    op.add_column("reservas", sa.Column("decidida_en", sa.DateTime(timezone=True), nullable=True))
    op.add_column("reservas", sa.Column("decidida_por_usuario_id", sa.BigInteger(), nullable=True))
    op.add_column("reservas", sa.Column("motivo_decision", sa.Text(), nullable=True))
    op.create_check_constraint("reservas_estado_check", "reservas", "estado IN ('pendiente', 'confirmada', 'cancelada', 'finalizada')")
    op.create_check_constraint("reservas_modo_asignacion_check", "reservas", "modo_asignacion IN ('automatica', 'manual', 'externa')")
    op.create_check_constraint("reservas_modo_servicio_check", "reservas", "modo_servicio IN ('basic', 'complete', 'integrated')")
    op.create_check_constraint("reservas_codigo_estado_check", "reservas", "estado = 'pendiente' OR codigo_confirmacion IS NOT NULL")
    op.create_foreign_key(
        "fk_reservas_decidida_por_usuario", "reservas", "app_users",
        ["restaurant_id", "decidida_por_usuario_id"], ["restaurant_id", "id"],
    )
    op.create_check_constraint(
        "notification_events_type_check", "notification_events",
        "event_type IN ('alta', 'modificacion', 'cancelacion', 'solicitud', 'aceptacion', 'rechazo')",
    )


def downgrade() -> None:
    # La revisión antigua exige un código para cada reserva. Buscar el primer
    # código libre por restaurante evita colisiones con códigos ya existentes
    # al revertir una instalación que haya acumulado solicitudes pendientes.
    op.execute("""
        DO $$
        DECLARE
            pendiente RECORD;
            candidato TEXT;
            desplazamiento BIGINT;
        BEGIN
            FOR pendiente IN
                SELECT restaurant_id, id
                FROM reservas
                WHERE estado = 'pendiente'
                ORDER BY restaurant_id, id
            LOOP
                desplazamiento := 0;
                LOOP
                    candidato := LPAD(((pendiente.id + desplazamiento) % 1000000)::text, 6, '0');
                    EXIT WHEN NOT EXISTS (
                        SELECT 1
                        FROM reservas existente
                        WHERE existente.restaurant_id = pendiente.restaurant_id
                          AND existente.codigo_confirmacion = candidato
                          AND existente.id <> pendiente.id
                    );
                    desplazamiento := desplazamiento + 1;
                    IF desplazamiento > 1000000 THEN
                        RAISE EXCEPTION 'No hay códigos de confirmación libres para %', pendiente.restaurant_id;
                    END IF;
                END LOOP;
                UPDATE reservas
                SET estado = 'cancelada', codigo_confirmacion = candidato
                WHERE restaurant_id = pendiente.restaurant_id AND id = pendiente.id;
            END LOOP;
        END $$;
    """)
    op.execute("UPDATE reservas SET modo_asignacion = 'automatica' WHERE modo_asignacion = 'externa'")
    op.drop_constraint("notification_events_type_check", "notification_events", type_="check")
    op.drop_constraint("fk_reservas_decidida_por_usuario", "reservas", type_="foreignkey")
    op.drop_constraint("reservas_codigo_estado_check", "reservas", type_="check")
    op.drop_constraint("reservas_modo_servicio_check", "reservas", type_="check")
    op.drop_constraint("reservas_modo_asignacion_check", "reservas", type_="check")
    op.drop_constraint("reservas_estado_check", "reservas", type_="check")
    op.drop_column("reservas", "motivo_decision")
    op.drop_column("reservas", "decidida_por_usuario_id")
    op.drop_column("reservas", "decidida_en")
    op.drop_column("reservas", "observaciones")
    op.drop_column("reservas", "modo_servicio")
    op.alter_column("reservas", "codigo_confirmacion", existing_type=sa.String(), nullable=False)
    op.create_check_constraint("reservas_estado_check", "reservas", "estado IN ('confirmada', 'cancelada', 'finalizada')")
    op.create_check_constraint("reservas_modo_asignacion_check", "reservas", "modo_asignacion IN ('automatica', 'manual')")
    op.create_check_constraint("notification_events_type_check", "notification_events", "event_type IN ('alta', 'modificacion', 'cancelacion')")
