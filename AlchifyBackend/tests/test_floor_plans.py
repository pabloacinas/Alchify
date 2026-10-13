import io
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import ValidationError
from sqlalchemy import text

from alchify.api.schemas.planos import PlanoGuardar
from alchify.config import Config
from alchify.reservations.domain import ReservationDomainError
from alchify.restaurant import floor_plans
from alchify.telephony.server import app


def picture(kind="PNG", size=(200, 100)):
    stream = io.BytesIO()
    Image.new("RGB", size, "white").save(stream, format=kind)
    return stream.getvalue()


@pytest.mark.parametrize("kind,mime", [("PNG", "image/png"), ("JPEG", "image/jpeg"), ("WEBP", "image/webp")])
def test_validates_actual_image_format(kind, mime):
    assert floor_plans.validate_image(picture(kind))[1] == mime


@pytest.mark.parametrize("raw", [b"fake png", b"x" * (5 * 1024 * 1024 + 1), picture(size=(8193, 1)), picture("GIF")],
                         ids=["not-image", "too-large", "too-wide", "unsupported-format"])
def test_rejects_invalid_images(raw):
    with pytest.raises(ReservationDomainError) as invalid:
        floor_plans.validate_image(raw)
    assert invalid.value.code == "plano_invalido"


def test_geometry_rejects_non_finite_coordinates():
    with pytest.raises(ValidationError):
        PlanoGuardar(version=0, ancho=1600, alto=1000, posiciones=[{"pk": 1, "x": float("inf"), "y": 0}])


@pytest.mark.parametrize("size", [
    {"fondo_ancho": 500}, {"fondo_alto": 400}, {"fondo_ancho": None},
    {"fondo_ancho": 500, "fondo_alto": None}, {"fondo_ancho": 0, "fondo_alto": 100},
    {"fondo_ancho": float("inf"), "fondo_alto": 100}, {"fondo_ancho": 100, "fondo_alto": float("nan")},
])
def test_background_size_rejects_invalid_pairs(size):
    with pytest.raises(ValidationError):
        PlanoGuardar(version=0, ancho=1600, alto=1000, posiciones=[], **size)


