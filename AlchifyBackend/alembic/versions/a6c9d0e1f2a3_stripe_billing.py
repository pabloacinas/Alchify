"""Stripe agreements, immutable cycle closes and durable payment operations."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = "a6c9d0e1f2a3"
down_revision = "b7d0e1f2a3b4"
branch_labels = depends_on = None


def upgrade():
    columns = [
        sa.Column("payment_provider", sa.String(16), nullable=False, server_default="local"),
        sa.Column("payer_email", sa.String(254)),
        sa.Column("stripe_tax_enabled", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("agreement_snapshot", pg.JSONB()),
        sa.Column("pending_restaurant_ids", pg.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("stripe_customer_id", sa.String(128)),
        sa.Column("stripe_subscription_id", sa.String(128)),
        sa.Column("payment_status", sa.String(32)),
        sa.Column("checkout_session_id", sa.String(128)),
        sa.Column("checkout_url", sa.Text()),
        sa.Column("checkout_expires_at", sa.DateTime(timezone=True)),
        sa.Column("checkout_generation", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("period_start", sa.DateTime(timezone=True)),
        sa.Column("period_end", sa.DateTime(timezone=True)),
        sa.Column("paid_through", sa.DateTime(timezone=True)),
        sa.Column("cancellation_requested_at", sa.DateTime(timezone=True)),
        sa.Column("cancellation_effective_at", sa.DateTime(timezone=True)),
    ]
    for column in columns:
        op.add_column("billing_subscriptions", column)
    op.create_unique_constraint("uq_billing_stripe_subscription", "billing_subscriptions", ["stripe_subscription_id"])
    op.create_check_constraint("billing_payment_provider_check", "billing_subscriptions", "payment_provider IN ('local', 'stripe')")
    for name in ("cancellation_requested_at", "cancellation_effective_at"):
        op.add_column("billing_subscription_restaurants", sa.Column(name, sa.DateTime(timezone=True)))
    op.create_table(
        "billing_payment_operations",
        sa.Column("id", pg.UUID(as_uuid=False), primary_key=True),
        sa.Column("subscription_id", sa.BigInteger(), sa.ForeignKey("billing_subscriptions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("payload", pg.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("error", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_billing_operations_pending", "billing_payment_operations", ["subscription_id", "status"])
    op.create_table(
        "billing_cycles",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("subscription_id", sa.BigInteger(), sa.ForeignKey("billing_subscriptions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("variable_amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("snapshot", pg.JSONB(), nullable=False),
        sa.Column("stripe_invoice_id", sa.String(128)),
        sa.Column("status", sa.String(32), nullable=False, server_default="closed"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("subscription_id", "period_start", "period_end", name="uq_billing_closed_cycle"),
        sa.CheckConstraint("period_end > period_start", name="billing_cycle_dates_check"),
    )
    op.create_table(
        "billing_invoices",
        sa.Column("stripe_invoice_id", sa.String(128), primary_key=True),
        sa.Column("subscription_id", sa.BigInteger(), sa.ForeignKey("billing_subscriptions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("total_minor", sa.BigInteger(), nullable=False),
        sa.Column("paid_minor", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("hosted_url", sa.Text()),
        sa.Column("pdf_url", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "billing_stripe_events",
        sa.Column("id", sa.String(128), primary_key=True),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("object_id", sa.String(128), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("error", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
    )


def downgrade():
    for table in ("billing_stripe_events", "billing_invoices", "billing_cycles", "billing_payment_operations"):
        op.drop_table(table)
    for name in ("cancellation_requested_at", "cancellation_effective_at"):
        op.drop_column("billing_subscription_restaurants", name)
    op.drop_constraint("billing_payment_provider_check", "billing_subscriptions", type_="check")
    op.drop_constraint("uq_billing_stripe_subscription", "billing_subscriptions", type_="unique")
    for name in ("payment_provider", "payer_email", "stripe_tax_enabled", "agreement_snapshot", "pending_restaurant_ids", "stripe_customer_id", "stripe_subscription_id", "payment_status", "checkout_session_id", "checkout_url", "checkout_expires_at", "checkout_generation", "period_start", "period_end", "paid_through", "cancellation_requested_at", "cancellation_effective_at"):
        op.drop_column("billing_subscriptions", name)
