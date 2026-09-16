"""Keep gross and reconciled/net call costs separate."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "5a6b7c8d9e0f"
down_revision: Union[str, None] = "4f6a7b8c9d0e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "call_economics",
        sa.Column("reconciled_total_call_cost", sa.Numeric(24, 12), nullable=True),
    )
    op.add_column(
        "call_economics",
        sa.Column("reconciled_cost_per_minute", sa.Numeric(24, 12), nullable=True),
    )
    op.add_column(
        "call_cost_components",
        sa.Column("cost_basis", sa.String(length=16), server_default=sa.text("'gross'"), nullable=False),
    )
    op.create_check_constraint(
        "call_cost_components_basis_check",
        "call_cost_components",
        "cost_basis IN ('gross', 'net')",
    )
    # Se añaden columnas al final para no alterar el orden/tipo de las
    # columnas existentes del view (PostgreSQL exige conservarlas al hacer
    # CREATE OR REPLACE VIEW).
    op.execute(
        sa.text(
            """
            CREATE OR REPLACE VIEW call_cost_summary AS
            SELECT
                l.id AS call_id,
                l.restaurant_id,
                l.call_sid,
                l.iniciada_en,
                l.finalizada_en,
                l.estado,
                e.local_duration_seconds,
                e.twilio_duration_seconds,
                e.twilio_billed_minutes,
                e.reporting_currency,
                e.voice_direct_cost,
                e.linked_messaging_cost,
                e.direct_cost,
                e.allocated_cost,
                e.total_call_cost,
                e.interaction_total_cost,
                e.cost_per_minute,
                e.cost_basis,
                e.status AS economics_status,
                e.methodology_version,
                e.calculated_at,
                e.reconciled_at,
                e.next_attempt_at,
                e.reconciliation_attempts,
                e.last_error,
                e.runtime_snapshot,
                e.audit_metadata,
                e.created_at AS economics_created_at,
                e.updated_at AS economics_updated_at,
                e.reconciled_total_call_cost,
                e.reconciled_cost_per_minute
            FROM llamadas l
            LEFT JOIN call_economics e
              ON e.call_id = l.id AND e.restaurant_id = l.restaurant_id
            """
        )
    )


def downgrade() -> None:
    op.execute(sa.text("DROP VIEW IF EXISTS call_cost_summary"))
    op.drop_constraint("call_cost_components_basis_check", "call_cost_components", type_="check")
    op.drop_column("call_cost_components", "cost_basis")
    op.drop_column("call_economics", "reconciled_cost_per_minute")
    op.drop_column("call_economics", "reconciled_total_call_cost")
    op.execute(
        sa.text(
            """
            CREATE VIEW call_cost_summary AS
            SELECT
                l.id AS call_id, l.restaurant_id, l.call_sid, l.iniciada_en,
                l.finalizada_en, l.estado, e.local_duration_seconds,
                e.twilio_duration_seconds, e.twilio_billed_minutes,
                e.reporting_currency, e.voice_direct_cost,
                e.linked_messaging_cost, e.direct_cost, e.allocated_cost,
                e.total_call_cost, e.interaction_total_cost, e.cost_per_minute,
                e.cost_basis, e.status AS economics_status,
                e.methodology_version, e.calculated_at, e.reconciled_at,
                e.next_attempt_at, e.reconciliation_attempts, e.last_error,
                e.runtime_snapshot, e.audit_metadata,
                e.created_at AS economics_created_at,
                e.updated_at AS economics_updated_at
            FROM llamadas l
            LEFT JOIN call_economics e
              ON e.call_id = l.id AND e.restaurant_id = l.restaurant_id
            """
        )
    )