@pytest.fixture
def plan_client(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(Config, "RESTAURANT_ASSETS_DIR", str(tmp_path))
    client = TestClient(app)
    login = client.post("/api/v1/auth/login", json={"username": "alchiburger", "password": "alchiburger", "client_type": "web"})
    assert login.status_code == 200, login.text
    client.headers.update({"Authorization": f"Bearer {login.json()['access_token']}"})
    return client


def input_for(plan, **changes):
    values = {key: plan[key] for key in ("version", "ancho", "alto", "posiciones")}
    return {**values, "quitar_fondo": False, **changes}


def put(client, payload, image=None, location="1"):
    return client.put(f"/api/v1/ubicaciones/{location}/plano", data={"datos": json.dumps(payload)},
                      files={"imagen": ("deliberately-wrong-extension.txt", image, "text/plain")} if image is not None else None)


def test_batch_save_is_shared_and_preserves_availability_contract(plan_client):
    plan = plan_client.get("/api/v1/ubicaciones/1/plano").json()
    assert len(plan["posiciones"]) == 10
    positions = [{**position, "x": 420, "y": 550} if position["pk"] == 1 else position for position in plan["posiciones"]]
    saved = put(plan_client, input_for(plan, posiciones=positions))
    assert saved.status_code == 200, saved.text
    assert saved.json()["version"] == plan["version"] + 1
    assert saved.json()["alto"] == plan["alto"]
    assert plan_client.get("/api/v1/ubicaciones/1/plano").json() == saved.json()
    tables = plan_client.get("/api/v1/mesas").json()
    assert "plano_x" not in tables[0]
    assert put(plan_client, input_for(plan)).status_code == 409


def test_background_lifecycle_is_private_and_validated(plan_client, tmp_path):
    path = "/api/v1/ubicaciones/1/plano"
    original = plan_client.get(path).json()
    invalid = put(plan_client, input_for(original), b"not an image")
    assert invalid.status_code == 400
    assert plan_client.get(path).json() == original
    saved = put(plan_client, input_for(original), picture()).json()
    assert saved["tiene_fondo"]
    first_files = list(tmp_path.rglob("*.png"))
    assert len(first_files) == 1
    background = plan_client.get(path + "/fondo")
    assert background.content == picture()
    assert background.headers["content-type"] == "image/png"
    assert background.headers["cache-control"] == "private, no-store"
    assert plan_client.get(path + f"/fondo?version={saved['version']}").status_code == 200
    assert plan_client.get(path + f"/fondo?version={original['version']}").status_code == 409
    assert plan_client.get("/api/v1/ubicaciones/2/plano/fondo").status_code == 404
    assert TestClient(app).get(path + "/fondo").status_code == 401
    replacement = put(plan_client, input_for(saved), picture("JPEG", (100, 200))).json()
    assert not first_files[0].exists()
    assert len(list(tmp_path.rglob("*.jpg"))) == 1
    removed = put(plan_client, input_for(replacement, quitar_fondo=True)).json()
    assert removed["posiciones"] == saved["posiciones"]
    assert not removed["tiene_fondo"]
    assert not list(tmp_path.rglob("*.jpg"))
    assert plan_client.get(path + "/fondo").status_code == 404


def test_background_size_is_shared_atomic_and_preserved_by_legacy_clients(plan_client, tmp_path):
    path = "/api/v1/ubicaciones/1/plano"
    original = plan_client.get(path).json()
    assert original["fondo_ancho"] is original["fondo_alto"] is None
    assert put(plan_client, input_for(original, fondo_ancho=600, fondo_alto=400)).status_code == 400
    response = put(plan_client, input_for(original, fondo_ancho=700.5, fondo_alto=450), picture())
    assert response.status_code == 200, response.text
    saved = response.json()
    assert (saved["fondo_ancho"], saved["fondo_alto"]) == (700.5, 450)
    assert plan_client.get(path).json() == saved
    files = list(tmp_path.rglob("*.png"))
    resized = put(plan_client, input_for(saved, fondo_ancho=900, fondo_alto=500, fondo_x=-200, fondo_y=350)).json()
    assert (resized["fondo_x"], resized["fondo_y"]) == (-200, 350)
    assert list(tmp_path.rglob("*.png")) == files
    enlarged = put(plan_client, input_for(resized, fondo_ancho=2000, fondo_alto=1200))
    assert enlarged.status_code == 200, enlarged.text
    resized = enlarged.json()
    assert plan_client.get(path).json()["fondo_ancho"] == 2000
    assert resized["posiciones"] == saved["posiciones"]
    assert put(plan_client, input_for(saved, fondo_ancho=600, fondo_alto=300)).status_code == 409
    assert put(plan_client, input_for(resized, fondo_ancho=10001, fondo_alto=300)).status_code == 400
    assert plan_client.get(path).json() == resized
    legacy = put(plan_client, input_for(resized)).json()
    assert (legacy["fondo_x"], legacy["fondo_y"]) == (-200, 350)
    assert (legacy["fondo_ancho"], legacy["fondo_alto"]) == (2000, 1200)
    reset = put(plan_client, input_for(legacy, fondo_ancho=None, fondo_alto=None)).json()
    assert reset["fondo_ancho"] is reset["fondo_alto"] is None
    sized = put(plan_client, input_for(reset, fondo_ancho=800, fondo_alto=300)).json()
    removed = put(plan_client, input_for(sized, quitar_fondo=True)).json()
    assert not removed["tiene_fondo"]
    assert (removed["fondo_x"], removed["fondo_y"]) == (0, 0)
    assert removed["fondo_ancho"] is removed["fondo_alto"] is None


def test_invalid_geometry_and_cross_zone_ids_cannot_write(plan_client):
    plan = plan_client.get("/api/v1/ubicaciones/1/plano").json()
    for positions in (
        [{**p, "x": 1600} for p in plan["posiciones"]],
        plan["posiciones"][:-1],
        plan["posiciones"] + [plan["posiciones"][0]],
        [{**p, "pk": 11} if p["pk"] == 1 else p for p in plan["posiciones"]],
    ):
        assert put(plan_client, input_for(plan, posiciones=positions)).status_code == 400
    assert plan_client.get("/api/v1/ubicaciones/1/plano").json() == plan
    assert plan_client.get("/api/v1/ubicaciones/unknown/plano").status_code == 404


def test_inventory_changes_invalidate_drafts_and_preserve_renumbered_position(plan_client):
    plan = plan_client.get("/api/v1/ubicaciones/1/plano").json()
    positions = [{**p, "x": 800, "y": 700} if p["pk"] == 1 else p for p in plan["posiciones"]]
    saved = put(plan_client, input_for(plan, posiciones=positions)).json()
    renamed = plan_client.patch("/api/v1/mesas/por-pk/1", json={"id": 30, "capacidad": 4, "ubicacion_id": "1"})
    assert renamed.status_code == 200, renamed.text
    next_plan = plan_client.get("/api/v1/ubicaciones/1/plano").json()
    position = next(p for p in next_plan["posiciones"] if p["pk"] == 1)
    assert (position["x"], position["y"]) == (800, 700)
    assert put(plan_client, input_for(saved)).status_code == 409
    assert plan_client.patch("/api/v1/mesas/por-pk/1", json={"id": 30, "capacidad": 4, "ubicacion_id": "2"}).status_code == 200
    other = plan_client.get("/api/v1/ubicaciones/2/plano").json()
    relocated = next(p for p in other["posiciones"] if p["pk"] == 1)
    assert (relocated["x"], relocated["y"]) != (800, 700)
    before_add = plan_client.get("/api/v1/ubicaciones/1/plano").json()
    created = plan_client.post("/api/v1/mesas", json={"id": 31, "capacidad": 2, "ubicacion_id": "1"})
    assert created.status_code == 201
    assert put(plan_client, input_for(before_add)).status_code == 409
    added = plan_client.get("/api/v1/ubicaciones/1/plano").json()
    assert all(p in added["posiciones"] for p in before_add["posiciones"])
    assert plan_client.delete(f"/api/v1/mesas/por-pk/{created.json()['pk']}").status_code == 204
    assert all(p["pk"] != created.json()["pk"] for p in plan_client.get("/api/v1/ubicaciones/1/plano").json()["posiciones"])


def test_administrative_sql_invalidates_open_plan(plan_client, db_session):
    plan = plan_client.get("/api/v1/ubicaciones/1/plano").json()
    db_session.execute(text("UPDATE mesas SET capacidad = capacidad + 1 WHERE restaurant_id = :tenant AND id = 1"), {"tenant": Config.RESTAURANT_ID})
    db_session.commit()
    assert put(plan_client, input_for(plan)).status_code == 409


def test_two_editors_cannot_silently_overwrite(plan_client):
    plan = plan_client.get("/api/v1/ubicaciones/1/plano").json()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: put(plan_client, input_for(plan)).status_code, range(2)))
    assert sorted(results) == [200, 409]


