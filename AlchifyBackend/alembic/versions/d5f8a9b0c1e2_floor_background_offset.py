"""Persist background translation relative to the centered position."""
from alembic import op
import sqlalchemy as sa
revision = "d5f8a9b0c1e2"
down_revision = "c4e7f8a9b0d1"
branch_labels = depends_on = None

def upgrade():
    for axis in ("x", "y"):
        op.add_column("ubicaciones", sa.Column("plano_fondo_" + axis, sa.Float(), nullable=False, server_default="0"))
        op.create_check_constraint("ubicaciones_fondo_" + axis, "ubicaciones", f"plano_fondo_{axis} BETWEEN -10000 AND 10000")
    op.execute("UPDATE ubicaciones SET plano_version = plano_version + 1")

def downgrade():
    for axis in ("x", "y"):
        op.drop_constraint("ubicaciones_fondo_" + axis, "ubicaciones", type_="check")
        op.drop_column("ubicaciones", "plano_fondo_" + axis)
    op.execute("UPDATE ubicaciones SET plano_version = plano_version + 1")
