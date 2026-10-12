"""Table rotation and custom chairs.

Revision ID: d9f2a3b4c5e6
Revises: c8e1f2a3b4d5
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "d9f2a3b4c5e6"
down_revision = "c8e1f2a3b4d5"
branch_labels = None
depends_on = None


def inventory_function(with_chairs):
    reset = """
          NEW.plano_rotacion := 0;
          NEW.plano_sillas := NULL;
        ELSIF OLD.capacidad IS DISTINCT FROM NEW.capacidad THEN
          NEW.plano_sillas := NULL;
    """ if with_chairs else ""
    return """
    CREATE OR REPLACE FUNCTION alchify_inventory_floor_plan() RETURNS trigger LANGUAGE plpgsql AS $$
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
    """ + reset + """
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
    """


def upgrade():
    op.add_column("mesas", sa.Column("plano_rotacion", sa.Float(), nullable=False, server_default="0"))
    op.add_column("mesas", sa.Column("plano_sillas", JSONB(none_as_null=True), nullable=True))
    op.create_check_constraint("mesas_plano_rotacion", "mesas", "plano_rotacion >= 0 AND plano_rotacion < 360")
    op.create_check_constraint("mesas_plano_sillas", "mesas", "plano_sillas IS NULL OR jsonb_typeof(plano_sillas) = 'array'")
    op.execute(inventory_function(True))
    # Reject any draft opened before this upgrade.
    op.execute("UPDATE ubicaciones SET plano_version = plano_version + 1")


def downgrade():
    op.execute(inventory_function(False))
    op.drop_constraint("mesas_plano_sillas", "mesas", type_="check")
    op.drop_constraint("mesas_plano_rotacion", "mesas", type_="check")
    op.drop_column("mesas", "plano_sillas")
    op.drop_column("mesas", "plano_rotacion")