def test_failed_commit_cleans_new_image_and_preserves_old_plan(plan_client, monkeypatch, tmp_path):
    saved = put(plan_client, input_for(plan_client.get("/api/v1/ubicaciones/1/plano").json()), picture()).json()
    old_files = list(tmp_path.rglob("*.png"))
    real_session = floor_plans.get_db_session

    @contextmanager
    def fail_commit():
        with real_session() as session:
            yield session
            raise RuntimeError("simulated commit failure")

    with monkeypatch.context() as patch:
        patch.setattr(floor_plans, "get_db_session", fail_commit)
        with pytest.raises(RuntimeError):
            floor_plans.save_plan("1", PlanoGuardar(**input_for(saved, fondo_ancho=700, fondo_alto=400)), picture("JPEG"))
    assert not list(tmp_path.rglob("*.jpg"))
    assert old_files[0].exists()
    assert plan_client.get("/api/v1/ubicaciones/1/plano").json() == saved


def test_other_tenant_location_is_inaccessible(plan_client, db_session):
    # Core SQL deliberately creates a second tenant, beyond ORM tenant guards.
    from uuid import uuid4
    tenant = "floor-test-" + uuid4().hex
    db_session.execute(text("INSERT INTO restaurantes SELECT (jsonb_populate_record(NULL::restaurantes, to_jsonb(r) || jsonb_build_object('id', CAST(:tenant AS text)))).* FROM restaurantes r WHERE id = :current"), {"tenant": tenant, "current": Config.RESTAURANT_ID})
    db_session.execute(text("INSERT INTO ubicaciones (restaurant_id, id, nombre) VALUES (:tenant, 'private-floor', 'Private floor')"), {"tenant": tenant})
    db_session.commit()
    assert plan_client.get("/api/v1/ubicaciones/private-floor/plano").status_code == 404
    assert plan_client.get("/api/v1/ubicaciones/private-floor/plano/fondo").status_code == 404
    assert put(plan_client, input_for(plan_client.get("/api/v1/ubicaciones/1/plano").json()), location="private-floor").status_code == 404


