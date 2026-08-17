from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, Boolean, BigInteger, DateTime,
    ForeignKey, CheckConstraint, Index, func, text, PrimaryKeyConstraint, Computed, Identity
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
    codigo_confirmacion = Column(String, nullable=False, unique=True)
    creado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actualizado_en = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("fin > inicio", name="reservas_fin_mayor_inicio"),
        CheckConstraint("personas > 0", name="reservas_personas_check"),
        CheckConstraint("estado IN ('confirmada', 'cancelada')", name="reservas_estado_check"),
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
