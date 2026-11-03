from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, Boolean, BigInteger, Date, Time, DateTime, Text,
    ForeignKey, ForeignKeyConstraint, CheckConstraint, Index, func, text,
    PrimaryKeyConstraint, Computed, Identity, Numeric, UniqueConstraint, Float, FetchedValue,
)
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.dialects.postgresql import JSONB, TSTZRANGE, ExcludeConstraint, UUID

Base = declarative_base()


def _default_restaurant_id():
    # Import tardío para que Alembic pueda importar metadata sin inicializar el
    # runtime del restaurante.
    from alchify.config import Config
    return Config.RESTAURANT_ID


class Restaurant(Base):
    __tablename__ = "restaurantes"

    id = Column(String(64), primary_key=True)
    name = Column(String(160), nullable=False)
    assistant_name = Column(String(80), nullable=False)
    assistant_max_people = Column(Integer, nullable=True)
    booking_notice_enabled = Column(Boolean, nullable=True)
    booking_notice_minutes = Column(Integer, nullable=True)
    reservations_require_confirmation = Column(Boolean, nullable=True)
    timezone = Column(String(64), nullable=False, server_default=text("'Europe/Madrid'"))
    language = Column(String(16), nullable=False, server_default=text("'es-ES'"))
    reservation_duration_minutes = Column(Integer, nullable=False, server_default=text("60"))
    numeracion_por_zona = Column(Boolean, nullable=False, server_default=text("false"))
    max_party_size = Column(Integer, nullable=False, server_default=text("40"))
    contact_email = Column(String(255), nullable=False)
    # NULL conserva la configuración de la revisión hasta que el restaurante la edite.
    assistant_voice = Column(String(32), nullable=True)
    assistant_dynamic_greeting = Column(Boolean, nullable=True)
    assistant_transfer_phone = Column(String(16), nullable=True)
    assistant_transfer_enabled = Column(Boolean, nullable=True)
    initial_greeting = Column(Text, nullable=False)
    reservation_farewell = Column(Text, nullable=False)
    phone_reservation_farewell = Column(Text, nullable=False)
    sms_reservation_template = Column(Text, nullable=False)
    sms_cancellation_message = Column(Text, nullable=False)
    whatsapp_reservation_template = Column(Text, nullable=False)
    active = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("reservation_duration_minutes > 0", name="restaurants_duration_check"),
        CheckConstraint("assistant_max_people >= 0", name="restaurants_assistant_people_check"),
        CheckConstraint("booking_notice_enabled IS NOT TRUE OR booking_notice_minutes IS NOT NULL AND booking_notice_minutes > 0", name="restaurants_booking_notice_enabled_check"),
        CheckConstraint("booking_notice_minutes >= 0", name="restaurants_booking_notice_check"),
        CheckConstraint("max_party_size > 0", name="restaurants_party_size_check"),
    )


class RestaurantSchedulePeriod(Base):
    __tablename__ = "restaurant_schedule_periods"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    weekday = Column(Integer, nullable=False)
    period_type = Column(String(16), nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)

    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="schedule_period_weekday_check"),
        CheckConstraint("period_type IN ('opening', 'kitchen')", name="schedule_period_type_check"),
        UniqueConstraint("restaurant_id", "id", name="uq_schedule_period_restaurant_id"),
        Index("ix_schedule_period_restaurant_day", "restaurant_id", "weekday", "period_type"),
    )


class RestaurantScheduleException(Base):
    __tablename__ = "restaurant_schedule_exceptions"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    service_date = Column(Date, nullable=False)
    period_type = Column(String(16), nullable=False)
    closed = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    start_time = Column(Time, nullable=True)
    end_time = Column(Time, nullable=True)

    __table_args__ = (
        CheckConstraint("period_type IN ('opening', 'kitchen')", name="schedule_exception_type_check"),
        CheckConstraint("closed OR (start_time IS NOT NULL AND end_time IS NOT NULL)", name="schedule_exception_values_check"),
        UniqueConstraint("restaurant_id", "id", name="uq_schedule_exception_restaurant_id"),
        Index("ix_schedule_exception_restaurant_date", "restaurant_id", "service_date", "period_type"),
    )


class RestaurantResource(Base):
    __tablename__ = "restaurant_resources"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    resource_type = Column(String(32), nullable=False)
    object_path = Column(Text, nullable=False)
    content_type = Column(String(120), nullable=True)
    sort_order = Column(Integer, nullable=False, server_default=text("0"))
    required = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    enabled = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    sha256 = Column(String(64), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "resource_type IN ('system_prompt', 'restaurant_instructions', 'context_document', 'greeting_audio')",
            name="restaurant_resource_type_check",
        ),
        UniqueConstraint("restaurant_id", "id", name="uq_restaurant_resource_restaurant_id"),
        UniqueConstraint("restaurant_id", "resource_type", "object_path", name="uq_restaurant_resource_path"),
        Index("ix_restaurant_resource_loading", "restaurant_id", "enabled", "sort_order"),
    )


class BillingPlan(Base):
    """Catálogo comercial editable sin efectos de autorización."""

    __tablename__ = "billing_plans"

    id = Column(String(64), primary_key=True)
    name = Column(String(160), nullable=False)
    description = Column(Text, nullable=True)
    currency = Column(String(3), nullable=False, server_default=text("'EUR'"))
    active = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("char_length(currency) = 3", name="billing_plans_currency_check"),
    )


