import httpx

from alchify_realtime_test.api_client import RestaurantApiClient
from alchify_realtime_test.models import RestaurantProfile


def test_sync_uses_only_configuration_gets():
    requests = []

    def handler(request: httpx.Request):
        requests.append((request.method, request.url.path))
        if request.url.path.endswith("/auth/login"):
            return httpx.Response(200, json={"access_token": "secret", "refresh_token": "also-secret"})
        if request.url.path.endswith("/horario"):
            return httpx.Response(200, json={
                "timezone": "Europe/Madrid",
                "periods": [{"weekday": 2, "period_type": "kitchen", "start_time": "13:00", "end_time": "16:00"}],
                "exceptions": [],
            })
        if request.url.path.endswith("/ubicaciones"):
            return httpx.Response(200, json=[{"id": "1", "nombre": "Comedor", "mesas": []}])
        if request.url.path.endswith("/mesas"):
            return httpx.Response(200, json=[{"id": 1, "ubicacion_id": "1", "capacidad": 4, "activa": True}])
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    factory = lambda **kwargs: httpx.Client(transport=transport, **kwargs)
    profile = RestaurantProfile(name="Prueba", restaurant_id="prueba", api_url="https://example.test", assets_dir="assets")
    snapshot = RestaurantApiClient(profile, client_factory=factory).fetch_snapshot("user", "password")
    assert snapshot.tables[0].capacidad == 4
    assert requests == [
        ("POST", "/api/v1/auth/login"),
        ("GET", "/api/v1/horario"),
        ("GET", "/api/v1/ubicaciones"),
        ("GET", "/api/v1/mesas"),
    ]
    assert not any("reservas" in path for _, path in requests)

