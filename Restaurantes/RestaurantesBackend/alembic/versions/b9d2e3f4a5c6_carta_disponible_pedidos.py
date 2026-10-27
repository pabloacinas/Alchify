"""Disponibilidad para pedidos independiente de la vigencia en carta."""
from alembic import op
import sqlalchemy as sa

revision = "b9d2e3f4a5c6"
down_revision = "a8c1d2e3f4b5"
branch_labels = depends_on = None


def upgrade():
    # Mantener el comportamiento de las filas previas; las nuevas son opt-in.
    op.add_column("productos_pedido", sa.Column(
        "disponible_para_pedidos", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.alter_column("productos_pedido", "disponible_para_pedidos", server_default=sa.false())


def downgrade():
    op.drop_column("productos_pedido", "disponible_para_pedidos")