class BillingPlanComponent(Base):
    """Línea fija del plan y, opcionalmente, su contador de consumo."""

    __tablename__ = "billing_plan_components"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    plan_id = Column(String(64), ForeignKey("billing_plans.id", ondelete="CASCADE"), nullable=False)
    code = Column(String(64), nullable=False)
    name = Column(String(160), nullable=False)
    description = Column(Text, nullable=True)
    fixed_fee = Column(Numeric(12, 2), nullable=False, server_default=text("0"))
    meter_code = Column(String(64), nullable=True)
    included_units = Column(Numeric(14, 2), nullable=False, server_default=text("0"))
    unit_label = Column(String(40), nullable=True)
    overage_unit_price = Column(Numeric(12, 4), nullable=False, server_default=text("0"))
    is_addon = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    enabled = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    sort_order = Column(Integer, nullable=False, server_default=text("0"))

    __table_args__ = (
        CheckConstraint("fixed_fee >= 0", name="billing_components_fixed_fee_check"),
        CheckConstraint("included_units >= 0", name="billing_components_included_check"),
        CheckConstraint("overage_unit_price >= 0", name="billing_components_overage_check"),
        UniqueConstraint("plan_id", "code", name="uq_billing_components_plan_code"),
        Index("ix_billing_components_plan_order", "plan_id", "enabled", "sort_order"),
    )


class BillingSubscription(Base):
    """Contrato visual asociado a uno o varios restaurantes."""

    __tablename__ = "billing_subscriptions"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    plan_id = Column(String(64), ForeignKey("billing_plans.id", ondelete="RESTRICT"), nullable=False)
    display_name = Column(String(160), nullable=True)
    starts_on = Column(Date, nullable=False)
    billing_interval_months = Column(Integer, nullable=False, server_default=text("1"))
    active = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    payment_provider = Column(String(16), nullable=False, server_default=text("'local'"), default="local")
    payer_email = Column(String(254))
    stripe_tax_enabled = Column(Boolean, nullable=False, server_default=text("false"), default=False)
    agreement_snapshot = Column(JSONB)
    pending_restaurant_ids = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"), default=list)
    stripe_customer_id = Column(String(128))
    stripe_subscription_id = Column(String(128))
    payment_status = Column(String(32))
    checkout_session_id = Column(String(128))
    checkout_url = Column(Text)
    checkout_expires_at = Column(DateTime(timezone=True))
    checkout_generation = Column(Integer, nullable=False, server_default=text("0"), default=0)
    period_start = Column(DateTime(timezone=True))
    period_end = Column(DateTime(timezone=True))
    paid_through = Column(DateTime(timezone=True))
    cancellation_requested_at = Column(DateTime(timezone=True))
    cancellation_effective_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint(
            "billing_interval_months BETWEEN 1 AND 120",
            name="billing_subscriptions_interval_check",
        ),
        Index("ix_billing_subscriptions_plan_active", "plan_id", "active"),
        UniqueConstraint("stripe_subscription_id", name="uq_billing_stripe_subscription"),
        CheckConstraint("payment_provider IN ('local', 'stripe')", name="billing_payment_provider_check"),
    )


class BillingSubscriptionRestaurant(Base):
    """Membresía que convierte una suscripción en un pool compartido."""

    __tablename__ = "billing_subscription_restaurants"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    subscription_id = Column(
        BigInteger,
        ForeignKey("billing_subscriptions.id", ondelete="CASCADE"),
        nullable=False,
    )
    restaurant_id = Column(
        String(64),
        ForeignKey("restaurantes.id", ondelete="CASCADE"),
        nullable=False,
    )
    joined_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    left_at = Column(DateTime(timezone=True), nullable=True)
    cancellation_requested_at = Column(DateTime(timezone=True))
    cancellation_effective_at = Column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("left_at IS NULL OR left_at >= joined_at", name="billing_membership_dates_check"),
        Index(
            "uq_billing_current_membership_restaurant",
            "restaurant_id",
            unique=True,
            postgresql_where=text("left_at IS NULL"),
        ),
        Index("ix_billing_membership_restaurant", "restaurant_id", "subscription_id"),
    )


class BillingUsageEvent(Base):
    """Medición importada; nunca se consulta para autorizar funcionalidades."""

    __tablename__ = "billing_usage_events"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    subscription_id = Column(
        BigInteger,
        ForeignKey("billing_subscriptions.id", ondelete="CASCADE"),
        nullable=False,
    )
    restaurant_id = Column(
        String(64),
        ForeignKey("restaurantes.id", ondelete="CASCADE"),
        nullable=False,
    )
    meter_code = Column(String(64), nullable=False)
    quantity = Column(Numeric(14, 2), nullable=False)
    occurred_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    source = Column(String(64), nullable=False, server_default=text("'manual'"))
    reference = Column(String(160), nullable=True)
    details = Column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("quantity >= 0", name="billing_usage_quantity_check"),
        UniqueConstraint("subscription_id", "reference", name="uq_billing_usage_reference"),
        Index(
            "ix_billing_usage_cycle",
            "subscription_id",
            "occurred_at",
            "meter_code",
        ),
        Index("ix_billing_usage_restaurant", "restaurant_id", "occurred_at"),
    )

class BillingPaymentOperation(Base):
    __tablename__ = "billing_payment_operations"
    id = Column(UUID(as_uuid=False), primary_key=True)
    subscription_id = Column(BigInteger, ForeignKey("billing_subscriptions.id", ondelete="RESTRICT"), nullable=False)
    kind = Column(String(32), nullable=False)
    payload = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    status = Column(String(16), nullable=False, server_default=text("'pending'"))
    error = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (Index("ix_billing_operations_pending", "subscription_id", "status"),)


class BillingCycle(Base):
    __tablename__ = "billing_cycles"
    id = Column(BigInteger, Identity(), primary_key=True)
    subscription_id = Column(BigInteger, ForeignKey("billing_subscriptions.id", ondelete="RESTRICT"), nullable=False)
    period_start = Column(DateTime(timezone=True), nullable=False)
    period_end = Column(DateTime(timezone=True), nullable=False)
    variable_amount_minor = Column(BigInteger, nullable=False)
    snapshot = Column(JSONB, nullable=False)
    stripe_invoice_id = Column(String(128))
    status = Column(String(32), nullable=False, server_default=text("'closed'"))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (
        UniqueConstraint("subscription_id", "period_start", "period_end", name="uq_billing_closed_cycle"),
        CheckConstraint("period_end > period_start", name="billing_cycle_dates_check"),
    )


