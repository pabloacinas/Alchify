"""Reconciliación eventual de precios Twilio y de costes derivados."""

from __future__ import annotations

import logging
import csv
import io
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_CEILING

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from alchify_clinics.config import Config
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import (
    CallCostComponent,
    CallEconomics,
    FxRate,
    Llamada,
    MessageDelivery,
    NotificationEvent,
)
from .service import EconomicsService, REPORTING_CURRENCY, _fx, economic_diagnostic


logger = logging.getLogger(__name__)
RETRY_DELAYS = (60, 300, 900, 3600, 21600, 86400, 172800)


def refresh_fx_rate(
    rate_date, *, base: str = "USD", quote: str = REPORTING_CURRENCY
) -> Decimal | None:
    """Obtiene el cambio ECB del día y lo guarda; nunca se ejecuta en la voz.

    El API puede no tener datos en fines de semana/festivos. En ese caso se
    conserva la última cotización anterior mediante ``_fx``.
    """

    if base == quote:
        return Decimal("1")
    # Se pide una ventana corta: en fines de semana/festivos o cuando el reloj
    # de la aplicación está por delante del último dato publicado, se usa la
    # observación más reciente no posterior a ``rate_date``.
    start_date = rate_date - timedelta(days=7)
    params = urllib.parse.urlencode(
        {
            "startPeriod": start_date.isoformat(),
            "endPeriod": rate_date.isoformat(),
            "format": "csvdata",
        }
    )
    url = f"https://data-api.ecb.europa.eu/service/data/EXR/D.{base}.{quote}.SP00.A?{params}"
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            rows = list(csv.DictReader(io.StringIO(response.read().decode("utf-8"))))
        candidates = [
            row
            for row in rows
            if row.get("OBS_VALUE")
            and row.get("TIME_PERIOD")
            and row.get("TIME_PERIOD") <= rate_date.isoformat()
        ]
        latest = max(
            candidates, key=lambda row: row.get("TIME_PERIOD", ""), default=None
        )
        value = latest.get("OBS_VALUE") if latest else None
        quoted_per_eur = _decimal(value)
        if quoted_per_eur is None or quoted_per_eur <= 0:
            return None
        # ECB publica sus referencias como unidades de ``base`` por un EUR
        # (por ejemplo, 1 EUR = 1.1537 USD). El ledger necesita exactamente
        # lo contrario: EUR por una unidad de la moneda de origen.
        if latest.get("CURRENCY") != base or latest.get("CURRENCY_DENOM") != quote:
            logger.warning("fx_rate_unexpected_ecb_pair base=%s quote=%s", base, quote)
            return None
        rate = Decimal("1") / quoted_per_eur
        with get_db_session() as session:
            stmt = (
                insert(FxRate.__table__)
                .values(
                    rate_date=rate_date,
                    base_currency=base,
                    quote_currency=quote,
                    rate=rate,
                    source="ecb-exr",
                    source_reference=url,
                )
                .on_conflict_do_update(
                    constraint="uq_fx_rates_day_pair_source",
                    set_={"rate": rate, "source_reference": url},
                )
            )
            session.execute(stmt)
        return rate
    except Exception as error:
        logger.warning(
            "fx_rate_refresh_failed date=%s error=%s", rate_date, type(error).__name__
        )
        return None


def _decimal(value) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def _twilio_default_client(*, target_account_sid: str | None = None):
    if not Config.TWILIO_ACCOUNT_SID or not Config.TWILIO_AUTH_TOKEN:
        return None
    from twilio.rest import Client

    return Client(
        Config.TWILIO_ACCOUNT_SID,
        Config.TWILIO_AUTH_TOKEN,
        account_sid=target_account_sid or Config.TWILIO_ACCOUNT_SID,
    )


def _twilio_voice_client():
    """Cliente de Programmable Voice en la Processing Region configurada."""

    account_sid = Config.TWILIO_VOICE_ACCOUNT_SID or Config.TWILIO_ACCOUNT_SID
    region = (Config.TWILIO_VOICE_REGION or "us1").lower()
    if region in {"", "us1"}:
        return _twilio_default_client(target_account_sid=account_sid)

    if not (
        account_sid
        and Config.TWILIO_VOICE_EDGE
        and Config.TWILIO_VOICE_API_KEY_SID
        and Config.TWILIO_VOICE_API_KEY_SECRET
    ):
        return None

    from twilio.rest import Client

    return Client(
        Config.TWILIO_VOICE_API_KEY_SID,
        Config.TWILIO_VOICE_API_KEY_SECRET,
        account_sid=account_sid,
        region=region,
        edge=Config.TWILIO_VOICE_EDGE,
    )


