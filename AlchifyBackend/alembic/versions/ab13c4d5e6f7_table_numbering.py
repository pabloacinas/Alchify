"""Stable table PKs and restaurant/zone display numbers.

Revision ID: ab13c4d5e6f7
Revises: f5b8c9d0e1f2
"""
from alembic import op
import sqlalchemy as sa

revision = "ab13c4d5e6f7"
down_revision = "f5b8c9d0e1f2"
branch_labels = depends_on = None


def upgrade():
    op.add_column("restaurantes", sa.Column("numeracion_por_zona", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    op.add_column("reservas_mesas", sa.Column("mesa_pk", sa.BigInteger(), nullable=True))
    op.execute("""UPDATE reservas_mesas rm SET mesa_pk = m.pk FROM mesas m
                  WHERE m.restaurant_id = rm.restaurant_id AND m.id = rm.mesa_id""")
    op.execute("""DO $$ BEGIN
      IF EXISTS (SELECT 1 FROM reservas_mesas WHERE mesa_pk IS NULL) THEN
        RAISE EXCEPTION 'Hay asignaciones sin mesa: no se puede migrar';
      END IF;
    END $$""")
    op.drop_constraint("fk_reservas_mesas_restaurant_mesa", "reservas_mesas", type_="foreignkey")
    op.drop_constraint("uq_mesas_sin_solapamiento", "reservas_mesas")
    op.drop_constraint("reservas_mesas_pkey", "reservas_mesas", type_="primary")
    op.drop_constraint("uq_mesas_restaurant_id", "mesas", type_="unique")
    op.alter_column("reservas_mesas", "mesa_pk", nullable=False)
    op.drop_column("reservas_mesas", "mesa_id")
    op.create_unique_constraint("uq_mesas_restaurant_pk", "mesas", ["restaurant_id", "pk"])
    op.create_unique_constraint("uq_mesas_restaurant_zona_numero", "mesas", ["restaurant_id", "ubicacion_id", "id"])
    op.create_check_constraint("mesas_numero_positivo", "mesas", "id > 0")
    op.create_primary_key("reservas_mesas_pkey", "reservas_mesas", ["restaurant_id", "reserva_id", "mesa_pk"])
    op.create_foreign_key("fk_reservas_mesas_restaurant_mesa", "reservas_mesas", "mesas", ["restaurant_id", "mesa_pk"], ["restaurant_id", "pk"])
    op.execute("ALTER TABLE reservas_mesas ADD CONSTRAINT uq_mesas_sin_solapamiento EXCLUDE USING gist (restaurant_id WITH =, mesa_pk WITH =, periodo WITH &&)")
    # A row-version update serializes writes even under repeatable-read. Every
    # SQL writer participates; no administrator-only bypass or SECURITY DEFINER.
    op.alter_column("mesas", "id", server_default=None)
    op.execute("""
    CREATE FUNCTION alchify_table_number_guard() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE by_zone boolean;
    BEGIN
      IF TG_OP = 'DELETE' THEN
        UPDATE restaurantes SET numeracion_por_zona = numeracion_por_zona WHERE id = OLD.restaurant_id;
        RETURN OLD;
      END IF;
      IF TG_OP = 'UPDATE' AND (OLD.pk, OLD.restaurant_id) IS DISTINCT FROM (NEW.pk, NEW.restaurant_id) THEN
        RAISE EXCEPTION 'La identidad de una mesa no se puede modificar' USING ERRCODE = '23514';
      END IF;
      IF TG_OP = 'UPDATE' AND (OLD.id, OLD.ubicacion_id) IS NOT DISTINCT FROM (NEW.id, NEW.ubicacion_id) THEN
        RETURN NEW;
      END IF;
      UPDATE restaurantes SET numeracion_por_zona = numeracion_por_zona
        WHERE id = NEW.restaurant_id RETURNING numeracion_por_zona INTO by_zone;
      IF NEW.id IS NULL THEN
        SELECT COALESCE(MAX(id), 0) + 1 INTO NEW.id FROM mesas
          WHERE restaurant_id = NEW.restaurant_id AND (NOT by_zone OR ubicacion_id = NEW.ubicacion_id);
      END IF;
      IF NOT by_zone AND EXISTS (
        SELECT 1 FROM mesas WHERE restaurant_id = NEW.restaurant_id AND id = NEW.id AND pk IS DISTINCT FROM NEW.pk
      ) THEN
        RAISE EXCEPTION 'Ya existe una mesa con ese número en el restaurante'
          USING ERRCODE = '23505', CONSTRAINT = 'uq_mesas_restaurant_global_numero';
      END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER mesas_00_number_guard BEFORE INSERT OR UPDATE OR DELETE ON mesas
      FOR EACH ROW EXECUTE FUNCTION alchify_table_number_guard();
    CREATE FUNCTION alchify_table_mode_guard() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF OLD.numeracion_por_zona AND NOT NEW.numeracion_por_zona AND EXISTS (
        SELECT 1 FROM mesas WHERE restaurant_id = NEW.id GROUP BY id HAVING COUNT(*) > 1
      ) THEN
        RAISE EXCEPTION 'Renumerar las mesas repetidas antes de activar la numeración global'
          USING ERRCODE = '23505', CONSTRAINT = 'uq_mesas_restaurant_global_numero';
      END IF;
      RETURN NEW;
    END $$;
    CREATE TRIGGER restaurantes_table_mode_guard BEFORE UPDATE OF numeracion_por_zona ON restaurantes
      FOR EACH ROW EXECUTE FUNCTION alchify_table_mode_guard();
    """)


def downgrade():
    op.execute("""DO $$ BEGIN
      IF EXISTS (SELECT 1 FROM mesas GROUP BY restaurant_id, id HAVING COUNT(*) > 1) THEN
        RAISE EXCEPTION 'Renumerar las mesas por restaurante antes de revertir';
      END IF;
    END $$""")
    op.execute("DROP TRIGGER mesas_00_number_guard ON mesas")
    op.execute("DROP FUNCTION alchify_table_number_guard()")
    op.execute("DROP TRIGGER restaurantes_table_mode_guard ON restaurantes")
    op.execute("DROP FUNCTION alchify_table_mode_guard()")
    op.add_column("reservas_mesas", sa.Column("mesa_id", sa.BigInteger(), nullable=True))
    op.execute("UPDATE reservas_mesas rm SET mesa_id = m.id FROM mesas m WHERE rm.restaurant_id = m.restaurant_id AND rm.mesa_pk = m.pk")
    op.drop_constraint("fk_reservas_mesas_restaurant_mesa", "reservas_mesas", type_="foreignkey")
    op.drop_constraint("uq_mesas_sin_solapamiento", "reservas_mesas")
    op.drop_constraint("reservas_mesas_pkey", "reservas_mesas", type_="primary")
    op.drop_constraint("uq_mesas_restaurant_pk", "mesas", type_="unique")
    op.drop_constraint("uq_mesas_restaurant_zona_numero", "mesas", type_="unique")
    op.drop_constraint("mesas_numero_positivo", "mesas", type_="check")
    op.alter_column("reservas_mesas", "mesa_id", nullable=False)
    op.drop_column("reservas_mesas", "mesa_pk")
    op.create_unique_constraint("uq_mesas_restaurant_id", "mesas", ["restaurant_id", "id"])
    op.create_primary_key("reservas_mesas_pkey", "reservas_mesas", ["restaurant_id", "reserva_id", "mesa_id"])
    op.create_foreign_key("fk_reservas_mesas_restaurant_mesa", "reservas_mesas", "mesas", ["restaurant_id", "mesa_id"], ["restaurant_id", "id"])
    op.execute("ALTER TABLE reservas_mesas ADD CONSTRAINT uq_mesas_sin_solapamiento EXCLUDE USING gist (restaurant_id WITH =, mesa_id WITH =, periodo WITH &&)")
    op.alter_column("mesas", "id", server_default=sa.text("next_restaurant_table_id()"))
    op.drop_column("restaurantes", "numeracion_por_zona")
