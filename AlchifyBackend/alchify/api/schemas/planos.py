"""Floor-plan geometry is independent of availability and reservation schemas."""
from pydantic import BaseModel, ConfigDict, Field


class PlanoPosicion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pk: int = Field(ge=1)
    x: float = Field(ge=0, allow_inf_nan=False)
    y: float = Field(ge=0, allow_inf_nan=False)


class PlanoGuardar(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=0)
    ancho: int = Field(ge=400, le=10000)
    alto: int = Field(ge=400, le=10000)
    posiciones: list[PlanoPosicion] = Field(max_length=1000)
    quitar_fondo: bool = False


class PlanoResponse(BaseModel):
    ubicacion_id: str
    version: int
    ancho: int
    alto: int
    posiciones: list[PlanoPosicion]
    tiene_fondo: bool
