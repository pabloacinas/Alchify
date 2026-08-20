from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, Boolean, BigInteger, DateTime, Text,
    ForeignKey, CheckConstraint, Index, func, text, PrimaryKeyConstraint, Computed, Identity, Numeric,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.dialects.postgresql import JSONB, TSTZRANGE, ExcludeConstraint

Base = declarative_base()

class Ubicacion(Base):
    __tablename__ = "ubicaciones"

    id = Column(String, primary_key=True)
    nombre = Column(String, nullable=False, unique=True)


class Mesa(Base):
    __tablename__ = "mesas"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    ubicacion_id = Column(String, ForeignKey("ubicaciones.id"), nullable=False)
    capacidad = Column(Integer, nullable=False)
    activa = Column(Boolean, nullable=False, default=True, server_default=text("true"))

    __table_args__ = (
        CheckConstraint("capacidad > 0", name="mesas_capacidad_check"),
        Index("ix_mesas_ubicacion_activa", "ubicacion_id", "activa"),
    )


class Reserva(Base):
    __tablename__ = "reservas"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    ubicacion_id = Column(String, ForeignKey("ubicaciones.id"), nullable=False)
    inicio = Column(DateTime(timezone=True), nullable=False)
    fin = Column(DateTime(timezone=True), nullable=False)
    personas = Column(Integer, nullable=False)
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
    origen = Column(String, nullable=False, default="aplicacion", server_default=text("'aplicacion'"))
    finalizada_en = Column(DateTime(timezone=True), nullable=True)
    codigo_confirmacion = Column(String, nullable=False, unique=True)
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("fin > inicio", name="reservas_fin_mayor_inicio"),
        CheckConstraint("personas > 0", name="reservas_personas_check"),
        CheckConstraint("estado IN ('confirmada', 'cancelada', 'finalizada')", name="reservas_estado_check"),
        CheckConstraint("modo_asignacion IN ('automatica', 'manual')", name="reservas_modo_asignacion_check"),
        CheckConstraint(
            "origen IN ('aplicacion', 'voz', 'asistente_textual', 'whatsapp')",
            name="reservas_origen_check",
        ),
        Index("ix_reservas_busqueda_telefono", "telefono_normalizado", "estado", "inicio"),
        Index("ix_reservas_busqueda_estado", "estado", "inicio"),
        Index("ix_reservas_nombre", "nombre"),
    )


class ReservaMesa(Base):
    __tablename__ = "reservas_mesas"

    reserva_id = Column(BigInteger, ForeignKey("reservas.id", ondelete="CASCADE"), nullable=False)
    mesa_id = Column(BigInteger, ForeignKey("mesas.id"), nullable=False)
    inicio = Column(DateTime(timezone=True), nullable=False)
    fin = Column(DateTime(timezone=True), nullable=False)

    # Columna rango generada automáticamente para la restricción de exclusión
    # Usamos [) explícitamente para que extremo superior no solape con inferior.
    periodo = Column(TSTZRANGE, Computed("tstzrange(inicio, fin, '[)')"))

    __table_args__ = (
        PrimaryKeyConstraint("reserva_id", "mesa_id"),
        CheckConstraint("fin > inicio", name="reservas_mesas_fin_mayor_inicio"),
        ExcludeConstraint(
            ("mesa_id", "="),
            ("periodo", "&&"),
            name="uq_mesas_sin_solapamiento"
        )
    )


class AppUser(Base):
    """Cuenta operativa del restaurante."""

    __tablename__ = "app_users"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    username = Column(String(80), nullable=False, unique=True)
    password_hash = Column(String(255), nullable=False)
    avatar_base64 = Column(Text, nullable=True)
    active = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    failed_login_attempts = Column(Integer, nullable=False, default=0, server_default=text("0"))
    locked_until = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("failed_login_attempts >= 0", name="app_users_failed_login_attempts_check"),
    )


