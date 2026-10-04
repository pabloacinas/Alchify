"""Persistent floor plans and inventory concurrency guard.

Revision ID: f5b8c9d0e1f2
Revises: e4a7b8c9d0e1
"""
from alembic import op
import sqlalchemy as sa

revision = "f5b8c9d0e1f2"
down_revision = "e4a7b8c9d0e1"
branch_labels = None
depends_on = None


def upgrade():
    for name, kind, default in (
        ("plano_ancho", sa.Integer(), "1600"),
        ("plano_alto", sa.Integer(), "1000"),
        ("plano_version", sa.BigInteger(), "0"),
    ):
        op.add_column("ubicaciones", sa.Column(name, kind, nullable=False, server_default=default))
    op.add_column("ubicaciones", sa.Column("plano_fondo", sa.String(255), nullable=True))
    op.add_column("ubicaciones", sa.Column("plano_fondo_tipo", sa.String(32), nullable=True))
    op.add_column("mesas", sa.Column("plano_x", sa.Float(), nullable=True))
    op.add_column("mesas", sa.Column("plano_y", sa.Float(), nullable=True))
    op.create_check_constraint("ubicaciones_plano_dimensiones", "ubicaciones",
                               "plano_ancho BETWEEN 400 AND 10000 AND plano_alto BETWEEN 400 AND 10000")
    op.create_check_constraint("mesas_plano_posicion", "mesas",
                               "(plano_x IS NULL AND plano_y IS NULL) OR (plano_x IS NOT NULL AND plano_y IS NOT NULL AND plano_x >= 0 AND plano_y >= 0)")
    # Inventory changes, including administrative SQL, invalidate open drafts.
    # Position-only updates intentionally leave the version to the batch save.
    op.execute("""
    CREATE FUNCTION alchify_inventory_floor_plan() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF TG_OP = 'UPDATE' THEN
        IF (OLD.restaurant_id, OLD.id, OLD.ubicacion_id, OLD.capacidad, OLD.activa)
           IS NOT DISTINCT FROM
           (NEW.restaurant_id, NEW.id, NEW.ubicacion_id, NEW.capacidad, NEW.activa) THEN
          RETURN NEW;
        END IF;
        IF (OLD.restaurant_id, OLD.ubicacion_id) IS DISTINCT FROM
           (NEW.restaurant_id, NEW.ubicacion_id) THEN
          NEW.plano_x := NULL;
          NEW.plano_y := NULL;
        END IF;
      END IF;
      IF TG_OP IN ('UPDATE', 'DELETE') THEN
        UPDATE ubicaciones SET plano_version = plano_version + 1
          WHERE restaurant_id = OLD.restaurant_id AND id = OLD.ubicacion_id;
      END IF;
      IF TG_OP = 'INSERT' THEN
        UPDATE ubicaciones SET plano_version = plano_version + 1
          WHERE restaurant_id = NEW.restaurant_id AND id = NEW.ubicacion_id;
      ELSIF TG_OP = 'UPDATE' AND
            (OLD.restaurant_id, OLD.ubicacion_id) IS DISTINCT FROM
            (NEW.restaurant_id, NEW.ubicacion_id) THEN
        UPDATE ubicaciones SET plano_version = plano_version + 1
          WHERE restaurant_id = NEW.restaurant_id AND id = NEW.ubicacion_id;
      END IF;
      IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER mesas_floor_plan_inventory BEFORE INSERT OR UPDATE OR DELETE ON mesas
      FOR EACH ROW EXECUTE FUNCTION alchify_inventory_floor_plan();
    """)


def downgrade():
    op.execute("DROP TRIGGER mesas_floor_plan_inventory ON mesas")
    op.execute("DROP FUNCTION alchify_inventory_floor_plan()")
    op.drop_constraint("mesas_plano_posicion", "mesas", type_="check")
    op.drop_constraint("ubicaciones_plano_dimensiones", "ubicaciones", type_="check")
    for name in ("plano_y", "plano_x"):
        op.drop_column("mesas", name)
    for name in ("plano_fondo_tipo", "plano_fondo", "plano_version", "plano_alto", "plano_ancho"):
        op.drop_column("ubicaciones", name)
