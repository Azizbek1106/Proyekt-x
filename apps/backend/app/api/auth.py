"""Auth: register, login (+TOTP), refresh rotation, logout, 2FA setup/step-up, profile."""

from __future__ import annotations

import time
from datetime import timedelta
from typing import Any, Literal

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select, update

from app.api.deps import (
    PrincipalDep,
    SessionDep,
    SettingsDep,
    api_error,
    client_ip,
    rate_limit,
)
from app.core.db import AuditLog, RefreshToken, User, utcnow
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_backup_code,
    hash_password,
    new_backup_codes,
    new_totp_secret,
    totp_uri,
    verify_password,
    verify_totp,
)

router = APIRouter(prefix="/auth", tags=["auth"])
MAX_FAILED = 10
LOCK_MINUTES = 15


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    language: Literal["uz", "ru", "en"] = "uz"


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)
    totp_code: str | None = Field(default=None, max_length=16)


class RefreshIn(BaseModel):
    refresh_token: str


class CodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=16)


class ProfileIn(BaseModel):
    language: Literal["uz", "ru", "en"]


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)
    totp_code: str | None = None


def user_dict(u: User) -> dict[str, Any]:
    return {
        "id": u.id,
        "email": u.email,
        "role": u.role,
        "language": u.language,
        "totp_enabled": u.totp_enabled,
        "created_at": int(u.created_at.timestamp()),
    }


async def _issue(session: SessionDep, user: User, mfa_at: int | None) -> dict[str, Any]:
    refresh, jti, exp = create_refresh_token(user.id, mfa_at)
    session.add(RefreshToken(jti=jti, user_id=user.id, expires_at=exp))
    await session.commit()
    return {
        "access_token": create_access_token(user.id, user.role, mfa_at),
        "refresh_token": refresh,
        "token_type": "bearer",
        "user": user_dict(user),
    }


def _check_backup(user: User, code: str) -> bool:
    h = hash_backup_code(code)
    if user.backup_codes and h in user.backup_codes:
        user.backup_codes = [c for c in user.backup_codes if c != h]
        return True
    return False


@router.post("/register", status_code=201, dependencies=[rate_limit(5, 60, "register")])
async def register(
    body: RegisterIn, session: SessionDep, settings: SettingsDep, request: Request
) -> dict[str, Any]:
    count = (await session.execute(select(func.count(User.id)))).scalar_one()
    if count > 0 and not settings.ALLOW_REGISTRATION:
        raise api_error("registration_closed", status.HTTP_403_FORBIDDEN)
    email = body.email.lower()
    if (await session.execute(select(User).where(User.email == email))).scalar_one_or_none():
        raise api_error("email_taken", status.HTTP_409_CONFLICT)
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        language=body.language,
        role="admin" if count == 0 else "viewer",
    )
    session.add(user)
    await session.flush()
    session.add(
        AuditLog(action="register", user_id=user.id, ip=client_ip(request), details={"role": user.role})
    )
    return await _issue(session, user, None)


@router.post("/login", dependencies=[rate_limit(5, 60, "login")])
async def login(body: LoginIn, session: SessionDep, request: Request) -> dict[str, Any]:
    user = (await session.execute(select(User).where(User.email == body.email.lower()))).scalar_one_or_none()
    ip = client_ip(request)
    if user and user.locked_until and user.locked_until > utcnow():
        raise api_error("account_locked", status.HTTP_423_LOCKED, until=user.locked_until.isoformat())
    if user is None or not verify_password(body.password, user.password_hash):
        if user:
            user.failed_logins += 1
            if user.failed_logins >= MAX_FAILED:
                user.locked_until = utcnow() + timedelta(minutes=LOCK_MINUTES)
                user.failed_logins = 0
            session.add(AuditLog(action="login_failed", user_id=user.id, ip=ip))
            await session.commit()
        raise api_error("invalid_credentials", status.HTTP_401_UNAUTHORIZED)
    mfa_at: int | None = None
    if user.totp_enabled:
        if not body.totp_code:
            raise api_error("totp_required", status.HTTP_401_UNAUTHORIZED)
        if not (verify_totp(user.totp_secret or "", body.totp_code) or _check_backup(user, body.totp_code)):
            user.failed_logins += 1
            await session.commit()
            raise api_error("invalid_totp", status.HTTP_401_UNAUTHORIZED)
        mfa_at = int(time.time())
    user.failed_logins = 0
    user.locked_until = None
    session.add(AuditLog(action="login", user_id=user.id, ip=ip))
    return await _issue(session, user, mfa_at)


