"""Contratos independientes de mesas, capacidad y políticas de reservas."""
import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PedidoError(Exception):
    def __init__(self, code, message, status=400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def euros_centimos(value):
    raw = str(value or "0").strip() or "0"
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", raw):
        raise ValueError("El importe debe ser no negativo, con hasta dos decimales y punto decimal.")
    result = int(Decimal(raw) * 100)
    if result > 2_147_483_647:
        raise ValueError("El importe es demasiado grande.")
    return result


def dinero(centimos):
    return f"{int(centimos) // 100},{int(centimos) % 100:02d} €"


class PedidoModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ProductoEntrada(PedidoModel):
    nombre: str = Field(min_length=1, max_length=200)
    descripcion: str = Field(default="", max_length=500)
    aliases: list[str] = Field(default_factory=list, max_length=20)
    precio_centimos: int = Field(ge=0, le=2_147_483_647, strict=True)
    activo: bool = True
    disponible_para_pedidos: bool = False
    version: int | None = Field(default=None, ge=1)


class Direccion(PedidoModel):
    via_numero: str = Field(min_length=2, max_length=300)
    localidad: str = Field(min_length=2, max_length=120)
    codigo_postal: str = Field(min_length=3, max_length=20)
    piso_puerta: str = Field(default="", max_length=120)
    indicaciones: str = Field(default="", max_length=500)


class LineaEntrada(PedidoModel):
    producto_id: int = Field(ge=1, strict=True)
    cantidad: int = Field(ge=1, le=10000, strict=True)
    notas: str = Field(default="", max_length=500)


class PedidoEntrada(PedidoModel):
    modalidad: Literal["recogida", "domicilio"]
    nombre: str = Field(min_length=1, max_length=200)
    telefono: str = Field(min_length=9, max_length=32)
    forma_pago: Literal["efectivo", "tarjeta"]
    direccion: Direccion | None = None
    lineas: list[LineaEntrada] = Field(min_length=1, max_length=100)


class AccionPedido(PedidoModel):
    version: int = Field(ge=1)
