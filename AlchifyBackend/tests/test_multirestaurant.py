from sqlalchemy import JSON, MetaData, create_engine, select, update
from sqlalchemy.orm import Session

from alchify.database.models import AppUser, Mesa, Restaurant, Ubicacion
from alchify.auth.security import create_access_token, decode_access_token


def _restaurant(restaurant_id: str) -> Restaurant:
    return Restaurant(
        id=restaurant_id, name=restaurant_id, assistant_name="Ada",
        timezone="Europe/Madrid", language="es-ES",
        reservation_duration_minutes=60, max_party_size=20,
        contact_email=f"{restaurant_id}@example.com",
        initial_greeting="Hola", reservation_farewell="Adiós",
        phone_reservation_farewell="Adiós",
        sms_reservation_template="{codigo}", sms_cancellation_message="{nombre}",
        whatsapp_reservation_template="{codigo}", active=True,
    )


def test_scope_orm_aisla_identificadores_y_usuarios_repetidos():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Restaurant.__table__.create(engine)
    Ubicacion.__table__.create(engine)
    # This isolated tenant-filter unit test uses SQLite; production JSONB and
    # its PostgreSQL constraint are verified by the floor-plan integration tests.
    metadata = MetaData()
    Restaurant.__table__.to_metadata(metadata)
    Ubicacion.__table__.to_metadata(metadata)
    mesa_table = Mesa.__table__.to_metadata(metadata)
    mesa_table.c.plano_sillas.type = JSON(none_as_null=True)
    mesa_table.constraints = {constraint for constraint in mesa_table.constraints if constraint.name != "mesas_plano_sillas"}
    mesa_table.create(engine)
    AppUser.__table__.create(engine)
    with Session(engine) as session:
        session.info["restaurant_id"] = "alchi-burger"
        session.add_all([_restaurant("alchi-burger"), _restaurant("otro-restaurante")])
        session.add_all([
            Ubicacion(pk=1, restaurant_id="alchi-burger", id="1", nombre="Sala"),
            Ubicacion(pk=2, restaurant_id="otro-restaurante", id="1", nombre="Sala"),
            Mesa(pk=1, restaurant_id="alchi-burger", id=1, ubicacion_id="1", capacidad=4),
            Mesa(pk=2, restaurant_id="otro-restaurante", id=1, ubicacion_id="1", capacidad=8),
            AppUser(id=1, restaurant_id="alchi-burger", username="admin", password_hash="a"),
            AppUser(id=2, restaurant_id="otro-restaurante", username="admin", password_hash="b"),
        ])
        session.commit()

        assert session.scalars(select(Ubicacion)).one().restaurant_id == "alchi-burger"
        assert session.scalars(select(Mesa)).one().capacidad == 4
        assert session.scalars(select(AppUser).where(AppUser.username == "admin")).one().password_hash == "a"

        session.execute(update(Mesa).values(capacidad=6))
        session.commit()
        all_tables = session.scalars(
            select(Mesa).execution_options(skip_tenant_scope=True).order_by(Mesa.pk)
        ).all()
        assert [table.capacidad for table in all_tables] == [6, 8]


def test_migraciones_no_activan_rls():
    from pathlib import Path
    versions = Path(__file__).resolve().parents[1] / "alembic" / "versions"
    initial = (versions / "a2b3c4d5e6f7_multi_restaurant.py").read_text(encoding="utf-8")
    cleanup = (versions / "b3c4d5e6f7a8_disable_row_level_security.py").read_text(encoding="utf-8")
    assert "FORCE ROW LEVEL SECURITY" not in initial
    assert "CREATE POLICY" not in initial
    assert "DISABLE ROW LEVEL SECURITY" in cleanup


def test_jwt_incluye_restaurante_interno_sin_cambiar_contrato_publico():
    token, _ = create_access_token(user_id=7, username="admin", restaurant_id="otro-restaurante")
    payload = decode_access_token(token)
    assert payload["restaurant_id"] == "otro-restaurante"
    assert payload["sub"] == "7"