class BillingInvoice(Base):
    __tablename__ = "billing_invoices"
    stripe_invoice_id = Column(String(128), primary_key=True)
    subscription_id = Column(BigInteger, ForeignKey("billing_subscriptions.id", ondelete="RESTRICT"), nullable=False)
    status = Column(String(32), nullable=False)
    currency = Column(String(3), nullable=False)
    total_minor = Column(BigInteger, nullable=False)
    paid_minor = Column(BigInteger, nullable=False, server_default=text("0"))
    hosted_url = Column(Text)
    pdf_url = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False)
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class BillingStripeEvent(Base):
    __tablename__ = "billing_stripe_events"
    id = Column(String(128), primary_key=True)
    event_type = Column(String(80), nullable=False)
    object_id = Column(String(128), nullable=False)
    status = Column(String(16), nullable=False, server_default=text("'pending'"))
    error = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    processed_at = Column(DateTime(timezone=True))


class Ubicacion(Base):
    __tablename__ = "ubicaciones"

    pk = Column(BigInteger, Identity(always=False), primary_key=True)
    id = Column(String, nullable=False)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    nombre = Column(String, nullable=False)
    plano_ancho = Column(Integer, nullable=False, server_default=text("1600"))
    plano_alto = Column(Integer, nullable=False, server_default=text("1000"))
    plano_version = Column(BigInteger, nullable=False, server_default=text("0"))
    plano_fondo = Column(String(255), nullable=True)
    plano_fondo_tipo = Column(String(32), nullable=True)
    plano_fondo_ancho = Column(Float, nullable=True)
    plano_fondo_alto = Column(Float, nullable=True)
    plano_fondo_x = Column(Float, nullable=False, server_default=text("0"))
    plano_fondo_y = Column(Float, nullable=False, server_default=text("0"))

    __table_args__ = (
        UniqueConstraint("restaurant_id", "id", name="uq_ubicaciones_restaurant_id"),
        CheckConstraint("plano_fondo_x BETWEEN -10000 AND 10000", name="ubicaciones_fondo_x"),
        CheckConstraint("plano_fondo_y BETWEEN -10000 AND 10000", name="ubicaciones_fondo_y"),
        UniqueConstraint("restaurant_id", "nombre", name="uq_ubicaciones_restaurant_nombre"),
        CheckConstraint("plano_ancho BETWEEN 400 AND 10000 AND plano_alto BETWEEN 400 AND 10000", name="ubicaciones_plano_dimensiones"),
        CheckConstraint("(plano_fondo_ancho IS NULL AND plano_fondo_alto IS NULL) OR "
                        "(plano_fondo IS NOT NULL AND plano_fondo_ancho IS NOT NULL AND plano_fondo_alto IS NOT NULL "
                        "AND plano_fondo_ancho BETWEEN 1 AND 10000 AND plano_fondo_alto BETWEEN 1 AND 10000)",
                        name="ubicaciones_plano_fondo_dimensiones"),
    )


class Mesa(Base):
    __tablename__ = "mesas"

    pk = Column(BigInteger, Identity(always=False), primary_key=True)
    id = Column(BigInteger, nullable=False, server_default=FetchedValue())
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    ubicacion_id = Column(String, nullable=False)
    capacidad = Column(Integer, nullable=False)
    activa = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    plano_x = Column(Float, nullable=True)
    plano_y = Column(Float, nullable=True)
    plano_rotacion = Column(Float, nullable=False, server_default=text("0"))
    plano_sillas = Column(JSONB(none_as_null=True), nullable=True)

    __table_args__ = (
        CheckConstraint("capacidad > 0", name="mesas_capacidad_check"),
        CheckConstraint("plano_rotacion >= 0 AND plano_rotacion < 360", name="mesas_plano_rotacion"),
        CheckConstraint("plano_sillas IS NULL OR jsonb_typeof(plano_sillas) = 'array'", name="mesas_plano_sillas"),
        CheckConstraint("(plano_x IS NULL AND plano_y IS NULL) OR (plano_x IS NOT NULL AND plano_y IS NOT NULL AND plano_x >= 0 AND plano_y >= 0)", name="mesas_plano_posicion"),
        UniqueConstraint("restaurant_id", "pk", name="uq_mesas_restaurant_pk"),
        UniqueConstraint("restaurant_id", "ubicacion_id", "id", name="uq_mesas_restaurant_zona_numero"),
        CheckConstraint("id > 0", name="mesas_numero_positivo"),
        ForeignKeyConstraint(
            ["restaurant_id", "ubicacion_id"],
            ["ubicaciones.restaurant_id", "ubicaciones.id"],
            name="fk_mesas_restaurant_ubicacion",
        ),
        Index("ix_mesas_ubicacion_activa", "restaurant_id", "ubicacion_id", "activa"),
    )


