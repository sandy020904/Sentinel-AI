import hashlib
import re
import secrets
from datetime import timedelta
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from ..database.base import utc_now

password_hasher = PasswordHasher()
DUMMY_PASSWORD_HASH = password_hasher.hash(secrets.token_urlsafe(32))
JWT_ISSUER = "sentinel-ai"
JWT_AUDIENCE = "sentinel-admin"
KEY_PATTERN = re.compile(r"(snt_live_[a-f0-9]{32})\.[A-Za-z0-9_-]{43}", re.ASCII)


def verify_password(encoded: str, password: str) -> bool:
    try:
        return password_hasher.verify(encoded, password)
    except (InvalidHashError, VerifyMismatchError):
        return False


def issue_token(administrator_id: UUID, secret: str, lifetime_seconds: int) -> str:
    now = utc_now()
    return jwt.encode(
        {
            "sub": str(administrator_id),
            "iat": now,
            "exp": now + timedelta(seconds=lifetime_seconds),
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
        },
        secret,
        algorithm="HS256",
    )


def read_token(token: str, secret: str) -> UUID:
    claims = jwt.decode(
        token, secret, algorithms=["HS256"], issuer=JWT_ISSUER, audience=JWT_AUDIENCE,
        options={"require": ["sub", "iat", "exp", "iss", "aud"]},
    )
    return UUID(claims["sub"])


def key_digest(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("ascii")).hexdigest()


def generate_key() -> tuple[str, str, str]:
    prefix = f"snt_live_{secrets.token_hex(16)}"
    plaintext = f"{prefix}.{secrets.token_urlsafe(32)}"
    return prefix, plaintext, key_digest(plaintext)