def _twilio_pricing_client():
    """Pricing permanece separado del cliente regional de Voice."""

    return _twilio_default_client(
        target_account_sid=Config.TWILIO_VOICE_ACCOUNT_SID or Config.TWILIO_ACCOUNT_SID
    )


def _voice_clients(*, override=None):
    if override is not None:
        return [("override", override)]

    primary = _twilio_voice_client()
    if primary is None:
        return []

    region = (Config.TWILIO_VOICE_REGION or "us1").lower()
    clients = [(region, primary)]
    if region not in {"", "us1"}:
        historical = _twilio_default_client(
            target_account_sid=Config.TWILIO_VOICE_ACCOUNT_SID
            or Config.TWILIO_ACCOUNT_SID
        )
        if historical is not None:
            clients.append(("us1", historical))
    return clients


def _fetch_call(call_sid: str, *, override=None):
    """Busca primero en la región configurada y después en US1 histórico."""

    last_not_found = None
    for region, client in _voice_clients(override=override):
        try:
            return region, client, client.calls(call_sid).fetch()
        except Exception as error:
            if getattr(error, "status", None) == 404:
                last_not_found = error
                continue
            raise
    if last_not_found is not None:
        raise last_not_found
    return None, None, None


def _twilio_voice_pricing_amount(
    client, call_resource
) -> tuple[Decimal, Decimal, str] | None:
    """Calcula conectividad con Pricing API cuando Call.price no está poblado.

    Twilio documenta Call.price como eventual. En algunas cuentas el recurso
    permanece sin precio incluso mucho después de terminar la llamada, mientras
    Usage Records sí contienen facturación. Para no convertir ese None en coste
    cero usamos la tarifa account-specific del Pricing API y los minutos
    facturados de la llamada.
    """

    duration = _decimal(getattr(call_resource, "duration", None))
    destination = str(getattr(call_resource, "to", None) or "").strip()
    if duration is None or duration <= 0 or not destination:
        return None

    pricing = client.pricing.v2.voice.numbers.get(destination).fetch()
    direction = str(getattr(call_resource, "direction", "") or "").lower()
    rate = None
    if direction == "inbound":
        inbound = getattr(pricing, "inbound_call_price", None) or {}
        rate = _decimal(
            inbound.get("current_price")
            if isinstance(inbound, dict)
            else getattr(inbound, "current_price", None)
        )
    else:
        outbound = getattr(pricing, "outbound_call_prices", None) or []
        candidates: list[tuple[Decimal, list[str]]] = []
        for item in outbound:
            if isinstance(item, dict):
                current = _decimal(item.get("current_price"))
                prefixes = [
                    str(value) for value in (item.get("origination_prefixes") or [])
                ]
            else:
                current = _decimal(getattr(item, "current_price", None))
                prefixes = [
                    str(value)
                    for value in (getattr(item, "origination_prefixes", None) or [])
                ]
            if current is not None:
                candidates.append((current, prefixes))
        if candidates:
            origin = str(
                getattr(call_resource, "from_", None)
                or getattr(call_resource, "from", None)
                or ""
            ).lstrip("+")
            specific: list[tuple[int, Decimal]] = []
            for value, prefixes in candidates:
                for prefix in prefixes:
                    normalized = prefix.lstrip("+")
                    if normalized != "ALL" and origin.startswith(normalized):
                        specific.append((len(normalized), value))
            if specific:
                rate = max(specific, key=lambda item: item[0])[1]
            else:
                universal = next(
                    (value for value, prefixes in candidates if "ALL" in prefixes), None
                )
                rate = universal if universal is not None else candidates[0][0]

    if rate is None:
        return None
    billed_minutes = (duration / Decimal("60")).to_integral_value(
        rounding=ROUND_CEILING
    )
    currency = str(getattr(pricing, "price_unit", None) or "USD").upper()
    return rate * billed_minutes, rate, currency