class Reserva(Base):
    __tablename__ = "reservas"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    ubicacion_id = Column(String, nullable=False)
    inicio = Column(DateTime(timezone=True), nullable=False)
    fin = Column(DateTime(timezone=True), nullable=False)
    personas = Column(Integer, nullable=False)
    tipo = Column(String(24), nullable=False, default="reserva", server_default=text("'reserva'"))
    nombre = Column(String, nullable=False)
    telefono = Column(String, nullable=False)
    telefono_normalizado = Column(String, nullable=False)
    estado = Column(
        String,
        nullable=False,
        default="confirmada",
        server_default=text("'confirmada'"),
    )
    modo_asignacion = Column(String, nullable=False, default="automatica", server_default=text("'automatica'"))
    modo_servicio = Column(String(16), nullable=False, default="complete", server_default=text("'complete'"))
    origen = Column(String, nullable=False, default="aplicacion", server_default=text("'aplicacion'"))
    confirmacion_manual = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    observaciones = Column(Text, nullable=True)
    decidida_en = Column(DateTime(timezone=True), nullable=True)
    decidida_por_usuario_id = Column(BigInteger, nullable=True)
    motivo_decision = Column(Text, nullable=True)
    finalizada_en = Column(DateTime(timezone=True), nullable=True)
    codigo_confirmacion = Column(String, nullable=True)
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("fin > inicio", name="reservas_fin_mayor_inicio"),
        CheckConstraint("personas > 0", name="reservas_personas_check"),
        CheckConstraint("tipo IN ('reserva', 'ocupacion_manual')", name="reservas_tipo_check"),
        CheckConstraint("estado IN ('pendiente', 'confirmada', 'cancelada', 'finalizada')", name="reservas_estado_check"),
        CheckConstraint("modo_asignacion IN ('automatica', 'manual', 'externa')", name="reservas_modo_asignacion_check"),
        CheckConstraint("modo_servicio IN ('complete', 'integrated')", name="reservas_modo_servicio_check"),
        CheckConstraint("estado = 'pendiente' OR codigo_confirmacion IS NOT NULL", name="reservas_codigo_estado_check"),
        CheckConstraint(
            "origen IN ('aplicacion', 'voz', 'asistente_textual', 'whatsapp')",
            name="reservas_origen_check",
        ),
        UniqueConstraint("restaurant_id", "id", name="uq_reservas_restaurant_id"),
        UniqueConstraint("restaurant_id", "codigo_confirmacion", name="uq_reservas_restaurant_codigo"),
        ForeignKeyConstraint(
            ["restaurant_id", "ubicacion_id"],
            ["ubicaciones.restaurant_id", "ubicaciones.id"],
            name="fk_reservas_restaurant_ubicacion",
        ),
        ForeignKeyConstraint(
            ["restaurant_id", "decidida_por_usuario_id"],
            ["app_users.restaurant_id", "app_users.id"],
            name="fk_reservas_decidida_por_usuario",
        ),
        Index("ix_reservas_busqueda_telefono", "restaurant_id", "telefono_normalizado", "estado", "inicio"),
        Index("ix_reservas_busqueda_estado", "restaurant_id", "estado", "inicio"),
        Index("ix_reservas_nombre", "restaurant_id", "nombre"),
    )


class VoiceCallBooking(Base):
    """One reservation creation per tenant and Twilio call."""

    __tablename__ = "voice_call_bookings"

    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), primary_key=True)
    call_sid = Column(String(34), primary_key=True)
    result = Column(JSONB)


class ReservaMesa(Base):
    __tablename__ = "reservas_mesas"

    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    reserva_id = Column(BigInteger, nullable=False)
    mesa_pk = Column(BigInteger, nullable=False)
    inicio = Column(DateTime(timezone=True), nullable=False)
    fin = Column(DateTime(timezone=True), nullable=False)

    # Columna rango generada automáticamente para la restricción de exclusión
    # Usamos [) explícitamente para que extremo superior no solape con inferior.
    periodo = Column(TSTZRANGE, Computed("tstzrange(inicio, fin, '[)')"))

    __table_args__ = (
        PrimaryKeyConstraint("restaurant_id", "reserva_id", "mesa_pk"),
        ForeignKeyConstraint(
            ["restaurant_id", "reserva_id"],
            ["reservas.restaurant_id", "reservas.id"],
            name="fk_reservas_mesas_restaurant_reserva",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["restaurant_id", "mesa_pk"],
            ["mesas.restaurant_id", "mesas.pk"],
            name="fk_reservas_mesas_restaurant_mesa",
        ),
        CheckConstraint("fin > inicio", name="reservas_mesas_fin_mayor_inicio"),
        ExcludeConstraint(
            ("restaurant_id", "="),
            ("mesa_pk", "="),
            ("periodo", "&&"),
            name="uq_mesas_sin_solapamiento"
        )
    )


class ExternalReservationReference(Base):
    """Índice mínimo de una reserva cuya fuente de verdad es externa."""

    __tablename__ = "external_reservation_references"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    provider = Column(String(32), nullable=False)
    external_id = Column(String(255), nullable=False)
    public_code = Column(String(255), nullable=True)
    metadata_json = Column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("restaurant_id", "id", name="uq_external_reservation_references_restaurant_id"),
        UniqueConstraint("restaurant_id", "provider", "external_id", name="uq_external_reservation_reference"),
        Index("ix_external_reservation_public_code", "restaurant_id", "provider", "public_code"),
    )


class ReservationProviderOperation(Base):
    """Registro de idempotencia y recuperación para mutaciones remotas."""

    __tablename__ = "reservation_provider_operations"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    provider = Column(String(32), nullable=False)
    operation_key = Column(String(160), nullable=False)
    operation_type = Column(String(24), nullable=False)
    command_hash = Column(String(64), nullable=False)
    external_id = Column(String(255), nullable=True)
    status = Column(String(24), nullable=False, server_default=text("'pending'"))
    result = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        ForeignKeyConstraint(
            ["restaurant_id", "provider", "external_id"],
            [
                "external_reservation_references.restaurant_id",
                "external_reservation_references.provider",
                "external_reservation_references.external_id",
            ],
            name="fk_reservation_provider_operation_reference",
        ),
        CheckConstraint("status IN ('pending', 'succeeded', 'failed', 'uncertain')", name="reservation_provider_operations_status_check"),
        UniqueConstraint("restaurant_id", "id", name="uq_reservation_provider_operations_restaurant_id"),
        UniqueConstraint("restaurant_id", "provider", "operation_key", name="uq_reservation_provider_operation_key"),
        Index("ix_reservation_provider_operations_status", "restaurant_id", "provider", "status", "updated_at"),
    )


class AppUser(Base):
    """Cuenta operativa del restaurante."""

    __tablename__ = "app_users"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    username = Column(String(80), nullable=False)
    password_hash = Column(String(255), nullable=False)
    avatar_base64 = Column(Text, nullable=True)
    active = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    failed_login_attempts = Column(Integer, nullable=False, default=0, server_default=text("0"))
    locked_until = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("failed_login_attempts >= 0", name="app_users_failed_login_attempts_check"),
        UniqueConstraint("restaurant_id", "id", name="uq_app_users_restaurant_id"),
        UniqueConstraint("restaurant_id", "username", name="uq_app_users_restaurant_username"),
    )


