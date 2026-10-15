"""Persist independently editable floor background dimensions."""
from alembic import op
import sqlalchemy as sa

revision = "b3d6e7f8a9c0"
down_revision = "a2c5d6e7f8b9"
branch_labels = depends_on = None


def upgrade():
    # NULL keeps the existing proportional, centered fit to the canvas.
    op.add_column("ubicaciones", sa.Column("plano_fondo_ancho", sa.Float(), nullable=True))
    op.add_column("ubicaciones", sa.Column("plano_fondo_alto", sa.Float(), nullable=True))
    op.create_check_constraint(
        "ubicaciones_plano_fondo_dimensiones", "ubicaciones",
        "(plano_fondo_ancho IS NULL AND plano_fondo_alto IS NULL) OR "
        "(plano_fondo IS NOT NULL AND plano_fondo_ancho IS NOT NULL AND plano_fondo_alto IS NOT NULL "
        "AND plano_fondo_ancho BETWEEN 1 AND plano_ancho AND plano_fondo_alto BETWEEN 1 AND plano_alto)",
    )
    op.execute("UPDATE ubicaciones SET plano_version = plano_version + 1")


def downgrade():
    op.drop_constraint("ubicaciones_plano_fondo_dimensiones", "ubicaciones", type_="check")
    op.drop_column("ubicaciones", "plano_fondo_alto")
    op.drop_column("ubicaciones", "plano_fondo_ancho")
    op.execute("UPDATE ubicaciones SET plano_version = plano_version + 1")