def _add_twilio_component(
    session,
    *,
    summary,
    sid: str,
    call_resource,
    component_type: str = "voice",
    pricing_client=None,
    region: str | None = None,
) -> str | None:
    raw_price = _decimal(getattr(call_resource, "price", None))
    pricing_rate = None
    calculated_from_pricing = False
    if raw_price is None:
        if component_type != "voice" or pricing_client is None:
            return None
        try:
            fallback = _twilio_voice_pricing_amount(pricing_client, call_resource)
        except Exception as error:
            logger.warning(
                "twilio_pricing_api_failed call_sid=%s error=%s",
                sid,
                type(error).__name__,
            )
            return None
        if fallback is None:
            return None
        amount, pricing_rate, currency = fallback
        calculated_from_pricing = True
    else:
        currency = str(getattr(call_resource, "price_unit", None) or "USD").upper()
        amount = abs(raw_price)
    observed = getattr(call_resource, "end_time", None) or datetime.now(timezone.utc)
    idem = f"twilio:{component_type}:{sid}"
    fx = _fx(session, observed, currency, REPORTING_CURRENCY)
    accuracy = "usage_calculated" if calculated_from_pricing else "provider_actual"
    metadata = {
        "sid": sid,
        "price_signed": str(raw_price),
        "price_unit": currency,
        "status": str(getattr(call_resource, "status", "") or ""),
        "duration_seconds": str(getattr(call_resource, "duration", "") or ""),
        "date_updated": str(getattr(call_resource, "date_updated", "") or ""),
        "price_source": "pricing_api" if calculated_from_pricing else "call_resource",
        "pricing_rate_per_minute": str(pricing_rate)
        if pricing_rate is not None
        else None,
        "twilio_region": region,
    }
    existing = session.execute(
        select(CallCostComponent).where(
            CallCostComponent.clinic_id == summary.clinic_id,
            CallCostComponent.idempotency_key == idem,
        )
    ).scalar_one_or_none()
    if existing is not None:
        # Un cálculo provisional debe converger al precio real cuando Twilio
        # termine de poblar Call.price.
        if existing.accuracy == "provider_actual":
            return "actual"
        if calculated_from_pricing:
            return "provisional"
        existing.accuracy = accuracy
        existing.quantity = _decimal(getattr(call_resource, "duration", None))
        existing.quantity_unit = "second" if component_type == "voice" else "message"
        existing.unit_rate = pricing_rate
        existing.native_amount = amount
        existing.native_currency = currency
        existing.reporting_amount = amount * fx if fx is not None else None
        existing.reporting_currency = REPORTING_CURRENCY
        existing.pricing_version = "twilio-resource-price"
        existing.observed_at = observed
        existing.raw_metadata = metadata
        return "actual"

    session.add(
        CallCostComponent(
            call_id=summary.call_id,
            clinic_id=summary.clinic_id,
            component_type=component_type,
            provider="twilio",
            service="voice" if component_type == "voice" else "messaging",
            source_reference=sid,
            accuracy=accuracy,
            quantity=_decimal(getattr(call_resource, "duration", None)),
            quantity_unit="second" if component_type == "voice" else "message",
            unit_rate=pricing_rate,
            native_amount=amount,
            native_currency=currency,
            reporting_amount=(amount * fx if fx is not None else None),
            reporting_currency=REPORTING_CURRENCY,
            cost_basis="gross",
            pricing_version="twilio-pricing-api-current"
            if calculated_from_pricing
            else "twilio-resource-price",
            observed_at=observed,
            raw_metadata=metadata,
            idempotency_key=idem,
        )
    )
    return "provisional" if calculated_from_pricing else "actual"


def _hydrate_reporting_amounts(session, summary: CallEconomics) -> bool:
    """Completa EUR para líneas ya guardadas cuando ECB llegó después.

    La voz no espera a una red externa. Por tanto, Vertex/Cloud Run pueden
    haber quedado primero con importe nativo USD y sin EUR; esta fase hace que
    la reconciliación sea convergente en vez de dejar llamadas parciales.
    """

    session.flush()
    missing = False
    rows = (
        session.execute(
            select(CallCostComponent).where(
                CallCostComponent.call_id == summary.call_id,
                CallCostComponent.clinic_id == summary.clinic_id,
                CallCostComponent.native_amount.is_not(None),
                CallCostComponent.reporting_amount.is_(None),
            )
        )
        .scalars()
        .all()
    )
    for row in rows:
        currency = str(row.native_currency or "").upper()
        reporting = str(row.reporting_currency or REPORTING_CURRENCY).upper()
        observed = row.observed_at or row.calculated_at
        fx = _fx(session, observed, currency, reporting)
        if fx is None:
            missing = True
            continue
        row.reporting_amount = Decimal(str(row.native_amount)) * fx
        row.reporting_currency = reporting
    return missing