class RefreshSession(Base):
    """Refresh token opaco, rotatorio y revocable."""

    __tablename__ = "refresh_sessions"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    user_id = Column(BigInteger, nullable=False)
    token_hash = Column(String(64), nullable=False, unique=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    last_used_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(
            ["restaurant_id", "user_id"],
            ["app_users.restaurant_id", "app_users.id"],
            name="fk_refresh_sessions_restaurant_user",
            ondelete="CASCADE",
        ),
        UniqueConstraint("restaurant_id", "id", name="uq_refresh_sessions_restaurant_id"),
        Index("ix_refresh_sessions_user_active", "restaurant_id", "user_id", "expires_at", "revoked_at"),
    )


class NotificationEvent(Base):
    __tablename__ = "notification_events"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    reservation_id = Column(BigInteger, nullable=True)
    pedido_id = Column(BigInteger, nullable=True)
    source_call_id = Column(BigInteger, nullable=True)
    event_type = Column(String(32), nullable=False)
    origin = Column(String(32), nullable=False)
    snapshot = Column(JSONB, nullable=False)
    dedup_key = Column(String(120), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "event_type IN ('alta', 'modificacion', 'cancelacion', 'solicitud', 'aceptacion', 'rechazo', 'enviado', 'listo_para_recoger')",
            name="notification_events_type_check",
        ),
        CheckConstraint("origin IN ('aplicacion', 'voz', 'asistente_textual', 'whatsapp')", name="notification_events_origin_check"),
        ForeignKeyConstraint(
            ["restaurant_id", "reservation_id"],
            ["reservas.restaurant_id", "reservas.id"],
            name="fk_notification_events_restaurant_reservation",
        ),
        ForeignKeyConstraint(
            ["restaurant_id", "source_call_id"],
            ["llamadas.restaurant_id", "llamadas.id"],
            name="fk_notification_events_source_call",
            ondelete="SET NULL",
        ),
        UniqueConstraint("restaurant_id", "id", name="uq_notification_events_restaurant_id"),
        UniqueConstraint("restaurant_id", "dedup_key", name="uq_notification_events_restaurant_dedup"),
        ForeignKeyConstraint(["restaurant_id", "pedido_id"], ["pedidos.restaurant_id", "pedidos.id"]),
        CheckConstraint("reservation_id IS NULL OR pedido_id IS NULL", name="notification_events_entidad"),
        Index("ix_notification_events_created", "restaurant_id", "created_at", "id"),
        Index("ix_notification_events_reservation", "restaurant_id", "reservation_id"),
    )


class NotificationRead(Base):
    __tablename__ = "notification_reads"

    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    event_id = Column(BigInteger, nullable=False)
    user_id = Column(BigInteger, nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        PrimaryKeyConstraint("restaurant_id", "event_id", "user_id"),
        ForeignKeyConstraint(
            ["restaurant_id", "event_id"],
            ["notification_events.restaurant_id", "notification_events.id"],
            name="fk_notification_reads_restaurant_event",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["restaurant_id", "user_id"],
            ["app_users.restaurant_id", "app_users.id"],
            name="fk_notification_reads_restaurant_user",
            ondelete="CASCADE",
        ),
    )


class MessageDelivery(Base):
    """Outbox transaccional de comprobantes SMS/WhatsApp para reservas de voz."""

    __tablename__ = "message_deliveries"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    event_id = Column(BigInteger, nullable=True)
    chat_session_id = Column(BigInteger, nullable=True)
    dedup_key = Column(String(200), nullable=True)
    provider_status = Column(String(32), nullable=True)
    channel = Column(String(16), nullable=False)
    payload = Column(JSONB, nullable=False)
    status = Column(String(16), nullable=False, default="pending", server_default=text("'pending'"))
    attempts = Column(Integer, nullable=False, default=0, server_default=text("0"))
    next_attempt_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    locked_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    provider_sid = Column(String(255), nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        ForeignKeyConstraint(
            ["restaurant_id", "event_id"],
            ["notification_events.restaurant_id", "notification_events.id"],
            name="fk_message_deliveries_restaurant_event",
            ondelete="CASCADE",
        ),
        UniqueConstraint("restaurant_id", "id", name="uq_message_deliveries_restaurant_id"),
        UniqueConstraint("restaurant_id", "event_id", "channel", name="uq_message_deliveries_event_channel"),
        UniqueConstraint("restaurant_id", "dedup_key", name="uq_message_deliveries_dedup"),
        ForeignKeyConstraint(["restaurant_id", "chat_session_id"], ["whatsapp_chat_sessions.restaurant_id", "whatsapp_chat_sessions.id"], ondelete="CASCADE"),
        CheckConstraint("event_id IS NOT NULL OR chat_session_id IS NOT NULL", name="message_deliveries_owner"),
        CheckConstraint("channel IN ('sms', 'whatsapp')", name="message_deliveries_channel_check"),
        CheckConstraint("status IN ('pending', 'retry', 'sent', 'dead', 'sending', 'uncertain', 'superseded')", name="message_deliveries_status_check"),
        CheckConstraint("attempts >= 0", name="message_deliveries_attempts_check"),
        Index("ix_message_deliveries_due", "restaurant_id", "status", "next_attempt_at"),
    )


class WhatsAppChatSession(Base):
    """Estado efímero del chatbot, aislado por restaurante y teléfono."""

    __tablename__ = "whatsapp_chat_sessions"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    phone_normalized = Column(String(32), nullable=False)
    state = Column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    history = Column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    processed_message_sids = Column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    last_response = Column(Text, nullable=True)
    rate_window_started_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    rate_message_count = Column(Integer, nullable=False, default=0, server_default=text("0"))
    turn_revision = Column(Integer, nullable=False, default=0, server_default=text("0"))
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("restaurant_id", "id", name="uq_whatsapp_chat_session_tenant_id"),
        UniqueConstraint("restaurant_id", "phone_normalized", name="uq_whatsapp_chat_session_phone"),
        CheckConstraint("rate_message_count >= 0", name="whatsapp_chat_rate_count_check"),
        CheckConstraint("turn_revision >= 0", name="whatsapp_chat_turn_revision_check"),
        Index("ix_whatsapp_chat_sessions_expiry", "restaurant_id", "expires_at"),
    )


