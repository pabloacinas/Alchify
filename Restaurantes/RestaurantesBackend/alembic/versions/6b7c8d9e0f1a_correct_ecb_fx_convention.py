"""Correct ECB quote convention used by call economics.

Revision ID: 6b7c8d9e0f1a
Revises: 5a6b7c8d9e0f
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "6b7c8d9e0f1a"
down_revision: Union[str, None] = "5a6b7c8d9e0f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _refresh_gross_summaries() -> None:
    """Recalcula los importes derivados sin tocar el ledger nativo."""

    op.execute(
        sa.text(
            """
            WITH gross AS (
                SELECT
                    e.call_id,
                    e.restaurant_id,
                    COALESCE(SUM(c.reporting_amount) FILTER (
                        WHERE c.cost_basis = 'gross' AND c.component_type = 'voice'
                    ), 0) AS voice_cost,
                    COALESCE(SUM(c.reporting_amount) FILTER (
                        WHERE c.cost_basis = 'gross' AND c.component_type = 'messaging'
                    ), 0) AS messaging_cost,
                    COALESCE(SUM(c.reporting_amount) FILTER (
                        WHERE c.cost_basis = 'gross'
                          AND c.component_type NOT IN ('voice', 'messaging')
                          AND c.accuracy IN ('allocated_estimate', 'billing_reconciled')
                    ), 0) AS allocated_cost
                FROM call_economics e
                LEFT JOIN call_cost_components c
                  ON c.call_id = e.call_id AND c.restaurant_id = e.restaurant_id
                GROUP BY e.call_id, e.restaurant_id
            )
            UPDATE call_economics e
            SET
                voice_direct_cost = ROUND(g.voice_cost, 12),
                linked_messaging_cost = ROUND(g.messaging_cost, 12),
                direct_cost = ROUND(g.voice_cost + g.messaging_cost, 12),
                allocated_cost = ROUND(g.allocated_cost, 12),
                total_call_cost = ROUND(g.voice_cost + g.allocated_cost, 12),
                interaction_total_cost = ROUND(g.voice_cost + g.messaging_cost + g.allocated_cost, 12),
                cost_per_minute = CASE
                    WHEN COALESCE(e.twilio_duration_seconds, e.local_duration_seconds, 0) > 0
                    THEN ROUND(
                        (g.voice_cost + g.allocated_cost)
                        / (COALESCE(e.twilio_duration_seconds, e.local_duration_seconds) / 60),
                        12
                    )
                    ELSE NULL
                END,
                updated_at = NOW()
            FROM gross g
            WHERE e.call_id = g.call_id AND e.restaurant_id = g.restaurant_id
            """
        )
    )


def _refresh_component_eur_amounts() -> None:
    op.execute(
        sa.text(
            """
            UPDATE call_cost_components c
            SET reporting_amount = ROUND(
                c.native_amount * (
                    SELECT fx.rate
                    FROM fx_rates fx
                    WHERE fx.base_currency = c.native_currency
                      AND fx.quote_currency = c.reporting_currency
                      AND fx.rate_date <= COALESCE(c.observed_at, c.calculated_at)::date
                    ORDER BY fx.rate_date DESC
                    LIMIT 1
                ),
                12
            )
            WHERE c.native_amount IS NOT NULL
              AND c.native_currency <> c.reporting_currency
              AND c.reporting_currency = 'EUR'
              AND EXISTS (
                  SELECT 1
                  FROM fx_rates fx
                  WHERE fx.base_currency = c.native_currency
                    AND fx.quote_currency = c.reporting_currency
                    AND fx.rate_date <= COALESCE(c.observed_at, c.calculated_at)::date
              )
            """
        )
    )
    _refresh_gross_summaries()


def upgrade() -> None:
    # ECB's EXR D.USD.EUR series means USD per EUR, while ``fx_rates`` is
    # defined as quote currency per base currency (EUR per USD).
    op.execute(
        sa.text(
            """
            UPDATE fx_rates
            SET rate = 1 / rate
            WHERE source = 'ecb-exr'
              AND quote_currency = 'EUR'
              AND base_currency <> 'EUR'
            """
        )
    )
    _refresh_component_eur_amounts()


def downgrade() -> None:
    op.execute(
        sa.text(
            """
            UPDATE fx_rates
            SET rate = 1 / rate
            WHERE source = 'ecb-exr'
              AND quote_currency = 'EUR'
              AND base_currency <> 'EUR'
            """
        )
    )
    _refresh_component_eur_amounts()