def test_rotation_custom_chairs_legacy_save_and_reset(plan_client, db_session):
    from alchify.restaurant.floor_geometry import default_chairs
    db_session.execute(text("UPDATE mesas SET capacidad=5 WHERE pk=1"))
    db_session.commit()
    plan = plan_client.get("/api/v1/ubicaciones/1/plano").json()
    first = next(p for p in plan["posiciones"] if p["pk"] == 1)
    assert first["rotacion"] == 0
    assert first["sillas"] == default_chairs(5)
    custom = [{**chair, "x": -30, "y": 46} if chair["id"] == 1 else chair for chair in first["sillas"]]
    positions = [{**p, "x": 400, "y": 400, "rotacion": 405, "sillas": custom} if p["pk"] == 1 else p for p in plan["posiciones"]]
    response = put(plan_client, input_for(plan, posiciones=positions))
    assert response.status_code == 200, response.text
    saved = response.json()
    rotated = next(p for p in saved["posiciones"] if p["pk"] == 1)
    assert rotated["rotacion"] == 45
    assert rotated["sillas"] == custom
    assert plan_client.get("/api/v1/ubicaciones/1/plano").json() == saved
    legacy = [{key: p[key] for key in ("pk", "x", "y")} for p in saved["posiciones"]]
    saved_legacy = put(plan_client, input_for(saved, posiciones=legacy)).json()
    assert next(p for p in saved_legacy["posiciones"] if p["pk"] == 1) == rotated
    reset_response = put(plan_client, input_for(saved_legacy, posiciones=[
        {**p, "sillas": None} if p["pk"] == 1 else p for p in saved_legacy["posiciones"]
    ]))
    assert reset_response.status_code == 200, reset_response.text
    reset = reset_response.json()
    assert next(p for p in reset["posiciones"] if p["pk"] == 1)["sillas"] == default_chairs(5)
    assert db_session.execute(text("SELECT plano_sillas FROM mesas WHERE pk=1")).scalar() is None


def test_custom_chair_validation_is_atomic(plan_client):
    plan = plan_client.get("/api/v1/ubicaciones/1/plano").json()
    first = plan["posiciones"][0]
    chairs = first["sillas"]
    invalid = [
        {"rotacion": float("inf")}, {"sillas": chairs[:-1]},
        {"sillas": [chairs[0], chairs[0], *chairs[2:]]},
        {"sillas": [{**chairs[0], "x": 30, "y": 30}, *chairs[1:]]},
        {"sillas": [{**chairs[0], "x": -10000}, *chairs[1:]]},
        {"sillas": [{**chairs[0], "y": float("nan")}, *chairs[1:]]},
        {"x": 0, "y": 0, "rotacion": 45},
    ]
    for changes in invalid:
        result = put(plan_client, input_for(plan, posiciones=[{**first, **changes}, *plan["posiciones"][1:]]))
        assert result.status_code == 400, result.text
        assert plan_client.get("/api/v1/ubicaciones/1/plano").json() == plan


