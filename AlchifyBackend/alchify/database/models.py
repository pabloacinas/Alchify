from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, Boolean, BigInteger, DateTime, Text,
    ForeignKey, CheckConstraint, Index, func, text, PrimaryKeyConstraint, Computed, Identity, Numeric
)
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.dialects.postgresql import TSTZRANGE, ExcludeConstraint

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
    log_crudo = Column(Text, nullable=True)
    log_real = Column(Text, nullable=True)
    latencia_saludo_inicial_s = Column(Numeric(10, 2), nullable=True)
    latencia_media_turno_s = Column(Numeric(10, 2), nullable=True)
    latencia_min_turno_s = Column(Numeric(10, 2), nullable=True)
    latencia_max_turno_s = Column(Numeric(10, 2), nullable=True)
    numero_turnos = Column(Integer, nullable=False, server_default=text("0"))

    __table_args__ = (
        CheckConstraint(
            "estado IN ('en_curso', 'completada', 'error', 'abandonada')",
            name="llamadas_estado_check",
        ),
        CheckConstraint("numero_turnos >= 0", name="llamadas_numero_turnos_check"),
        Index("ix_llamadas_telefono_inicio", "telefono", "iniciada_en"),
        Index("ix_llamadas_reserva_id", "reserva_id"),
    )
