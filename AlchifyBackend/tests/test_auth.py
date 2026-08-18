"""Pruebas de autenticación y rotación de sesiones."""

from fastapi.testclient import TestClient

from alchify.telephony.server import app


def test_login_refresh_logout_y_proteccion(db_session):
    client = TestClient(app)

    assert client.get("/api/v1/reservas").status_code == 401

    invalid = client.post(
        "/api/v1/auth/login",
        json={"username": "alchiburger", "password": "incorrecta", "client_type": "web"},
    )
    assert invalid.status_code == 401
    assert invalid.json()["code"] == "credenciales_invalidas"

    login = client.post(
        "/api/v1/auth/login",
        json={"username": "alchiburger", "password": "alchiburger", "client_type": "web"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    assert login.json()["refresh_token"] is None
    assert "alchify_refresh" in client.cookies

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "alchiburger"

    refresh = client.post("/api/v1/auth/refresh", json={"client_type": "web"})
    assert refresh.status_code == 200, refresh.text
    assert refresh.json()["access_token"] != token

    logout = client.post("/api/v1/auth/logout", json={"client_type": "web"})
    assert logout.status_code == 204


def test_login_nativo_devuelve_refresh_token(db_session):
    client = TestClient(app)
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "alchiburger", "password": "alchiburger", "client_type": "native"},
    )
    assert response.status_code == 200
    assert response.json()["refresh_token"]
