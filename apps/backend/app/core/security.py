"""Password hashing (argon2), JWT access/refresh tokens, TOTP 2FA, and secret encryption."""

from __future__ import annotations

import base64
import hashlib
import secrets
import time
import uuid
from typing import Any

import jwt
import pyotp
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from cryptography.fernet import Fernet

from app.core.config import get_settings

_hasher = PasswordHasher()
ALGORITHM = "HS256"


class TokenError(Exception):
    pass


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def _now() -> int:
    return int(time.time())


def create_access_token(user_id: int, role: str, mfa_at: int | None = None) -> str:
    s = get_settings()
    claims: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": _now(),
        "exp": _now() + s.ACCESS_TOKEN_TTL_MIN * 60,
    }
    if mfa_at:
        claims["mfa_at"] = mfa_at
    return jwt.encode(claims, s.SECRET_KEY, algorithm=ALGORITHM)


def create_refresh_token(user_id: int, mfa_at: int | None = None) -> tuple[str, str, int]:
    """Returns (token, jti, exp). The jti is stored server-side so logout can revoke it."""
    s = get_settings()
    jti = uuid.uuid4().hex
    exp = _now() + s.REFRESH_TOKEN_TTL_DAYS * 86400
    claims: dict[str, Any] = {"sub": str(user_id), "type": "refresh", "jti": jti, "iat": _now(), "exp": exp}
    if mfa_at:
        claims["mfa_at"] = mfa_at
    return jwt.encode(claims, s.SECRET_KEY, algorithm=ALGORITHM), jti, exp


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    try:
        claims: dict[str, Any] = jwt.decode(token, get_settings().SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError as e:
        raise TokenError(str(e)) from e
    if claims.get("type") != expected_type:
        raise TokenError("wrong token type")
    return claims


# ── TOTP ──────────────────────────────────────────────
def new_totp_secret() -> str:
    return pyotp.random_base32()


def totp_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name="Super Trading Robot")


def verify_totp(secret: str, code: str) -> bool:
    return bool(secret) and pyotp.TOTP(secret).verify(code.strip(), valid_window=1)


def new_backup_codes(n: int = 8) -> list[str]:
    return [secrets.token_hex(4) for _ in range(n)]


def hash_backup_code(code: str) -> str:
    return hashlib.sha256(code.strip().lower().encode()).hexdigest()


# ── Encryption at rest for broker keys stored in DB ───
def _fernet() -> Fernet:
    key = hashlib.sha256(get_settings().SECRET_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt_secret(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def decrypt_secret(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()


def mask_secret(value: str) -> str:
    if not value:
        return ""
    return value[:3] + "•" * 6 + value[-2:] if len(value) > 8 else "•" * 8