def test_inventory_sql_resets_chairs_but_keeps_renumbered_geometry(plan_client, db_session):
    plan = plan_client.get("/api/v1/ubicaciones/1/plano").json()
    first = plan["posiciones"][0]
    chairs = [{**p, "x": -25, "y": 40} if p["id"] == 1 else p for p in first["sillas"]]
    saved = put(plan_client, input_for(plan, posiciones=[
        {**first, "x": 400, "y": 400, "rotacion": 90, "sillas": chairs}, *plan["posiciones"][1:]
    ])).json()
    db_session.execute(text("UPDATE mesas SET id=30 WHERE pk=1"))
    db_session.commit()
    renamed = next(p for p in plan_client.get("/api/v1/ubicaciones/1/plano").json()["posiciones"] if p["pk"] == 1)
    assert (renamed["x"], renamed["y"], renamed["rotacion"], renamed["sillas"]) == (400, 400, 90, chairs)
    assert put(plan_client, input_for(saved)).status_code == 409
    db_session.execute(text("UPDATE mesas SET capacidad=5 WHERE pk=1"))
    db_session.commit()
    grown = next(p for p in plan_client.get("/api/v1/ubicaciones/1/plano").json()["posiciones"] if p["pk"] == 1)
    assert grown["rotacion"] == 90 and len(grown["sillas"]) == 5
    assert db_session.execute(text("SELECT plano_sillas FROM mesas WHERE pk=1")).scalar() is None
    db_session.execute(text("UPDATE mesas SET ubicacion_id='2' WHERE pk=1"))
    db_session.commit()
    relocated = next(p for p in plan_client.get("/api/v1/ubicaciones/2/plano").json()["posiciones"] if p["pk"] == 1)
    assert relocated["rotacion"] == 0
    assert (relocated["x"], relocated["y"]) != (400, 400)


def test_occupied_seats_fill_in_display_order_and_manual_occupancy_is_full(plan_client, db_session):
    from datetime import datetime, timedelta, timezone
    from alchify.database.repository import PostgresRepository
    repository = PostgresRepository()
    start = datetime.now(timezone.utc) - timedelta(minutes=1)
    group = repository.crear_reserva_confirmada(
        start, 6, "Grupo", "600123456", "1", modo_asignacion="manual", mesa_pks=[2, 1], origen="aplicacion",
    )
    assert group["ok"]
    db_session.execute(text("UPDATE mesas SET capacidad=5 WHERE pk=3"))
    db_session.commit()
    assert repository.crear_reserva_confirmada(
        start, 3, "Tres", "600123457", "1", modo_asignacion="manual", mesa_pks=[3], origen="aplicacion",
    )["ok"]
    manual = plan_client.post("/api/v1/reservas/ocupacion", json={"ubicacion_id": "1", "mesa_pks": [4]})
    assert manual.status_code == 201, manual.text
    by_pk = {table["pk"]: table for table in plan_client.get("/api/v1/disponibilidad/mesas/ahora", params={"ubicacion_id": "1"}).json()["mesas"]}
    assert [by_pk[pk]["sillas_ocupadas"] for pk in (1, 2, 3, 4, 5)] == [4, 2, 3, 4, 0]
    assert not by_pk[3]["disponible"]  # Empty seats do not make a table bookable.
    assert plan_client.post(f"/api/v1/reservas/{manual.json()['id']}/finalizacion").status_code == 200
    tables = plan_client.get("/api/v1/disponibilidad/mesas/ahora", params={"ubicacion_id": "1"}).json()["mesas"]
    assert next(table for table in tables if table["pk"] == 4)["sillas_ocupadas"] == 0


def test_later_conflicts_do_not_color_current_seats(plan_client):
    from datetime import datetime, timedelta, timezone
    from alchify.database.repository import PostgresRepository
    repository = PostgresRepository()
    now = datetime.now(timezone.utc)
    assert repository.crear_reserva_confirmada(
        now + timedelta(minutes=30), 3, "Después", "600123458", "1",
        modo_asignacion="manual", mesa_pks=[1], origen="aplicacion",
    )["ok"]
    tables = repository.consultar_disponibilidad_mesas(now, now + timedelta(hours=1), ubicacion_id="1")
    first = next(table for table in tables if table["pk"] == 1)
    assert not first["disponible"] and first["conflicto"]
    assert not first["ocupada_en_hora_consultada"] and first["sillas_ocupadas"] == 0
