"""Casos de uso de autenticación con sesiones rotatorias."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update

from alchify_clinics.auth.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from alchify_clinics.config import Config
from alchify_clinics.clinic.confirmation import confirmation_required
from alchify_clinics.database.engine import get_db_session
from alchify_clinics.database.models import AppUser, RefreshSession


class AuthenticationError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 401):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class AuthService:
    MAX_ATTEMPTS = 5
    LOCK_MINUTES = 15

    @staticmethod
    def _public_user(user: AppUser, session=None) -> dict:
        integrated = Config.ALCHIFY_MODE == "integrated"
        return {
            "id": int(user.id),
            "username": user.username,
            "active": bool(user.active),
            "avatar_base64": user.avatar_base64,
            "service_mode": Config.ALCHIFY_MODE,
            "citas_requieren_confirmacion": confirmation_required(session),
            "capabilities": {
                "requests": not integrated,
                "appointments": not integrated,
                "availability": not integrated,
                "analytics": not integrated,
            },
        }

    def login(self, username: str, password: str) -> dict:
        username = username.strip().lower()
        now = datetime.now(timezone.utc)
        deferred_error: AuthenticationError | None = None
        result: dict | None = None
        with get_db_session() as session:
            user = session.execute(
                select(AppUser).where(
                    AppUser.clinic_id == Config.CLINIC_ID,
                    AppUser.username == username,
                )
            ).scalar_one_or_none()
            if user is None or not user.active:
                raise AuthenticationError(
                    "credenciales_invalidas", "Usuario o contraseña incorrectos."
                )
            locked_until = user.locked_until
            if locked_until and locked_until > now:
                raise AuthenticationError(
                    "cuenta_bloqueada",
                    "Demasiados intentos. Inténtalo de nuevo más tarde.",
                    429,
                )
            if not verify_password(password, user.password_hash):
                user.failed_login_attempts += 1
                if user.failed_login_attempts >= self.MAX_ATTEMPTS:
                    user.locked_until = now + timedelta(minutes=self.LOCK_MINUTES)
                    user.failed_login_attempts = 0
                deferred_error = AuthenticationError(
                    "credenciales_invalidas",
                    "Usuario o contraseña incorrectos.",
                )
            else:
                user.failed_login_attempts = 0
                user.locked_until = None
                refresh_token = create_refresh_token()
                session.add(
                    RefreshSession(
                        clinic_id=Config.CLINIC_ID,
                        user_id=user.id,
                        token_hash=hash_refresh_token(refresh_token),
                        expires_at=now + timedelta(hours=Config.AUTH_REFRESH_HOURS),
                    )
                )
                access_token, expires_in = create_access_token(
                    user_id=user.id, username=user.username, clinic_id=Config.CLINIC_ID
                )
                result = {
                    "access_token": access_token,
                    "expires_in": expires_in,
                    "refresh_token": refresh_token,
                    "user": self._public_user(user, session),
                }
        if deferred_error:
            raise deferred_error
        assert result is not None
        return result

    def refresh(self, raw_token: str) -> dict:
        now = datetime.now(timezone.utc)
        token_hash = hash_refresh_token(raw_token)
        with get_db_session() as session:
            refresh_session = session.execute(
                select(RefreshSession)
                .where(
                    RefreshSession.clinic_id == Config.CLINIC_ID,
                    RefreshSession.token_hash == token_hash,
                )
                .with_for_update()
            ).scalar_one_or_none()
            if (
                refresh_session is None
                or refresh_session.revoked_at is not None
                or refresh_session.expires_at <= now
            ):
                raise AuthenticationError("sesion_invalida", "La sesión ha caducado.")
            user = session.get(AppUser, refresh_session.user_id)
            if user is None or not user.active:
                raise AuthenticationError("sesion_invalida", "La sesión ha caducado.")

            refresh_session.revoked_at = now
            refresh_session.last_used_at = now
            new_refresh = create_refresh_token()
            session.add(
                RefreshSession(
                    clinic_id=Config.CLINIC_ID,
                    user_id=user.id,
                    token_hash=hash_refresh_token(new_refresh),
                    expires_at=now + timedelta(hours=Config.AUTH_REFRESH_HOURS),
                )
            )
            access_token, expires_in = create_access_token(
                user_id=user.id, username=user.username, clinic_id=Config.CLINIC_ID
            )
            return {
                "access_token": access_token,
                "expires_in": expires_in,
                "refresh_token": new_refresh,
                "user": self._public_user(user, session),
            }

    def logout(self, raw_token: str | None) -> None:
        if not raw_token:
            return
        with get_db_session() as session:
            session.execute(
                update(RefreshSession)
                .where(
                    RefreshSession.clinic_id == Config.CLINIC_ID,
                    RefreshSession.token_hash == hash_refresh_token(raw_token),
                    RefreshSession.revoked_at.is_(None),
                )
                .values(revoked_at=datetime.now(timezone.utc))
            )

    def change_password(
        self, user_id: int, current_password: str, new_password: str
    ) -> None:
        with get_db_session() as session:
            user = session.get(AppUser, user_id)
            if user is None or not verify_password(
                current_password, user.password_hash
            ):
                raise AuthenticationError(
                    "credenciales_invalidas",
                    "La contraseña actual no es correcta.",
                    400,
                )
            user.password_hash = hash_password(new_password)
            session.execute(
                update(RefreshSession)
                .where(
                    RefreshSession.clinic_id == Config.CLINIC_ID,
                    RefreshSession.user_id == user_id,
                    RefreshSession.revoked_at.is_(None),
                )
                .values(revoked_at=datetime.now(timezone.utc))
            )

    def get_user(self, user_id: int) -> dict:
        with get_db_session() as session:
            user = session.get(AppUser, user_id)
            if user is None:
                raise AuthenticationError(
                    "usuario_no_encontrado", "El usuario no existe.", 404
                )
            return self._public_user(user, session)

    def update_avatar(self, user_id: int, avatar_base64: str | None) -> None:
        with get_db_session() as session:
            user = session.get(AppUser, user_id)
            if user is None:
                raise AuthenticationError(
                    "usuario_no_encontrado", "El usuario no existe.", 404
                )
            user.avatar_base64 = avatar_base64
