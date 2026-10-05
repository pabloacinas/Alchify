"""Contrato HTTP de autenticación."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AuthModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class LoginRequest(AuthModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)
    client_type: Literal["web", "native"] = "web"


class RefreshRequest(AuthModel):
    refresh_token: str | None = None
    client_type: Literal["web", "native"] = "web"


class ChangePasswordRequest(AuthModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=10, max_length=200)


class UpdateAvatarRequest(AuthModel):
    avatar_base64: str | None = None


class UserResponse(BaseModel):
    id: int
    username: str
    active: bool
    avatar_base64: str | None = None
    service_mode: Literal["complete", "integrated"]
    reservas_requieren_confirmacion: bool = False
    capabilities: dict[str, bool]


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    refresh_token: str | None = None
    user: UserResponse
