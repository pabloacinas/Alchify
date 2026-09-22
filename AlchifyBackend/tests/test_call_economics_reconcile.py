from __future__ import annotations

from contextlib import nullcontext
from datetime import date
from decimal import Decimal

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