class PushSettings(Base):
    __tablename__ = "push_settings"

    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    user_id = Column(BigInteger, primary_key=True)
    enabled = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    sound = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        ForeignKeyConstraint(
            ["restaurant_id", "user_id"],
            ["app_users.restaurant_id", "app_users.id"],
            name="fk_push_settings_restaurant_user",
            ondelete="CASCADE",
        ),
        UniqueConstraint("restaurant_id", "user_id", name="uq_push_settings_restaurant_user"),
    )


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    user_id = Column(BigInteger, nullable=False)
    platform = Column(String(16), nullable=False)
    endpoint = Column(Text, nullable=False)
    p256dh = Column(Text, nullable=True)
    auth = Column(Text, nullable=True)
    active = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    failure_count = Column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        ForeignKeyConstraint(
            ["restaurant_id", "user_id"],
            ["app_users.restaurant_id", "app_users.id"],
            name="fk_push_subscriptions_restaurant_user",
            ondelete="CASCADE",
        ),
        UniqueConstraint("restaurant_id", "id", name="uq_push_subscriptions_restaurant_id"),
        UniqueConstraint("restaurant_id", "user_id", "endpoint", name="uq_push_subscriptions_user_endpoint"),
        CheckConstraint("platform IN ('web', 'expo')", name="push_subscriptions_platform_check"),
        CheckConstraint("failure_count >= 0", name="push_subscriptions_failure_count_check"),
        Index("ix_push_subscriptions_active", "restaurant_id", "active", "platform"),
    )


class PushDelivery(Base):
    __tablename__ = "push_deliveries"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    event_id = Column(BigInteger, nullable=False)
    subscription_id = Column(BigInteger, nullable=False)
    status = Column(String(16), nullable=False, default="pending", server_default=text("'pending'"))
    attempts = Column(Integer, nullable=False, default=0, server_default=text("0"))
    next_attempt_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    locked_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    provider_ticket = Column(String(255), nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        ForeignKeyConstraint(
            ["restaurant_id", "event_id"],
            ["notification_events.restaurant_id", "notification_events.id"],
            name="fk_push_deliveries_restaurant_event",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["restaurant_id", "subscription_id"],
            ["push_subscriptions.restaurant_id", "push_subscriptions.id"],
            name="fk_push_deliveries_restaurant_subscription",
            ondelete="CASCADE",
        ),
        UniqueConstraint("restaurant_id", "id", name="uq_push_deliveries_restaurant_id"),
        UniqueConstraint("restaurant_id", "event_id", "subscription_id", name="uq_push_deliveries_event_subscription"),
        CheckConstraint("status IN ('pending', 'retry', 'sent', 'dead')", name="push_deliveries_status_check"),
        CheckConstraint("attempts >= 0", name="push_deliveries_attempts_check"),
        Index("ix_push_deliveries_due", "restaurant_id", "status", "next_attempt_at"),
    )


class Llamada(Base):
    """Sesión de una llamada y sus métricas agregadas."""

    __tablename__ = "llamadas"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    reserva_id = Column(BigInteger, nullable=True)
    reserva_proveedor = Column(String(32), nullable=True)
    reserva_externa_id = Column(String(255), nullable=True)
    telefono = Column(String, nullable=False)
    iniciada_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    finalizada_en = Column(DateTime(timezone=True), nullable=True)
    estado = Column(String, nullable=False, server_default=text("'en_curso'"))
    codigo_reserva = Column(String, nullable=True)
    call_sid = Column(String, nullable=True)
    transferida_a = Column(String, nullable=True)
    log_crudo = Column(Text, nullable=True)
    log_real = Column(Text, nullable=True)
    latencia_saludo_inicial_s = Column(Numeric(10, 2), nullable=True)
    latencia_media_turno_s = Column(Numeric(10, 2), nullable=True)
    latencia_min_turno_s = Column(Numeric(10, 2), nullable=True)
    latencia_max_turno_s = Column(Numeric(10, 2), nullable=True)
    numero_turnos = Column(Integer, nullable=False, server_default=text("0"))

    __table_args__ = (
        CheckConstraint(
            "estado IN ('en_curso', 'completada', 'error', 'abandonada', 'transferida')",
            name="llamadas_estado_check",
        ),
        CheckConstraint("numero_turnos >= 0", name="llamadas_numero_turnos_check"),
        ForeignKeyConstraint(
            ["restaurant_id", "reserva_id"],
            ["reservas.restaurant_id", "reservas.id"],
            name="fk_llamadas_restaurant_reserva",
        ),
        UniqueConstraint("restaurant_id", "id", name="uq_llamadas_restaurant_id"),
        Index("ix_llamadas_telefono_inicio", "restaurant_id", "telefono", "iniciada_en"),
        Index("ix_llamadas_reserva_id", "restaurant_id", "reserva_id"),
        Index("ix_llamadas_reserva_externa", "restaurant_id", "reserva_proveedor", "reserva_externa_id"),
    )


