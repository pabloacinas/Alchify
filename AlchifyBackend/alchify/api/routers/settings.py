"""Ajustes consultables y documentos del restaurante autenticado."""

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field

from alchify.api.dependencies import UserContext, get_user_context, require_complete_mode
from alchify.api.errors import ERROR_RESPONSES
from alchify.config import Config
from alchify.restaurant.documents import (
    create_document, delete_document, get_document, list_documents, update_document,
)
from alchify.restaurant.settings import (
    assistant_settings, general_settings, update_general_settings, table_settings, update_table_settings,
)


router = APIRouter(tags=["Ajustes"])


class TableSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    numeracion_por_zona: bool


@router.get("/ajustes/mesas", response_model=TableSettings, responses=ERROR_RESPONSES)
def get_table_settings(_mode=Depends(require_complete_mode), _context=Depends(get_user_context)):
    return table_settings()


@router.patch("/ajustes/mesas", response_model=TableSettings, responses=ERROR_RESPONSES)
def edit_table_settings(payload: TableSettings, _mode=Depends(require_complete_mode), context=Depends(get_user_context)):
    return update_table_settings(payload.numeracion_por_zona, username=context.username or "restaurant")


class DocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(min_length=5, max_length=84)
    content: str = Field(min_length=1, max_length=100_000)


class DocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=100_000)
    version: str = Field(pattern=r"^[a-f0-9]{64}$")


class DocumentDelete(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str = Field(pattern=r"^[a-f0-9]{64}$")


class RestaurantSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=160)
    timezone: str = Field(min_length=1, max_length=64)
    contact_email: str = Field(min_length=3, max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    reservation_duration_minutes: int = Field(ge=1, le=1440)
    max_party_size: int = Field(ge=1, le=1000)


@router.get("/ajustes", responses=ERROR_RESPONSES)
def settings(_context: UserContext = Depends(get_user_context)) -> dict:
    return {
        "restaurant": general_settings(),
        "reservation_duration_locked": False,
        "assistant": assistant_settings(),
    }


@router.put("/ajustes/restaurante", responses=ERROR_RESPONSES)
def edit_restaurant_settings(payload: RestaurantSettingsUpdate, _context: UserContext = Depends(get_user_context)) -> dict:
    return update_general_settings(payload.model_dump())


@router.get("/documentos", responses=ERROR_RESPONSES)
def documents(_context: UserContext = Depends(get_user_context)) -> list[dict]:
    return list_documents()


@router.get("/documentos/{document_id}", responses=ERROR_RESPONSES)
def document(document_id: int, _context: UserContext = Depends(get_user_context)) -> dict:
    return get_document(document_id)


@router.post("/documentos", status_code=status.HTTP_201_CREATED, responses=ERROR_RESPONSES)
def add_document(payload: DocumentCreate, _context: UserContext = Depends(get_user_context)) -> dict:
    return create_document(payload.filename, payload.content)


@router.put("/documentos/{document_id}", responses=ERROR_RESPONSES)
def edit_document(document_id: int, payload: DocumentUpdate, _context: UserContext = Depends(get_user_context)) -> dict:
    return update_document(document_id, payload.content, payload.version)


@router.delete("/documentos/{document_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERROR_RESPONSES)
def remove_document(document_id: int, payload: DocumentDelete, _context: UserContext = Depends(get_user_context)) -> Response:
    delete_document(document_id, payload.version)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
