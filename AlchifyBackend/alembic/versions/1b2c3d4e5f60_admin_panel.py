"""Add private administrator users and immutable audit entries."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from alchify.auth.security import hash_password


revision = "1b2c3d4e5f60"
down_revision = "0a1b2c3d4e5f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "admin_users",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("username", sa.String(length=80), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("failed_login_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("session_version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("failed_login_attempts >= 0", name="admin_users_failed_login_check"),
        sa.UniqueConstraint("username", name="uq_admin_users_username"),
    )
    op.create_index("ix_admin_users_active_username", "admin_users", ["active", "username"])

    op.create_table(
        "admin_audit_log",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("batch_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("admin_user_id", sa.BigInteger(), nullable=True),
        sa.Column("username_snapshot", sa.String(length=80), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=80), nullable=False),
        sa.Column("entity_id", sa.String(length=160), nullable=True),
        sa.Column("restaurant_id", sa.String(length=64), nullable=True),
        sa.Column("before_snapshot", postgresql.JSONB(), nullable=True),
        sa.Column("after_snapshot", postgresql.JSONB(), nullable=True),
        sa.Column("metadata", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["admin_user_id"], ["admin_users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_admin_audit_created", "admin_audit_log", ["created_at", "id"])
    op.create_index("ix_admin_audit_entity", "admin_audit_log", ["entity_type", "entity_id", "created_at"])
    op.create_index("ix_admin_audit_batch", "admin_audit_log", ["batch_id"])

    bind = op.get_bind()
    bind.execute(
        sa.text(
            """
            INSERT INTO admin_users (username, password_hash, active)
            VALUES (:username, :password_hash, true)
            ON CONFLICT (username) DO NOTHING
            """
        ),
        {"username": "alchify", "password_hash": hash_password("alchify")},
    )


def downgrade() -> None:
    op.drop_index("ix_admin_audit_batch", table_name="admin_audit_log")
    op.drop_index("ix_admin_audit_entity", table_name="admin_audit_log")
    op.drop_index("ix_admin_audit_created", table_name="admin_audit_log")
    op.drop_table("admin_audit_log")
    op.drop_index("ix_admin_users_active_username", table_name="admin_users")
    op.drop_table("admin_users")