class CallEconomics(Base):
    """Resumen contable derivado de una llamada.

    Los importes del resumen están expresados en ``reporting_currency`` y el
    ledger de componentes conserva siempre los importes nativos del proveedor.
    """

    __tablename__ = "call_economics"

    call_id = Column(BigInteger, primary_key=True)
    restaurant_id = Column(String(64), nullable=False)
    local_duration_seconds = Column(Numeric(14, 3), nullable=True)
    twilio_duration_seconds = Column(Numeric(14, 3), nullable=True)
    twilio_billed_minutes = Column(Numeric(14, 6), nullable=True)
    reporting_currency = Column(String(3), nullable=False, server_default=text("'EUR'"))
    voice_direct_cost = Column(Numeric(24, 12), nullable=False, server_default=text("0"))
    linked_messaging_cost = Column(Numeric(24, 12), nullable=False, server_default=text("0"))
    direct_cost = Column(Numeric(24, 12), nullable=False, server_default=text("0"))
    allocated_cost = Column(Numeric(24, 12), nullable=False, server_default=text("0"))
    total_call_cost = Column(Numeric(24, 12), nullable=False, server_default=text("0"))
    interaction_total_cost = Column(Numeric(24, 12), nullable=False, server_default=text("0"))
    # Importe neto/reconciliado opcional (por ejemplo, una exportación de
    # Cloud Billing). El resumen operativo siempre conserva el bruto arriba.
    reconciled_total_call_cost = Column(Numeric(24, 12), nullable=True)
    reconciled_cost_per_minute = Column(Numeric(24, 12), nullable=True)
    cost_per_minute = Column(Numeric(24, 12), nullable=True)
    cost_basis = Column(String(32), nullable=False, server_default=text("'gross'"))
    status = Column(String(20), nullable=False, server_default=text("'pending'"))
    methodology_version = Column(String(64), nullable=False, server_default=text("'v1'"))
    calculated_at = Column(DateTime(timezone=True), nullable=True)
    reconciled_at = Column(DateTime(timezone=True), nullable=True)
    next_attempt_at = Column(DateTime(timezone=True), nullable=True)
    reconciliation_attempts = Column(Integer, nullable=False, server_default=text("0"))
    last_error = Column(Text, nullable=True)
    runtime_snapshot = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    audit_metadata = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        ForeignKeyConstraint(
            ["restaurant_id", "call_id"],
            ["llamadas.restaurant_id", "llamadas.id"],
            name="fk_call_economics_call",
            ondelete="CASCADE",
        ),
        UniqueConstraint("restaurant_id", "call_id", name="uq_call_economics_restaurant_call"),
        CheckConstraint("status IN ('pending', 'partial', 'provisional', 'final', 'error')", name="call_economics_status_check"),
        CheckConstraint("cost_basis IN ('gross', 'net')", name="call_economics_basis_check"),
        CheckConstraint("reconciliation_attempts >= 0", name="call_economics_attempts_check"),
        Index("ix_call_economics_due", "status", "next_attempt_at"),
        Index("ix_call_economics_restaurant_created", "restaurant_id", "created_at"),
    )


class CallCostComponent(Base):
    """Línea auditable de coste directo o asignado de una llamada."""

    __tablename__ = "call_cost_components"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    call_id = Column(BigInteger, nullable=False)
    restaurant_id = Column(String(64), nullable=False)
    component_type = Column(String(32), nullable=False)
    provider = Column(String(32), nullable=False)
    service = Column(String(80), nullable=False)
    source_reference = Column(String(255), nullable=True)
    accuracy = Column(String(32), nullable=False)
    quantity = Column(Numeric(24, 12), nullable=True)
    quantity_unit = Column(String(40), nullable=True)
    unit_rate = Column(Numeric(30, 15), nullable=True)
    native_amount = Column(Numeric(24, 12), nullable=True)
    native_currency = Column(String(3), nullable=True)
    reporting_amount = Column(Numeric(24, 12), nullable=True)
    reporting_currency = Column(String(3), nullable=True)
    # Permite conservar en paralelo líneas brutas (tarifa publicada) y netas
    # reconciliadas (facturación/credits), sin mezclar ambas en total_call_cost.
    cost_basis = Column(String(16), nullable=False, server_default=text("'gross'"))
    pricing_version = Column(String(100), nullable=True)
    observed_at = Column(DateTime(timezone=True), nullable=True)
    calculated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    raw_metadata = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    idempotency_key = Column(String(255), nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["restaurant_id", "call_id"],
            ["llamadas.restaurant_id", "llamadas.id"],
            name="fk_call_cost_components_call",
            ondelete="CASCADE",
        ),
        UniqueConstraint("restaurant_id", "idempotency_key", name="uq_call_cost_components_idempotency"),
        CheckConstraint("accuracy IN ('provider_actual', 'usage_calculated', 'allocated_estimate', 'billing_reconciled', 'unknown')", name="call_cost_components_accuracy_check"),
        CheckConstraint("cost_basis IN ('gross', 'net')", name="call_cost_components_basis_check"),
        Index("ix_call_cost_components_call", "restaurant_id", "call_id"),
        Index("ix_call_cost_components_provider", "restaurant_id", "provider", "calculated_at"),
    )


class CallAIUsageEvent(Base):
    """Payload bruto y contadores de cada mensaje de uso de Gemini Live."""

    __tablename__ = "call_ai_usage_events"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    call_id = Column(BigInteger, nullable=False)
    restaurant_id = Column(String(64), nullable=False)
    session_index = Column(Integer, nullable=False)
    connection_id = Column(String(80), nullable=False)
    event_index = Column(Integer, nullable=False)
    model = Column(String(160), nullable=False)
    region = Column(String(80), nullable=False)
    observed_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    input_text_tokens = Column(BigInteger, nullable=False, server_default=text("0"))
    output_text_tokens = Column(BigInteger, nullable=False, server_default=text("0"))
    input_audio_tokens = Column(BigInteger, nullable=False, server_default=text("0"))
    output_audio_tokens = Column(BigInteger, nullable=False, server_default=text("0"))
    input_video_tokens = Column(BigInteger, nullable=False, server_default=text("0"))
    output_video_tokens = Column(BigInteger, nullable=False, server_default=text("0"))
    cached_tokens = Column(BigInteger, nullable=False, server_default=text("0"))
    tool_use_prompt_tokens = Column(BigInteger, nullable=False, server_default=text("0"))
    thoughts_tokens = Column(BigInteger, nullable=False, server_default=text("0"))
    total_tokens = Column(BigInteger, nullable=False, server_default=text("0"))
    raw_usage = Column(JSONB, nullable=False)

    __table_args__ = (
        ForeignKeyConstraint(
            ["restaurant_id", "call_id"],
            ["llamadas.restaurant_id", "llamadas.id"],
            name="fk_call_ai_usage_events_call",
            ondelete="CASCADE",
        ),
        UniqueConstraint("restaurant_id", "call_id", "session_index", "event_index", name="uq_call_ai_usage_event_order"),
        CheckConstraint("session_index >= 0", name="call_ai_usage_session_check"),
        CheckConstraint("event_index >= 0", name="call_ai_usage_event_check"),
        CheckConstraint("input_text_tokens >= 0 AND output_text_tokens >= 0 AND input_audio_tokens >= 0 AND output_audio_tokens >= 0", name="call_ai_usage_tokens_check"),
        Index("ix_call_ai_usage_events_call", "restaurant_id", "call_id", "session_index"),
    )


