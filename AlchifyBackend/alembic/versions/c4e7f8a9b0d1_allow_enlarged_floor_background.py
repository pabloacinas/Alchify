"""Allow backgrounds larger than the canvas, centered and clipped by the client."""
from alembic import op
import sqlalchemy as sa

revision = "c4e7f8a9b0d1"
down_revision = "b3d6e7f8a9c0"
branch_labels = depends_on = None


def constraint(width, height):
    return ("(plano_fondo_ancho IS NULL AND plano_fondo_alto IS NULL) OR "
            "(plano_fondo IS NOT NULL AND plano_fondo_ancho IS NOT NULL AND plano_fondo_alto IS NOT NULL "
            f"AND plano_fondo_ancho BETWEEN 1 AND {width} AND plano_fondo_alto BETWEEN 1 AND {height})")


def upgrade():
    op.drop_constraint("ubicaciones_plano_fondo_dimensiones", "ubicaciones", type_="check")
    op.create_check_constraint("ubicaciones_plano_fondo_dimensiones", "ubicaciones", constraint("10000", "10000"))
    op.execute("UPDATE ubicaciones SET plano_version = plano_version + 1")


def downgrade():
    if op.get_bind().execute(sa.text("SELECT count(*) FROM ubicaciones WHERE plano_fondo_ancho > plano_ancho OR plano_fondo_alto > plano_alto")).scalar_one():
        raise RuntimeError("Hay fondos mayores que su lienzo. Restablece su tamaño antes de revertir.")
    op.drop_constraint("ubicaciones_plano_fondo_dimensiones", "ubicaciones", type_="check")
    op.create_check_constraint("ubicaciones_plano_fondo_dimensiones", "ubicaciones", constraint("plano_ancho", "plano_alto"))
    op.execute("UPDATE ubicaciones SET plano_version = plano_version + 1")
