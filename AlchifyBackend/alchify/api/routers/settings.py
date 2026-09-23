"""Ajustes consultables y documentos del restaurante autenticado."""

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field

from alchify.api.dependencies import UserContext, get_user_context
from alchify.api.errors import ERROR_RESPONSES
from alchify.config import Config
from alchify.restaurant.documents import (
    create_document, delete_document, get_document, list_documents, update_document,
)
from alchify.restaurant.runtime import get_restaurant_config


router = APIRouter(tags=["Ajustes"])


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


@router.get("/ajustes", responses=ERROR_RESPONSES)
def settings(_context: UserContext = Depends(get_user_context)) -> dict:
    restaurant = get_restaurant_config()
    return {
        "restaurant": {
            "name": restaurant.name,
            "timezone": restaurant.timezone,
            "contact_email": restaurant.contact_email,
            "reservation_duration_minutes": restaurant.reservation_duration_minutes,
            "max_party_size": restaurant.max_party_size,
        },
        "assistant": {
            "voice": Config.LIVE_VOICE_NAME,
            "greeting_mode": "dynamic" if Config.SALUDO_GRABACION else "prerecorded",
            "transfer_phone": Config.TRANSFER_PHONE_NUMBER or None,
            "transfer_enabled": Config.TRANSFER_ENABLED,
        },
    }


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