class RefreshSession(Base):
    """Refresh token opaco, rotatorio y revocable."""

    __tablename__ = "refresh_sessions"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    user_id = Column(BigInteger, ForeignKey("app_users.id", ondelete="CASCADE"), nullable=False)
    token_hash = Column(String(64), nullable=False, unique=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    last_used_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_refresh_sessions_user_active", "user_id", "expires_at", "revoked_at"),
    )


class NotificationEvent(Base):
    __tablename__ = "notification_events"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    reservation_id = Column(BigInteger, ForeignKey("reservas.id", ondelete="SET NULL"), nullable=True)
    event_type = Column(String(32), nullable=False)
    origin = Column(String(32), nullable=False)
    snapshot = Column(JSONB, nullable=False)
    dedup_key = Column(String(120), nullable=False, unique=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        CheckConstraint("event_type IN ('alta', 'modificacion', 'cancelacion')", name="notification_events_type_check"),
        CheckConstraint("origin IN ('voz', 'asistente_textual', 'whatsapp')", name="notification_events_origin_check"),
        Index("ix_notification_events_created", "created_at", "id"),
        Index("ix_notification_events_reservation", "reservation_id"),
    )


class NotificationRead(Base):
    __tablename__ = "notification_reads"

    event_id = Column(BigInteger, ForeignKey("notification_events.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(BigInteger, ForeignKey("app_users.id", ondelete="CASCADE"), nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (PrimaryKeyConstraint("event_id", "user_id"),)


class PushSettings(Base):
    __tablename__ = "push_settings"

    user_id = Column(BigInteger, ForeignKey("app_users.id", ondelete="CASCADE"), primary_key=True)
    enabled = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    sound = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    user_id = Column(BigInteger, ForeignKey("app_users.id", ondelete="CASCADE"), nullable=False)
    platform = Column(String(16), nullable=False)
    endpoint = Column(Text, nullable=False)
    p256dh = Column(Text, nullable=True)
    auth = Column(Text, nullable=True)
    active = Column(Boolean, nullable=False, default=True, server_default=text("true"))
    failure_count = Column(Integer, nullable=False, default=0, server_default=text("0"))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("user_id", "endpoint", name="uq_push_subscriptions_user_endpoint"),
        CheckConstraint("platform IN ('web', 'expo')", name="push_subscriptions_platform_check"),
        CheckConstraint("failure_count >= 0", name="push_subscriptions_failure_count_check"),
        Index("ix_push_subscriptions_active", "active", "platform"),
    )


class PushDelivery(Base):
    __tablename__ = "push_deliveries"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    event_id = Column(BigInteger, ForeignKey("notification_events.id", ondelete="CASCADE"), nullable=False)
    subscription_id = Column(BigInteger, ForeignKey("push_subscriptions.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(16), nullable=False, default="pending", server_default=text("'pending'"))
    attempts = Column(Integer, nullable=False, default=0, server_default=text("0"))
    next_attempt_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    locked_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    provider_ticket = Column(String(255), nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

    __table_args__ = (
        UniqueConstraint("event_id", "subscription_id", name="uq_push_deliveries_event_subscription"),
        CheckConstraint("status IN ('pending', 'retry', 'sent', 'dead')", name="push_deliveries_status_check"),
        CheckConstraint("attempts >= 0", name="push_deliveries_attempts_check"),
        Index("ix_push_deliveries_due", "status", "next_attempt_at"),
    )


class Llamada(Base):
    """Sesión de una llamada y sus métricas agregadas."""

    __tablename__ = "llamadas"

    id = Column(BigInteger, Identity(always=False), primary_key=True)
    reserva_id = Column(BigInteger, ForeignKey("reservas.id", ondelete="SET NULL"), nullable=True)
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
        Index("ix_llamadas_telefono_inicio", "telefono", "iniciada_en"),
        Index("ix_llamadas_reserva_id", "reserva_id"),
    )