def _has_missing_reporting_amount(session, summary: CallEconomics) -> bool:
    session.flush()
    return (
        session.execute(
            select(CallCostComponent.id)
            .where(
                CallCostComponent.call_id == summary.call_id,
                CallCostComponent.clinic_id == summary.clinic_id,
                CallCostComponent.native_amount.is_not(None),
                CallCostComponent.reporting_amount.is_(None),
            )
            .limit(1)
        ).scalar_one_or_none()
        is not None
    )


def _reconcile_messages(session, summary, client) -> bool:
    rows = (
        session.execute(
            select(MessageDelivery)
            .join(
                NotificationEvent,
                (NotificationEvent.clinic_id == MessageDelivery.clinic_id)
                & (NotificationEvent.id == MessageDelivery.event_id),
            )
            .where(
                MessageDelivery.clinic_id == summary.clinic_id,
                NotificationEvent.source_call_id == summary.call_id,
                MessageDelivery.provider_sid.is_not(None),
            )
        )
        .scalars()
        .all()
    )
    complete = True
    for delivery in rows:
        try:
            if client is None:
                complete = False
                continue
            message = client.messages(delivery.provider_sid).fetch()
            state = _add_twilio_component(
                session,
                summary=summary,
                sid=delivery.provider_sid,
                call_resource=message,
                component_type="messaging",
            )
            complete = complete and state == "actual"
        except Exception as error:
            complete = False
            logger.warning(
                "twilio_message_reconcile_failed call_id=%s sid=%s error=%s",
                summary.call_id,
                delivery.provider_sid,
                type(error).__name__,
            )
    return complete


TERMINAL_REASONS = frozenset(
    {
        "usage_missing",
        "usage_modality_missing",
        "usage_events_missing",
        "usage_service_missing",
        "duplicate_usage_components",
        "twilio_call_not_found",
        "call_sid_missing",
    }
)


def finish_reconciliation(
    session, summary: CallEconomics, provider_reasons: list[str]
) -> str:
    """Queue recoverable gaps; keep terminal partials explicit and visible."""
    _hydrate_reporting_amounts(session, summary)
    audit = dict(summary.audit_metadata or {})
    reasons = set(audit.get("usage_incomplete_reasons") or []) | set(provider_reasons)
    if _has_missing_reporting_amount(session, summary):
        reasons.add("fx_missing")
    if summary.twilio_duration_seconds is None and not reasons.intersection(
        {"twilio_call_not_found", "call_sid_missing"}
    ):
        reasons.add("twilio_duration_missing")
    audit.update(
        {
            "provider_incomplete_reasons": sorted(set(provider_reasons)),
            "incomplete_reasons": sorted(reasons),
        }
    )
    summary.audit_metadata = audit
    now = datetime.now(timezone.utc)
    summary.calculated_at = now
    actionable = reasons - TERMINAL_REASONS
    # A permanently unavailable Twilio call must not be polled merely because
    # another component lacks a tariff. The repair can still value saved usage.
    terminal_provider = reasons.intersection(
        {"twilio_call_not_found", "call_sid_missing"}
    )
    if reasons:
        summary.reconciled_at = None
        summary.last_error = (
            next(iter(sorted(terminal_provider)), None) or sorted(reasons)[0]
        )
        attempt = min(int(summary.reconciliation_attempts or 0), len(RETRY_DELAYS) - 1)
        summary.next_attempt_at = (
            now + timedelta(seconds=RETRY_DELAYS[attempt])
            if actionable and not terminal_provider
            else None
        )
    else:
        summary.last_error = None
        summary.next_attempt_at = None
        summary.reconciled_at = now
    EconomicsService.recalculate_summary(session, summary)
    if reasons:
        summary.status = "partial"
    economic_diagnostic(
        "call_economics_reconciled",
        clinic_id=summary.clinic_id,
        call_id=summary.call_id,
        status=summary.status,
        reasons=sorted(reasons),
        attempts=summary.reconciliation_attempts,
        next_attempt_at=summary.next_attempt_at,
        total_call_cost=summary.total_call_cost,
        usage_event_count=audit.get("valued_usage_event_count", 0),
    )
    return "final" if summary.status == "final" else "pending"


