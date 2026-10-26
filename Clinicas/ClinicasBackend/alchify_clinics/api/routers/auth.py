"""Endpoints de sesión para la aplicación operativa."""

from fastapi import APIRouter, Cookie, Depends, Response, status

from alchify_clinics.api.dependencies import UserContext, get_user_context
from alchify_clinics.api.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
    UserResponse,
    UpdateAvatarRequest,
)
from alchify_clinics.auth.service import AuthService
from alchify_clinics.config import Config


router = APIRouter(prefix="/auth", tags=["Autenticación"])
COOKIE_NAME = "alchify_clinics_refresh"
COOKIE_PATH = "/api/v1/auth"


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=Config.AUTH_REFRESH_HOURS * 3600,
        httponly=True,
        secure=Config.AUTH_COOKIE_SECURE,
        samesite="strict",
        path=COOKIE_PATH,
    )


def _token_response(result: dict, client_type: str) -> TokenResponse:
    return TokenResponse(
        access_token=result["access_token"],
        expires_in=result["expires_in"],
        refresh_token=result["refresh_token"] if client_type == "native" else None,
        user=result["user"],
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, response: Response) -> TokenResponse:
    result = AuthService().login(payload.username, payload.password)
    if payload.client_type == "web":
        _set_refresh_cookie(response, result["refresh_token"])
    return _token_response(result, payload.client_type)


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    payload: RefreshRequest,
    response: Response,
    cookie_token: str | None = Cookie(default=None, alias=COOKIE_NAME),
) -> TokenResponse:
    raw_token = (
        payload.refresh_token if payload.client_type == "native" else cookie_token
    )
    if not raw_token:
        from alchify_clinics.auth.service import AuthenticationError

        raise AuthenticationError("sesion_invalida", "La sesión ha caducado.")
    result = AuthService().refresh(raw_token)
    if payload.client_type == "web":
        _set_refresh_cookie(response, result["refresh_token"])
    return _token_response(result, payload.client_type)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    response: Response,
    payload: RefreshRequest | None = None,
    cookie_token: str | None = Cookie(default=None, alias=COOKIE_NAME),
) -> None:
    client_type = payload.client_type if payload else "web"
    raw_token = (
        payload.refresh_token if payload and client_type == "native" else cookie_token
    )
    AuthService().logout(raw_token)
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH)


@router.get("/me", response_model=UserResponse)
def me(context: UserContext = Depends(get_user_context)) -> dict:
    return AuthService().get_user(int(context.subject))


@router.patch("/me/avatar", status_code=status.HTTP_204_NO_CONTENT)
def update_avatar(
    payload: UpdateAvatarRequest, context: UserContext = Depends(get_user_context)
) -> None:
    AuthService().update_avatar(int(context.subject), payload.avatar_base64)


@router.post("/cambiar-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: ChangePasswordRequest, context: UserContext = Depends(get_user_context)
) -> None:
    AuthService().change_password(
        int(context.subject), payload.current_password, payload.new_password
    )