class PricingCatalog(Base):
    """Catálogo versionado de tarifas publicadas o reconciliadas."""

    __tablename__ = "pricing_catalog"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    provider = Column(String(32), nullable=False)
    service = Column(String(80), nullable=False)
    model = Column(String(160), nullable=True)
    region = Column(String(80), nullable=True)
    metric = Column(String(80), nullable=False)
    unit = Column(String(40), nullable=False)
    unit_rate = Column(Numeric(30, 15), nullable=False)
    currency = Column(String(3), nullable=False)
    effective_from = Column(DateTime(timezone=True), nullable=False)
    effective_to = Column(DateTime(timezone=True), nullable=True)
    source_url = Column(Text, nullable=False)
    source_hash = Column(String(128), nullable=True)
    rate_metadata = Column("metadata", JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        Index("ix_pricing_catalog_lookup", "provider", "service", "model", "region", "metric", "effective_from"),
    )


class FxRate(Base):
    """Tipo de cambio diario usado para la moneda de reporte."""

    __tablename__ = "fx_rates"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    rate_date = Column(Date, nullable=False)
    base_currency = Column(String(3), nullable=False)
    quote_currency = Column(String(3), nullable=False)
    rate = Column(Numeric(24, 12), nullable=False)
    source = Column(String(80), nullable=False)
    source_reference = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("rate_date", "base_currency", "quote_currency", "source", name="uq_fx_rates_day_pair_source"),
        CheckConstraint("rate > 0", name="fx_rates_positive_check"),
    )


class ProductoPedido(Base):
    __tablename__ = "productos_pedido"
    id = Column(BigInteger, Identity(), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    nombre = Column(String(200), nullable=False)
    descripcion = Column(String(500), nullable=False, default="", server_default="")
    aliases = Column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    precio_centimos = Column(Integer, nullable=False)
    disponible_para_pedidos = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    activo = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    version = Column(Integer, nullable=False, default=1, server_default=text("1"))
    __table_args__ = (
        CheckConstraint("precio_centimos >= 0 AND version > 0", name="productos_pedido_valores"),
        UniqueConstraint("restaurant_id", "id", name="uq_productos_pedido_tenant_id"),
    )


class Pedido(Base):
    __tablename__ = "pedidos"
    id = Column(BigInteger, Identity(), primary_key=True)
    restaurant_id = Column(String(64), ForeignKey("restaurantes.id", ondelete="CASCADE"), nullable=False, default=_default_restaurant_id)
    referencia = Column(String(20), nullable=False)
    operation_key = Column(String(120), nullable=False)
    command_hash = Column(String(64), nullable=False)
    modalidad = Column(String(16), nullable=False)
    nombre = Column(String(200), nullable=False)
    telefono = Column(String(32), nullable=False)
    direccion = Column(JSONB(none_as_null=True), nullable=True)
    forma_pago = Column(String(16), nullable=False)
    total_centimos = Column(Integer, nullable=False)
    revision_manual = Column(Boolean, nullable=False)
    estado = Column(String(32), nullable=False)
    version = Column(Integer, nullable=False, default=1)
    origen = Column(String(16), nullable=False)
    source_call_id = Column(BigInteger, nullable=True)
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    decidido_en = Column(DateTime(timezone=True), nullable=True)
    decidido_por_usuario_id = Column(BigInteger, nullable=True)
    finalizado_en = Column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        UniqueConstraint("restaurant_id", "id", name="uq_pedidos_tenant_id"),
        UniqueConstraint("restaurant_id", "referencia", name="uq_pedidos_referencia"),
        UniqueConstraint("restaurant_id", "operation_key", name="uq_pedidos_operacion"),
        Index("ix_pedidos_estado", "restaurant_id", "estado", "id"),
        ForeignKeyConstraint(["restaurant_id", "source_call_id"], ["llamadas.restaurant_id", "llamadas.id"]),
        ForeignKeyConstraint(["restaurant_id", "decidido_por_usuario_id"], ["app_users.restaurant_id", "app_users.id"]),
        CheckConstraint("total_centimos >= 0 AND version > 0", name="pedidos_valores"),
        CheckConstraint("forma_pago IN ('efectivo','tarjeta')", name="pedidos_pago"),
        CheckConstraint("origen IN ('voz','whatsapp')", name="pedidos_origen"),
        CheckConstraint("(modalidad='recogida' AND direccion IS NULL AND estado IN ('pendiente','en_preparacion','listo_para_recoger','rechazado')) OR (modalidad='domicilio' AND direccion IS NOT NULL AND estado IN ('pendiente','en_preparacion','enviado','rechazado'))", name="pedidos_modalidad_estado"),
    )


class PedidoLinea(Base):
    __tablename__ = "pedido_lineas"
    restaurant_id = Column(String(64), nullable=False, default=_default_restaurant_id)
    pedido_id = Column(BigInteger, nullable=False)
    posicion = Column(Integer, nullable=False)
    producto_id = Column(BigInteger, nullable=False)
    nombre = Column(String(200), nullable=False)
    cantidad = Column(Integer, nullable=False)
    precio_centimos = Column(Integer, nullable=False)
    importe_centimos = Column(Integer, nullable=False)
    notas = Column(String(500), nullable=False, default="")
    __table_args__ = (
        PrimaryKeyConstraint("restaurant_id", "pedido_id", "posicion"),
        ForeignKeyConstraint(["restaurant_id", "pedido_id"], ["pedidos.restaurant_id", "pedidos.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["restaurant_id", "producto_id"], ["productos_pedido.restaurant_id", "productos_pedido.id"]),
        CheckConstraint("cantidad > 0 AND precio_centimos >= 0 AND importe_centimos = cantidad::bigint * precio_centimos", name="pedido_lineas_importe"),
    )