def reconcile_call(call_id: int, *, client=None) -> str:
    """Reconcilia una llamada y devuelve ``final``, ``pending`` o ``error``."""
    pricing_client = client or _twilio_pricing_client()
    messaging_client = client or _twilio_default_client()
    with get_db_session() as session:
        row = session.execute(
            select(Llamada, CallEconomics)
            .join(
                CallEconomics,
                (CallEconomics.call_id == Llamada.id)
                & (CallEconomics.clinic_id == Llamada.clinic_id),
            )
            .where(Llamada.id == call_id, Llamada.clinic_id == Config.CLINIC_ID)
            .with_for_update(of=CallEconomics)
        ).one_or_none()
        if row is None:
            return "error"

        llamada, summary = row
        EconomicsService.price_saved_usage(
            session, summary, llamada.finalizada_en or llamada.iniciada_en
        )
        if not llamada.call_sid:
            return finish_reconciliation(session, summary, ["call_sid_missing"])
        if not _voice_clients(override=client):
            summary.reconciliation_attempts = (
                int(summary.reconciliation_attempts or 0) + 1
            )
            # Saved Gemini lines must still be reflected in the summary when
            # a provider configuration error prevents the Twilio lookup.
            finish_reconciliation(session, summary, ["twilio_voice_not_configured"])
            summary.status = "error"
            economic_diagnostic(
                "call_economics_reconcile_failed",
                severity="ERROR",
                clinic_id=summary.clinic_id,
                call_id=call_id,
                error_type="twilio_voice_not_configured",
                attempts=summary.reconciliation_attempts,
                next_attempt_at=summary.next_attempt_at,
            )
            return "error"
        try:
            region, voice_client, resource = _fetch_call(
                llamada.call_sid, override=client
            )
            if resource is None or voice_client is None:
                raise RuntimeError("twilio_voice_not_configured")
            observed_date = (
                getattr(resource, "end_time", None)
                or llamada.finalizada_en
                or datetime.now(timezone.utc)
            ).date()
            refresh_fx_rate(observed_date)
            _hydrate_reporting_amounts(session, summary)
            duration = _decimal(getattr(resource, "duration", None))
            if duration is not None:
                summary.twilio_duration_seconds = duration
                summary.twilio_billed_minutes = (
                    duration / Decimal("60")
                ).to_integral_value(rounding=ROUND_CEILING)
            price_state = _add_twilio_component(
                session,
                summary=summary,
                sid=llamada.call_sid,
                call_resource=resource,
                pricing_client=pricing_client,
                region=region,
            )
            # Una transferencia crea legs hijos con coste propio.
            children_complete = True
            try:
                children = voice_client.calls.list(parent_call_sid=llamada.call_sid)
            except TypeError:
                children = []
            for child in children:
                try:
                    child_resource = voice_client.calls(child.sid).fetch()
                except Exception as child_error:
                    logger.warning(
                        "twilio_child_call_reconcile_failed call_id=%s sid=%s error=%s",
                        call_id,
                        child.sid,
                        type(child_error).__name__,
                    )
                    children_complete = False
                    continue
                child_state = _add_twilio_component(
                    session,
                    summary=summary,
                    sid=child.sid,
                    call_resource=child_resource,
                    pricing_client=pricing_client,
                    region=region,
                )
                if child_state != "actual":
                    children_complete = False
            messages_complete = _reconcile_messages(session, summary, messaging_client)
            summary.reconciliation_attempts = (
                int(summary.reconciliation_attempts or 0) + 1
            )
            provider_reasons = []
            if price_state != "actual":
                provider_reasons.append(
                    "twilio_price_provisional"
                    if price_state == "provisional"
                    else "twilio_price_missing"
                )
            if not children_complete:
                provider_reasons.append("twilio_children_incomplete")
            if not messages_complete:
                provider_reasons.append("twilio_messages_incomplete")
            return finish_reconciliation(session, summary, provider_reasons)
        except Exception as error:
            # _fetch_call ya ha probado la Processing Region configurada y US1
            # histórico. Si ambas devuelven 404, el SID no está accesible con
            # las credenciales/account configurados.
            status_code = getattr(error, "status", None)
            if status_code == 404:
                logger.warning(
                    "twilio_call_not_found call_id=%s sid=%s", call_id, llamada.call_sid
                )
                return finish_reconciliation(
                    session, summary, ["twilio_call_not_found"]
                )
            summary.status = "error"
            summary.reconciliation_attempts = (
                int(summary.reconciliation_attempts or 0) + 1
            )
            summary.last_error = type(error).__name__
            attempt = min(summary.reconciliation_attempts, len(RETRY_DELAYS) - 1)
            summary.next_attempt_at = datetime.now(timezone.utc) + timedelta(
                seconds=RETRY_DELAYS[attempt]
            )
            EconomicsService.recalculate_summary(session, summary)
            summary.status = "error"
            economic_diagnostic(
                "call_economics_reconcile_failed",
                severity="ERROR",
                clinic_id=summary.clinic_id,
                call_id=call_id,
                error_type=type(error).__name__,
                attempts=summary.reconciliation_attempts,
                next_attempt_at=summary.next_attempt_at,
            )
            logger.exception(
                "twilio_call_reconcile_failed call_id=%s error=%s",
                call_id,
                type(error).__name__,
            )
            return "error"


