from __future__ import annotations

from contextlib import nullcontext
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from alchify.config import Config
from alchify.economics import reconcile


class _Response:
    def __init__(self, payload: str):
        self.payload = payload.encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class _Session:
    def execute(self, *_args, **_kwargs):
        return None


def test_ecb_usd_reference_is_inverted_for_usd_to_eur(monkeypatch):
    csv = (
        "CURRENCY,CURRENCY_DENOM,TIME_PERIOD,OBS_VALUE\n"
        "USD,EUR,2026-09-16,1.1537\n"
    )
    monkeypatch.setattr(reconcile.urllib.request, "urlopen", lambda *_args, **_kwargs: _Response(csv))
    monkeypatch.setattr(reconcile, "get_db_session", lambda: nullcontext(_Session()))

    rate = reconcile.refresh_fx_rate(date(2026, 9, 16))

    assert rate is not None
    assert abs(rate - (Decimal("1") / Decimal("1.1537"))) < Decimal("0.000000000001")


class _PricingContext:
    def __init__(self, result):
        self.result = result

    def fetch(self):
        return self.result


class _PricingNumbers:
    def __init__(self, result):
        self.result = result
        self.destination = None

    def get(self, destination):
        self.destination = destination
        return _PricingContext(self.result)


class _PricingClient:
    def __init__(self, result):
        self.pricing = type("Pricing", (), {
            "v2": type("V2", (), {
                "voice": type("Voice", (), {
                    "numbers": _PricingNumbers(result),
                })(),
            })(),
        })()


def test_twilio_pricing_fallback_calculates_inbound_billed_minutes():
    pricing = type("PricingResult", (), {
        "inbound_call_price": {"current_price": "0.010"},
        "outbound_call_prices": [],
        "price_unit": "USD",
    })()
    client = _PricingClient(pricing)
    call = type("Call", (), {
        "duration": "61",
        "to": "+34984170593",
        "direction": "inbound",
    })()

    amount, rate, currency = reconcile._twilio_voice_pricing_amount(client, call)

    assert amount == Decimal("0.020")
    assert rate == Decimal("0.010")
    assert currency == "USD"
    assert client.pricing.v2.voice.numbers.destination == "+34984170593"


def test_twilio_pricing_fallback_uses_universal_outbound_rate():
    pricing = type("PricingResult", (), {
        "inbound_call_price": None,
        "outbound_call_prices": [
            {"current_price": "0.030", "origination_prefixes": ["+1"]},
            {"current_price": "0.0178", "origination_prefixes": ["ALL"]},
        ],
        "price_unit": "USD",
    })()
    client = _PricingClient(pricing)
    call = type("Call", (), {
        "duration": "20",
        "to": "+34684633443",
        "direction": "outbound-api",
    })()

    amount, rate, currency = reconcile._twilio_voice_pricing_amount(client, call)

    assert amount == Decimal("0.0178")
    assert rate == Decimal("0.0178")
    assert currency == "USD"


def test_twilio_voice_client_targets_configured_processing_region(monkeypatch):
    monkeypatch.setattr(Config, "TWILIO_ACCOUNT_SID", "AC" + "1" * 32)
    monkeypatch.setattr(Config, "TWILIO_AUTH_TOKEN", "global-token")
    monkeypatch.setattr(Config, "TWILIO_VOICE_ACCOUNT_SID", "AC" + "2" * 32)
    monkeypatch.setattr(Config, "TWILIO_VOICE_REGION", "ie1")
    monkeypatch.setattr(Config, "TWILIO_VOICE_EDGE", "dublin")
    monkeypatch.setattr(Config, "TWILIO_VOICE_API_KEY_SID", "SK" + "3" * 32)
    monkeypatch.setattr(Config, "TWILIO_VOICE_API_KEY_SECRET", "regional-secret")

    client = reconcile._twilio_voice_client()

    assert client is not None
    assert client.region == "ie1"
    assert client.edge == "dublin"
    assert client.account_sid == "AC" + "2" * 32
    assert client.username == "SK" + "3" * 32


def test_voice_clients_keep_us1_as_historical_fallback(monkeypatch):
    monkeypatch.setattr(Config, "TWILIO_ACCOUNT_SID", "AC" + "1" * 32)
    monkeypatch.setattr(Config, "TWILIO_AUTH_TOKEN", "global-token")
    monkeypatch.setattr(Config, "TWILIO_VOICE_ACCOUNT_SID", "AC" + "2" * 32)
    monkeypatch.setattr(Config, "TWILIO_VOICE_REGION", "ie1")
    monkeypatch.setattr(Config, "TWILIO_VOICE_EDGE", "dublin")
    monkeypatch.setattr(Config, "TWILIO_VOICE_API_KEY_SID", "SK" + "3" * 32)
    monkeypatch.setattr(Config, "TWILIO_VOICE_API_KEY_SECRET", "regional-secret")

    clients = reconcile._voice_clients()

    assert [region for region, _client in clients] == ["ie1", "us1"]
    assert clients[0][1].region == "ie1"
    assert clients[1][1].region is None


def test_fetch_call_falls_back_from_ie1_to_us1_on_404(monkeypatch):
    class _NotFound(Exception):
        status = 404

    class _CallContext:
        def __init__(self, result=None, error=None):
            self.result = result
            self.error = error

        def fetch(self):
            if self.error:
                raise self.error
            return self.result

    class _Calls:
        def __init__(self, result=None, error=None):
            self.result = result
            self.error = error

        def __call__(self, _sid):
            return _CallContext(self.result, self.error)

    ie1 = SimpleNamespace(calls=_Calls(error=_NotFound()))
    us1_resource = SimpleNamespace(sid="CA" + "7" * 32)
    us1 = SimpleNamespace(calls=_Calls(result=us1_resource))
    monkeypatch.setattr(reconcile, "_voice_clients", lambda **_kwargs: [("ie1", ie1), ("us1", us1)])

    region, client, resource = reconcile._fetch_call("CA" + "7" * 32)

    assert region == "us1"
    assert client is us1
    assert resource is us1_resource


def test_provider_price_upgrades_existing_provisional_component(monkeypatch):
    existing = SimpleNamespace(
        accuracy="usage_calculated",
        quantity=None,
        quantity_unit=None,
        unit_rate=Decimal("0.01"),
        native_amount=Decimal("0.01"),
        native_currency="USD",
        reporting_amount=None,
        reporting_currency="EUR",
        pricing_version="twilio-pricing-api-current",
        observed_at=None,
        raw_metadata={},
    )

    class _ExistingResult:
        def scalar_one_or_none(self):
            return existing

    class _ExistingSession:
        def execute(self, *_args, **_kwargs):
            return _ExistingResult()

    monkeypatch.setattr(reconcile, "_fx", lambda *_args, **_kwargs: Decimal("0.85"))
    call = SimpleNamespace(
        price="-0.0123",
        price_unit="USD",
        duration="61",
        end_time=None,
        status="completed",
        date_updated=None,
    )
    summary = SimpleNamespace(restaurant_id="alchi-burger", call_id=7)

    state = reconcile._add_twilio_component(
        _ExistingSession(),
        summary=summary,
        sid="CA" + "4" * 32,
        call_resource=call,
        region="ie1",
    )

    assert state == "actual"
    assert existing.accuracy == "provider_actual"
    assert existing.native_amount == Decimal("0.0123")
    assert existing.reporting_amount == Decimal("0.0123") * Decimal("0.85")
    assert existing.pricing_version == "twilio-resource-price"
    assert existing.raw_metadata["twilio_region"] == "ie1"
