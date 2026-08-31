"""Add visual billing plans, shared subscriptions and usage meters.

Revision ID: 0a1b2c3d4e5f
Revises: f7a8b9c0d1e2
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "0a1b2c3d4e5f"
down_revision: Union[str, None] = "f7a8b9c0d1e2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "billing_plans",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("currency", sa.String(length=3), server_default=sa.text("'EUR'"), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("char_length(currency) = 3", name="billing_plans_currency_check"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "billing_plan_components",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("plan_id", sa.String(length=64), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("fixed_fee", sa.Numeric(precision=12, scale=2), server_default=sa.text("0"), nullable=False),
        sa.Column("meter_code", sa.String(length=64), nullable=True),
        sa.Column("included_units", sa.Numeric(precision=14, scale=2), server_default=sa.text("0"), nullable=False),
        sa.Column("unit_label", sa.String(length=40), nullable=True),
        sa.Column("overage_unit_price", sa.Numeric(precision=12, scale=4), server_default=sa.text("0"), nullable=False),
        sa.Column("is_addon", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.CheckConstraint("fixed_fee >= 0", name="billing_components_fixed_fee_check"),
        sa.CheckConstraint("included_units >= 0", name="billing_components_included_check"),
        sa.CheckConstraint("overage_unit_price >= 0", name="billing_components_overage_check"),
        sa.ForeignKeyConstraint(["plan_id"], ["billing_plans.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("plan_id", "code", name="uq_billing_components_plan_code"),
    )
    op.create_index(
        "ix_billing_components_plan_order",
        "billing_plan_components",
        ["plan_id", "enabled", "sort_order"],
    )
    op.create_table(
        "billing_subscriptions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("plan_id", sa.String(length=64), nullable=False),
        sa.Column("display_name", sa.String(length=160), nullable=True),
        sa.Column("starts_on", sa.Date(), nullable=False),
        sa.Column("billing_interval_months", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "billing_interval_months BETWEEN 1 AND 120",
            name="billing_subscriptions_interval_check",
        ),
        sa.ForeignKeyConstraint(["plan_id"], ["billing_plans.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_billing_subscriptions_plan_active",
        "billing_subscriptions",
        ["plan_id", "active"],
    )
    op.create_table(
        "billing_subscription_restaurants",
        sa.Column("subscription_id", sa.BigInteger(), nullable=False),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("joined_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["restaurant_id"],
            ["restaurantes.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["subscription_id"],
            ["billing_subscriptions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("subscription_id", "restaurant_id"),
        sa.UniqueConstraint("restaurant_id", name="uq_billing_active_subscription_restaurant"),
    )
    op.create_index(
        "ix_billing_membership_restaurant",
        "billing_subscription_restaurants",
        ["restaurant_id", "subscription_id"],
    )
    op.create_table(
        "billing_usage_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("subscription_id", sa.BigInteger(), nullable=False),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("meter_code", sa.String(length=64), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("source", sa.String(length=64), server_default=sa.text("'manual'"), nullable=False),
        sa.Column("reference", sa.String(length=160), nullable=True),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.CheckConstraint("quantity >= 0", name="billing_usage_quantity_check"),
        sa.ForeignKeyConstraint(
            ["restaurant_id"],
            ["restaurantes.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["subscription_id"],
            ["billing_subscriptions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("subscription_id", "reference", name="uq_billing_usage_reference"),
    )
    op.create_index(
        "ix_billing_usage_cycle",
        "billing_usage_events",
        ["subscription_id", "occurred_at", "meter_code"],
    )
    op.create_index(
        "ix_billing_usage_restaurant",
        "billing_usage_events",
        ["restaurant_id", "occurred_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_billing_usage_restaurant", table_name="billing_usage_events")
    op.drop_index("ix_billing_usage_cycle", table_name="billing_usage_events")
    op.drop_table("billing_usage_events")
    op.drop_index("ix_billing_membership_restaurant", table_name="billing_subscription_restaurants")
    op.drop_table("billing_subscription_restaurants")
    op.drop_index("ix_billing_subscriptions_plan_active", table_name="billing_subscriptions")
    op.drop_table("billing_subscriptions")
    op.drop_index("ix_billing_components_plan_order", table_name="billing_plan_components")
    op.drop_table("billing_plan_components")
    op.drop_table("billing_plans")
