"""
JWT creation & verification and bcrypt helpers.
Mirrors the generateJWT / verifyJWTToken / bcrypt logic in server.ts.
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from jose import JWTError, jwt

from app.config import settings

ALGORITHM = "HS256"


def create_access_token(
    data: dict[str, Any],
    expires_delta: Optional[timedelta] = None,
) -> str:
    """
    Create a signed JWT token.

    Args:
        data: Payload data to encode (e.g. sub, email, name, role...).
        expires_delta: Custom expiry. Defaults to JWT_EXPIRES_DAYS from settings.

    Returns:
        Encoded JWT string.
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(days=settings.jwt_expires_days)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.jwt_secret, algorithm=ALGORITHM)


def verify_token(token: str) -> Optional[dict]:
    """
    Verify and decode a JWT token.

    Returns:
        Decoded payload dict, or None if invalid / expired.
    """
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


def build_jwt_payload(user) -> dict:
    """
    Build the standard JWT payload from a StoredUser.
    Mirrors the generateJWT() helper in server.ts.
    """
    return {
        "sub": user.id,
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "department": user.department,
        "division": user.division or "ERS",
        "avatarUrl": user.avatar_url,
    }
