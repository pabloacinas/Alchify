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
    assert {"pk": 1, "x": 800, "y": 700} in next_plan["posiciones"]
    assert put(plan_client, input_for(saved)).status_code == 409
    assert plan_client.patch("/api/v1/mesas/por-pk/1", json={"id": 30, "capacidad": 4, "ubicacion_id": "2"}).status_code == 200
    other = plan_client.get("/api/v1/ubicaciones/2/plano").json()
    assert next(p for p in other["posiciones"] if p["pk"] == 1) != {"pk": 1, "x": 800, "y": 700}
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
            floor_plans.save_plan("1", PlanoGuardar(**input_for(saved)), picture("JPEG"))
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
