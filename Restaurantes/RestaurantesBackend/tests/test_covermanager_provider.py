import httpx
import pytest

from alchify.reservations.providers.contract import AvailabilityQuery, OperationContext, ProviderError, ReservationReference
from alchify.reservations.providers.covermanager import CoverManagerHttpTransport, CoverManagerMockTransport, CoverManagerProvider
from alchify.reservations.service import ServicioReservasReal
from alchify.config import Config


def _provider():
    transport = CoverManagerMockTransport("pytest-covermanager")
    transport._stores["pytest-covermanager"].clear()
    return CoverManagerProvider("pytest-covermanager", transport), transport


def _context():
    return OperationContext("restaurant-test", "whatsapp", operation_key="turn-1")


def test_covermanager_mock_covers_availability_and_full_lifecycle():
    provider, _transport = _provider()
    assert provider.check_availability(AvailabilityQuery("2030-05-04", "21:00", 2), _context())["available"] is True

    created = provider.create_reservation({
        "fecha": "2030-05-04", "hora": "21:00", "personas": 2,
        "nombre": "Ana", "telefono": "+34 600 111 222", "ubicacion_id": None,
    }, _context())
    reference = ReservationReference("covermanager", created["external_id"], created["codigo_confirmacion"])

    found = provider.search_reservations({"telefono": "600111222"}, _context())
    assert found["complete"] is True
    assert [item["external_id"] for item in found["items"]] == [created["external_id"]]

    current = provider.get_reservation(reference, _context())
    updated = provider.update_reservation(reference, {
        "fecha": "2030-05-05", "hora": "22:00", "personas": 3,
        "version_esperada": current["actualizado_en"],
    }, _context())
    assert updated["codigo_confirmacion"] == created["codigo_confirmacion"]
    assert provider.get_reservation(reference, _context())["personas"] == 3

    assert provider.cancel_reservation(reference, _context())["status"] == "cancelada"
    assert provider.get_reservation(reference, _context())["estado"] == "cancelada"


def test_covermanager_search_includes_reservations_created_outside_alchify():
    provider, transport = _provider()
    transport.seed({
        "id_reserv": "ExternalCaseSensitive-7", "codigo": "GuestRef-7",
        "date": "2030-06-01", "time": "20:30", "pax": 4,
        "first_name": "Lucía", "phone": "699123123", "status": 1,
    })

    items = provider.search_reservations({"telefono": "699123123"}, _context())["items"]
    assert items[0]["external_id"] == "ExternalCaseSensitive-7"
    assert items[0]["codigo_confirmacion"] == "GuestRef-7"


def test_integrated_facade_covers_five_operations_without_local_reservations(monkeypatch):
    provider, _transport = _provider()
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    monkeypatch.setattr(Config, "DATABASE_URL", "")
    service = ServicioReservasReal(repository=object(), provider=provider)

    assert service.consultar_disponibilidad_reservas(
        "2030-07-01", "21:00", 2, origen="whatsapp"
    )["available"] is True
    created = service.crear_reserva_confirmada(
        "2030-07-01", "21:00", 2, "Elena", "600333444", None,
        origen="whatsapp", operation_key="proposal-create",
    )
    external_id = created["external_id"]
    assert service.obtener_reservas_activas_por_telefono("600333444")[0]["id"] == external_id

    current = service.obtener_reserva_por_codigo(created["codigo_confirmacion"])
    updated = service.modificar_reserva_confirmada(
        external_id, "2030-07-02", "22:00", 3, None,
        origen="whatsapp", version_esperada=current["actualizado_en"],
        operation_key="proposal-update",
    )
    assert updated["ok"] is True
    assert service.cancelar_reserva(
        external_id, origen="whatsapp", operation_key="proposal-cancel"
    ) == "cancelada"


def test_advanced_availability_requires_restaurant_action():
    class AdvancedPolicyTransport:
        def post(self, path, payload, *, write=False):
            return {
                "resp": 1,
                "availability": {
                    "people": {"2": {"21:00": {
                        "availability": True,
                        "type": "cancellation_policy_reserve",
                        "confirm": 1,
                    }}},
                },
            }

        def get(self, path):
            return {"resp": 0}

        def close(self):
            return None

    provider = CoverManagerProvider("restaurant", AdvancedPolicyTransport())
    result = provider.check_availability(
        AvailabilityQuery("2030-05-04", "21:00", 2), _context()
    )
    assert result["available"] is False
    assert result["status"] == "requires_action"


def test_http_transport_redacts_credentials_and_classifies_failures():
    transport = CoverManagerHttpTransport("secret/value", base_url="https://cover.test")
    transport._client.close()

    def forbidden(request):
        assert "secret%2Fvalue" in str(request.url)
        return httpx.Response(403, request=request, json={"resp": 0})

    transport._client = httpx.Client(
        base_url="https://cover.test", transport=httpx.MockTransport(forbidden)
    )
    with pytest.raises(ProviderError) as captured:
        transport.get("/api/restaurant/get_reserv/{apikey}/opaque")
    assert captured.value.code == "proveedor_no_autorizado"
    assert "secret/value" not in str(captured.value)

    def timeout(request):
        raise httpx.ReadTimeout("timeout", request=request)

    transport._client.close()
    transport._client = httpx.Client(
        base_url="https://cover.test", transport=httpx.MockTransport(timeout)
    )
    with pytest.raises(ProviderError) as read_error:
        transport.post("/read", {})
    assert read_error.value.uncertain is False
    with pytest.raises(ProviderError) as write_error:
        transport.post("/write", {}, write=True)
    assert write_error.value.uncertain is True


def test_integrated_search_failure_is_not_reported_as_no_reservations(monkeypatch):
    provider, _transport = _provider()
    monkeypatch.setattr(Config, "ALCHIFY_MODE", "integrated")
    service = ServicioReservasReal(repository=object(), provider=provider)

    def unavailable(_query, _context):
        raise ProviderError("proveedor_no_disponible", "No se puede consultar ahora.")

    monkeypatch.setattr(provider, "search_reservations", unavailable)
    with pytest.raises(ProviderError, match="No se puede consultar ahora"):
        service.obtener_reservas_activas_por_telefono("600111222")


@pytest.mark.parametrize("response, uncertain", [({}, True), ({"resp": "unknown"}, True), ({"resp": 0}, False)])
def test_covermanager_write_distinguishes_rejection_from_missing_confirmation(response, uncertain):
    with pytest.raises(ProviderError) as error:
        CoverManagerProvider._require_success(response, write=True)
    assert error.value.uncertain is uncertain