def reconcile_call_sid(call_sid: str) -> str:
    """Resuelve el identificador operativo y reconcilia sin bloquear Twilio."""

    if not call_sid:
        return "error"
    with get_db_session() as session:
        call_id = session.execute(
            select(Llamada.id)
            .where(
                Llamada.clinic_id == Config.CLINIC_ID,
                Llamada.call_sid == call_sid,
            )
            .order_by(Llamada.id.desc())
            .limit(1)
        ).scalar_one_or_none()
    return reconcile_call(call_id) if call_id is not None else "error"


def requeue_twilio_not_found() -> int:
    """Reabre 404 terminales tras corregir región/cuenta/credenciales Twilio."""

    now = datetime.now(timezone.utc)
    with get_db_session() as session:
        rows = (
            session.execute(
                select(CallEconomics).where(
                    CallEconomics.clinic_id == Config.CLINIC_ID,
                    CallEconomics.last_error == "twilio_call_not_found",
                )
            )
            .scalars()
            .all()
        )
        for summary in rows:
            summary.status = "pending"
            summary.last_error = None
            summary.next_attempt_at = now
        return len(rows)


def reconcile_due(*, limit: int = 50) -> dict[str, int]:
    """Procesa lotes pendientes; el endpoint/job puede invocarlo repetidamente."""
    now = datetime.now(timezone.utc)
    # La cotización es un dato externo eventual y se refresca fuera del
    # WebSocket; si ECB no responde, los importes nativos siguen auditables.
    refresh_fx_rate(now.date())
    with get_db_session() as session:
        ids = (
            session.execute(
                select(CallEconomics.call_id)
                .where(
                    CallEconomics.clinic_id == Config.CLINIC_ID,
                    CallEconomics.status.in_(
                        ("pending", "partial", "provisional", "error")
                    ),
                    CallEconomics.next_attempt_at.is_not(None),
                    CallEconomics.next_attempt_at <= now,
                )
                .order_by(CallEconomics.created_at.asc())
                .with_for_update(skip_locked=True)
                .limit(limit)
            )
            .scalars()
            .all()
        )
    result = {"claimed": len(ids), "final": 0, "pending": 0, "error": 0}
    for call_id in ids:
        state = reconcile_call(call_id)
        result[state] = result.get(state, 0) + 1
    with get_db_session() as session:
        backlog = session.execute(
            select(CallEconomics.status, func.count(CallEconomics.call_id))
            .where(
                CallEconomics.clinic_id == Config.CLINIC_ID,
                CallEconomics.status != "final",
            )
            .group_by(CallEconomics.status)
        ).all()
        reasons = session.execute(
            select(CallEconomics.last_error, func.count(CallEconomics.call_id))
            .where(
                CallEconomics.clinic_id == Config.CLINIC_ID,
                CallEconomics.status != "final",
            )
            .group_by(CallEconomics.last_error)
        ).all()
    economic_diagnostic(
        "call_economics_job",
        clinic_id=Config.CLINIC_ID,
        **result,
        backlog=dict(backlog),
        incomplete_reasons={
            reason or "unspecified": count for reason, count in reasons
        },
    )
    return result
