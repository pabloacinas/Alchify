"""Carta estructurada por restaurante, independiente de documentos."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "e6a9b0c1d2f3"
down_revision = "d5f8a9b0c1e2"
branch_labels = depends_on = None


def upgrade():
    op.create_table("productos_pedido",
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("restaurant_id", sa.String(64), sa.ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("nombre", sa.String(200), nullable=False),
        sa.Column("descripcion", sa.String(500), nullable=False, server_default=""),
        sa.Column("aliases", JSONB(), nullable=False, server_default="[]"),
        sa.Column("precio_centimos", sa.Integer(), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.CheckConstraint("precio_centimos >= 0 AND version > 0", name="productos_pedido_valores"),
        sa.UniqueConstraint("restaurant_id", "id", name="uq_productos_pedido_tenant_id"))


def downgrade():
    op.execute("DO $$ BEGIN IF EXISTS (SELECT 1 FROM productos_pedido) THEN RAISE EXCEPTION 'La carta contiene datos'; END IF; END $$")
    op.drop_table("productos_pedido")
