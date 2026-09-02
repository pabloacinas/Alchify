"""Preserve billing membership history and version usage events."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "2d3e4f5a6b70"
down_revision = "1b2c3d4e5f60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "billing_subscription_restaurants",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
    )
    op.drop_constraint(
        "billing_subscription_restaurants_pkey",
        "billing_subscription_restaurants",
        type_="primary",
    )
    op.create_primary_key(
        "billing_subscription_restaurants_pkey",
        "billing_subscription_restaurants",
        ["id"],
    )
    op.add_column(
        "billing_subscription_restaurants",
        sa.Column("left_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_constraint(
        "uq_billing_active_subscription_restaurant",
        "billing_subscription_restaurants",
        type_="unique",
    )
    op.create_index(
        "uq_billing_current_membership_restaurant",
        "billing_subscription_restaurants",
        ["restaurant_id"],
        unique=True,
        postgresql_where=sa.text("left_at IS NULL"),
    )
    op.create_check_constraint(
        "billing_membership_dates_check",
        "billing_subscription_restaurants",
        "left_at IS NULL OR left_at >= joined_at",
    )
    op.add_column(
        "billing_usage_events",
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("billing_usage_events", "updated_at")
    op.drop_constraint(
        "billing_membership_dates_check",
        "billing_subscription_restaurants",
        type_="check",
    )
    op.drop_index(
        "uq_billing_current_membership_restaurant",
        table_name="billing_subscription_restaurants",
    )
    # A restaurant may have several historical memberships. Keep only the newest
    # one before restoring the former global uniqueness rule.
    op.execute(
        """
        DELETE FROM billing_subscription_restaurants old
        USING billing_subscription_restaurants newer
        WHERE old.restaurant_id = newer.restaurant_id
          AND (old.joined_at, old.id) < (newer.joined_at, newer.id)
        """
    )
    op.drop_constraint(
        "billing_subscription_restaurants_pkey",
        "billing_subscription_restaurants",
        type_="primary",
    )
    op.drop_column("billing_subscription_restaurants", "id")
    op.create_primary_key(
        "billing_subscription_restaurants_pkey",
        "billing_subscription_restaurants",
        ["subscription_id", "restaurant_id"],
    )
    op.drop_column("billing_subscription_restaurants", "left_at")
    op.create_unique_constraint(
        "uq_billing_active_subscription_restaurant",
        "billing_subscription_restaurants",
        ["restaurant_id"],
    )
