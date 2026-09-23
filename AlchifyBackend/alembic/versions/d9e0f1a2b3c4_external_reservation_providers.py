"""Add external reservation provider references and operation recovery.

Revision ID: d9e0f1a2b3c4
Revises: c8d9e0f1a2b3
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "d9e0f1a2b3c4"
down_revision: Union[str, None] = "c8d9e0f1a2b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "external_reservation_references",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("external_id", sa.String(length=255), nullable=False),
        sa.Column("public_code", sa.String(length=255), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurantes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("restaurant_id", "id", name="uq_external_reservation_references_restaurant_id"),
        sa.UniqueConstraint("restaurant_id", "provider", "external_id", name="uq_external_reservation_reference"),
    )
    op.create_index("ix_external_reservation_public_code", "external_reservation_references", ["restaurant_id", "provider", "public_code"])
    op.create_table(
        "reservation_provider_operations",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("restaurant_id", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("operation_key", sa.String(length=160), nullable=False),
        sa.Column("operation_type", sa.String(length=24), nullable=False),
        sa.Column("command_hash", sa.String(length=64), nullable=False),
        sa.Column("external_id", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="pending", nullable=False),
        sa.Column("result", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('pending', 'succeeded', 'failed', 'uncertain')", name="reservation_provider_operations_status_check"),
        sa.ForeignKeyConstraint(
            ["restaurant_id", "provider", "external_id"],
            [
                "external_reservation_references.restaurant_id",
                "external_reservation_references.provider",
                "external_reservation_references.external_id",
            ],
            name="fk_reservation_provider_operation_reference",
        ),
        sa.ForeignKeyConstraint(["restaurant_id"], ["restaurantes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("restaurant_id", "id", name="uq_reservation_provider_operations_restaurant_id"),
        sa.UniqueConstraint("restaurant_id", "provider", "operation_key", name="uq_reservation_provider_operation_key"),
    )
    op.create_index("ix_reservation_provider_operations_status", "reservation_provider_operations", ["restaurant_id", "provider", "status", "updated_at"])
    op.add_column("llamadas", sa.Column("reserva_proveedor", sa.String(length=32), nullable=True))
    op.add_column("llamadas", sa.Column("reserva_externa_id", sa.String(length=255), nullable=True))
    op.create_index("ix_llamadas_reserva_externa", "llamadas", ["restaurant_id", "reserva_proveedor", "reserva_externa_id"])


def downgrade() -> None:
    op.drop_index("ix_llamadas_reserva_externa", table_name="llamadas")
    op.drop_column("llamadas", "reserva_externa_id")
    op.drop_column("llamadas", "reserva_proveedor")
    op.drop_index("ix_reservation_provider_operations_status", table_name="reservation_provider_operations")
    op.drop_table("reservation_provider_operations")
    op.drop_index("ix_external_reservation_public_code", table_name="external_reservation_references")
    op.drop_table("external_reservation_references")