@router.post("/refresh", dependencies=[rate_limit(30, 60, "refresh")])
async def refresh(body: RefreshIn, session: SessionDep) -> dict[str, Any]:
    try:
        claims = decode_token(body.refresh_token, "refresh")
    except TokenError as e:
        raise api_error("invalid_token", status.HTTP_401_UNAUTHORIZED) from e
    row = await session.get(RefreshToken, claims["jti"])
    if row is None or row.revoked:
        # token reuse after rotation → revoke the whole family (stolen token defence)
        await session.execute(
            update(RefreshToken).where(RefreshToken.user_id == int(claims["sub"])).values(revoked=True)
        )
        await session.commit()
        raise api_error("invalid_token", status.HTTP_401_UNAUTHORIZED)
    row.revoked = True
    user = await session.get(User, int(claims["sub"]))
    if user is None:
        raise api_error("invalid_token", status.HTTP_401_UNAUTHORIZED)
    return await _issue(session, user, claims.get("mfa_at"))


@router.post("/logout")
async def logout(body: RefreshIn, session: SessionDep) -> dict[str, bool]:
    try:
        claims = decode_token(body.refresh_token, "refresh")
    except TokenError:
        return {"ok": True}
    row = await session.get(RefreshToken, claims["jti"])
    if row:
        row.revoked = True
        await session.commit()
    return {"ok": True}


@router.post("/logout-all")
async def logout_all(p: PrincipalDep, session: SessionDep) -> dict[str, bool]:
    await session.execute(update(RefreshToken).where(RefreshToken.user_id == p.id).values(revoked=True))
    session.add(AuditLog(action="logout_all", user_id=p.id))
    await session.commit()
    return {"ok": True}


@router.get("/me")
async def me(p: PrincipalDep) -> dict[str, Any]:
    mfa_at = int(p.claims.get("mfa_at") or 0)
    return {**user_dict(p.user), "mfa_at": mfa_at or None}


@router.patch("/me")
async def update_me(body: ProfileIn, p: PrincipalDep, session: SessionDep) -> dict[str, Any]:
    user = await session.get(User, p.id)
    assert user is not None
    user.language = body.language
    await session.commit()
    return user_dict(user)


@router.post("/password", dependencies=[rate_limit(5, 300, "password")])
async def change_password(body: PasswordIn, p: PrincipalDep, session: SessionDep) -> dict[str, bool]:
    user = await session.get(User, p.id)
    assert user is not None
    if not verify_password(body.current_password, user.password_hash):
        raise api_error("invalid_credentials", status.HTTP_401_UNAUTHORIZED)
    if user.totp_enabled and not verify_totp(user.totp_secret or "", body.totp_code or ""):
        raise api_error("invalid_totp", status.HTTP_401_UNAUTHORIZED)
    user.password_hash = hash_password(body.new_password)
    await session.execute(update(RefreshToken).where(RefreshToken.user_id == p.id).values(revoked=True))
    session.add(AuditLog(action="password_changed", user_id=p.id))
    await session.commit()
    return {"ok": True}


@router.post("/2fa/setup")
async def setup_2fa(p: PrincipalDep, session: SessionDep) -> dict[str, str]:
    user = await session.get(User, p.id)
    assert user is not None
    if user.totp_enabled:
        raise api_error("2fa_already_enabled")
    user.totp_secret = new_totp_secret()
    await session.commit()
    return {"secret": user.totp_secret, "otpauth_uri": totp_uri(user.totp_secret, user.email)}


@router.post("/2fa/enable", dependencies=[rate_limit(10, 60, "2fa")])
async def enable_2fa(body: CodeIn, p: PrincipalDep, session: SessionDep) -> dict[str, Any]:
    user = await session.get(User, p.id)
    assert user is not None
    if not user.totp_secret or not verify_totp(user.totp_secret, body.code):
        raise api_error("invalid_totp")
    codes = new_backup_codes()
    user.totp_enabled = True
    user.backup_codes = [hash_backup_code(c) for c in codes]
    session.add(AuditLog(action="2fa_enabled", user_id=p.id))
    tokens = await _issue(session, user, int(time.time()))
    return {**tokens, "backup_codes": codes}


@router.post("/2fa/disable", dependencies=[rate_limit(10, 60, "2fa")])
async def disable_2fa(body: CodeIn, p: PrincipalDep, session: SessionDep) -> dict[str, bool]:
    user = await session.get(User, p.id)
    assert user is not None
    if not user.totp_enabled or not verify_totp(user.totp_secret or "", body.code):
        raise api_error("invalid_totp")
    user.totp_enabled, user.totp_secret, user.backup_codes = False, None, None
    session.add(AuditLog(action="2fa_disabled", user_id=p.id))
    await session.commit()
    return {"ok": True}


@router.post("/2fa/verify", dependencies=[rate_limit(10, 60, "2fa")])
async def verify_2fa(body: CodeIn, p: PrincipalDep, session: SessionDep) -> dict[str, Any]:
    """Step-up: returns tokens whose mfa_at = now (needed for real-money actions)."""
    user = await session.get(User, p.id)
    assert user is not None
    if not user.totp_enabled or not verify_totp(user.totp_secret or "", body.code):
        raise api_error("invalid_totp", status.HTTP_401_UNAUTHORIZED)
    return await _issue(session, user, int(time.time()))
