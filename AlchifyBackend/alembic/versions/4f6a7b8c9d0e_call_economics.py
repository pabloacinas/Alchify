"""Add auditable per-call economics ledger.

Revision ID: 4f6a7b8c9d0e
Revises: 3e4f5a6b7c81
"""

from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "4f6a7b8c9d0e"
down_revision: Union[str, None] = "3e4f5a6b7c81"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "call_economics",
        sa.Column("call_id", sa.BigInteger(), nullable=False),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("local_duration_seconds", sa.Numeric(14, 3), nullable=True),
        sa.Column("twilio_duration_seconds", sa.Numeric(14, 3), nullable=True),
        sa.Column("twilio_billed_minutes", sa.Numeric(14, 6), nullable=True),
        sa.Column("reporting_currency", sa.String(length=3), server_default=sa.text("'EUR'"), nullable=False),
        sa.Column("voice_direct_cost", sa.Numeric(24, 12), server_default=sa.text("0"), nullable=False),
        sa.Column("linked_messaging_cost", sa.Numeric(24, 12), server_default=sa.text("0"), nullable=False),
        sa.Column("direct_cost", sa.Numeric(24, 12), server_default=sa.text("0"), nullable=False),
        sa.Column("allocated_cost", sa.Numeric(24, 12), server_default=sa.text("0"), nullable=False),
        sa.Column("total_call_cost", sa.Numeric(24, 12), server_default=sa.text("0"), nullable=False),
        sa.Column("interaction_total_cost", sa.Numeric(24, 12), server_default=sa.text("0"), nullable=False),
        sa.Column("cost_per_minute", sa.Numeric(24, 12), nullable=True),
        sa.Column("cost_basis", sa.String(length=32), server_default=sa.text("'gross'"), nullable=False),
        sa.Column("status", sa.String(length=20), server_default=sa.text("'pending'"), nullable=False),
        sa.Column("methodology_version", sa.String(length=64), server_default=sa.text("'v1'"), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reconciled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reconciliation_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("runtime_snapshot", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("audit_metadata", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["restaurant_id", "call_id"],
            ["llamadas.restaurant_id", "llamadas.id"],
            name="fk_call_economics_call",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("call_id"),
        sa.UniqueConstraint("restaurant_id", "call_id", name="uq_call_economics_restaurant_call"),
        sa.CheckConstraint("status IN ('pending', 'partial', 'provisional', 'final', 'error')", name="call_economics_status_check"),
        sa.CheckConstraint("cost_basis IN ('gross', 'net')", name="call_economics_basis_check"),
        sa.CheckConstraint("reconciliation_attempts >= 0", name="call_economics_attempts_check"),
    )
    op.create_index("ix_call_economics_due", "call_economics", ["status", "next_attempt_at"])
    op.create_index("ix_call_economics_restaurant_created", "call_economics", ["restaurant_id", "created_at"])

    op.create_table(
        "call_cost_components",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("call_id", sa.BigInteger(), nullable=False),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("component_type", sa.String(length=32), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("service", sa.String(length=80), nullable=False),
        sa.Column("source_reference", sa.String(length=255), nullable=True),
        sa.Column("accuracy", sa.String(length=32), nullable=False),
        sa.Column("quantity", sa.Numeric(24, 12), nullable=True),
        sa.Column("quantity_unit", sa.String(length=40), nullable=True),
        sa.Column("unit_rate", sa.Numeric(30, 15), nullable=True),
        sa.Column("native_amount", sa.Numeric(24, 12), nullable=True),
        sa.Column("native_currency", sa.String(length=3), nullable=True),
        sa.Column("reporting_amount", sa.Numeric(24, 12), nullable=True),
        sa.Column("reporting_currency", sa.String(length=3), nullable=True),
        sa.Column("pricing_version", sa.String(length=100), nullable=True),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("calculated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("raw_metadata", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("idempotency_key", sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(
            ["restaurant_id", "call_id"],
            ["llamadas.restaurant_id", "llamadas.id"],
            name="fk_call_cost_components_call",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("restaurant_id", "idempotency_key", name="uq_call_cost_components_idempotency"),
        sa.CheckConstraint("accuracy IN ('provider_actual', 'usage_calculated', 'allocated_estimate', 'billing_reconciled', 'unknown')", name="call_cost_components_accuracy_check"),
    )
    op.create_index("ix_call_cost_components_call", "call_cost_components", ["restaurant_id", "call_id"])
    op.create_index("ix_call_cost_components_provider", "call_cost_components", ["restaurant_id", "provider", "calculated_at"])

    op.create_table(
        "call_ai_usage_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("call_id", sa.BigInteger(), nullable=False),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("session_index", sa.Integer(), nullable=False),
        sa.Column("connection_id", sa.String(length=80), nullable=False),
        sa.Column("event_index", sa.Integer(), nullable=False),
        sa.Column("model", sa.String(length=160), nullable=False),
        sa.Column("region", sa.String(length=80), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("input_text_tokens", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("output_text_tokens", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("input_audio_tokens", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("output_audio_tokens", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("input_video_tokens", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("output_video_tokens", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("cached_tokens", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("tool_use_prompt_tokens", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("thoughts_tokens", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_tokens", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("raw_usage", postgresql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["restaurant_id", "call_id"],
            ["llamadas.restaurant_id", "llamadas.id"],
            name="fk_call_ai_usage_events_call",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("restaurant_id", "call_id", "session_index", "event_index", name="uq_call_ai_usage_event_order"),
        sa.CheckConstraint("session_index >= 0", name="call_ai_usage_session_check"),
        sa.CheckConstraint("event_index >= 0", name="call_ai_usage_event_check"),
        sa.CheckConstraint("input_text_tokens >= 0 AND output_text_tokens >= 0 AND input_audio_tokens >= 0 AND output_audio_tokens >= 0", name="call_ai_usage_tokens_check"),
    )
    op.create_index("ix_call_ai_usage_events_call", "call_ai_usage_events", ["restaurant_id", "call_id", "session_index"])

    op.create_table(
        "pricing_catalog",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("service", sa.String(length=80), nullable=False),
        sa.Column("model", sa.String(length=160), nullable=True),
        sa.Column("region", sa.String(length=80), nullable=True),
        sa.Column("metric", sa.String(length=80), nullable=False),
        sa.Column("unit", sa.String(length=40), nullable=False),
        sa.Column("unit_rate", sa.Numeric(30, 15), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("source_hash", sa.String(length=128), nullable=True),
        sa.Column("metadata", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pricing_catalog_lookup", "pricing_catalog", ["provider", "service", "model", "region", "metric", "effective_from"])

    op.create_table(
        "fx_rates",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("rate_date", sa.Date(), nullable=False),
        sa.Column("base_currency", sa.String(length=3), nullable=False),
        sa.Column("quote_currency", sa.String(length=3), nullable=False),
        sa.Column("rate", sa.Numeric(24, 12), nullable=False),
        sa.Column("source", sa.String(length=80), nullable=False),
        sa.Column("source_reference", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("rate_date", "base_currency", "quote_currency", "source", name="uq_fx_rates_day_pair_source"),
        sa.CheckConstraint("rate > 0", name="fx_rates_positive_check"),
    )

    pricing = sa.table(
        "pricing_catalog",
        sa.column("provider", sa.String), sa.column("service", sa.String),
        sa.column("model", sa.String), sa.column("region", sa.String),
        sa.column("metric", sa.String), sa.column("unit", sa.String),
        sa.column("unit_rate", sa.Numeric), sa.column("currency", sa.String),
        sa.column("effective_from", sa.DateTime(timezone=True)), sa.column("source_url", sa.Text),
        sa.column("source_hash", sa.String),
    )
    effective_from = datetime(2026, 9, 16, tzinfo=timezone.utc)
    op.bulk_insert(
        pricing,
        [
            {"provider": "google", "service": "vertex-ai-live", "model": "gemini-live-2.5-flash-native-audio", "region": None, "metric": "input_text_tokens", "unit": "1M_token", "unit_rate": "0.50", "currency": "USD", "effective_from": effective_from, "source_url": "https://cloud.google.com/vertex-ai/generative-ai/pricing", "source_hash": "vertex-live-2026-09-16"},
            {"provider": "google", "service": "vertex-ai-live", "model": "gemini-live-2.5-flash-native-audio", "region": None, "metric": "input_audio_tokens", "unit": "1M_token", "unit_rate": "3.00", "currency": "USD", "effective_from": effective_from, "source_url": "https://cloud.google.com/vertex-ai/generative-ai/pricing", "source_hash": "vertex-live-2026-09-16"},
            {"provider": "google", "service": "vertex-ai-live", "model": "gemini-live-2.5-flash-native-audio", "region": None, "metric": "output_text_tokens", "unit": "1M_token", "unit_rate": "2.00", "currency": "USD", "effective_from": effective_from, "source_url": "https://cloud.google.com/vertex-ai/generative-ai/pricing", "source_hash": "vertex-live-2026-09-16"},
            {"provider": "google", "service": "vertex-ai-live", "model": "gemini-live-2.5-flash-native-audio", "region": None, "metric": "output_audio_tokens", "unit": "1M_token", "unit_rate": "12.00", "currency": "USD", "effective_from": effective_from, "source_url": "https://cloud.google.com/vertex-ai/generative-ai/pricing", "source_hash": "vertex-live-2026-09-16"},
            {"provider": "google", "service": "cloud-run", "model": None, "region": "europe-southwest1", "metric": "cpu_active_seconds", "unit": "vCPU_second", "unit_rate": "0.000024", "currency": "USD", "effective_from": effective_from, "source_url": "https://cloud.google.com/run/pricing", "source_hash": "cloud-run-request-madrid-2026-09-16"},
            {"provider": "google", "service": "cloud-run", "model": None, "region": "europe-southwest1", "metric": "memory_active_gib_seconds", "unit": "GiB_second", "unit_rate": "0.0000025", "currency": "USD", "effective_from": effective_from, "source_url": "https://cloud.google.com/run/pricing", "source_hash": "cloud-run-request-madrid-2026-09-16"},
            {"provider": "google", "service": "cloud-run", "model": None, "region": "europe-southwest1", "metric": "requests", "unit": "1M_request", "unit_rate": "0.40", "currency": "USD", "effective_from": effective_from, "source_url": "https://cloud.google.com/run/pricing", "source_hash": "cloud-run-request-madrid-2026-09-16"},
        ],
    )

    op.add_column("notification_events", sa.Column("source_call_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key(
        "fk_notification_events_source_call",
        "notification_events",
        "llamadas",
        ["restaurant_id", "source_call_id"],
        ["restaurant_id", "id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_notification_events_source_call", "notification_events", ["restaurant_id", "source_call_id"])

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
                e.updated_at AS economics_updated_at
            FROM llamadas l
            LEFT JOIN call_economics e
              ON e.call_id = l.id AND e.restaurant_id = l.restaurant_id
            """
        )
    )


def downgrade() -> None:
    op.execute(sa.text("DROP VIEW IF EXISTS call_cost_summary"))
    op.drop_index("ix_notification_events_source_call", table_name="notification_events")
    op.drop_constraint("fk_notification_events_source_call", "notification_events", type_="foreignkey")
    op.drop_column("notification_events", "source_call_id")
    op.drop_table("fx_rates")
    op.drop_index("ix_pricing_catalog_lookup", table_name="pricing_catalog")
    op.drop_table("pricing_catalog")
    op.drop_index("ix_call_ai_usage_events_call", table_name="call_ai_usage_events")
    op.drop_table("call_ai_usage_events")
    op.drop_index("ix_call_cost_components_provider", table_name="call_cost_components")
    op.drop_index("ix_call_cost_components_call", table_name="call_cost_components")
    op.drop_table("call_cost_components")
    op.drop_index("ix_call_economics_restaurant_created", table_name="call_economics")
    op.drop_index("ix_call_economics_due", table_name="call_economics")
    op.drop_table("call_economics")
