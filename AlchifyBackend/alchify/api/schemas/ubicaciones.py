"""Schemas de ubicaciones y mesas de inventario."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from .reservas import MesaInventarioResponse


class UbicacionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    nombre: str
    mesas: list[MesaInventarioResponse]


class MesaInventarioLista(MesaInventarioResponse):
    """Representación pública de una mesa en el inventario."""
