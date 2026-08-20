"""
Pydantic models for User data — mirrors StoredUser & UserAccount interfaces in types.ts.
"""
from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field


class StoredUser(BaseModel):
    """Internal user record stored in the in-memory database."""
    id: str
    email: str
    password_hash: str
    name: str
    role: str = "Finance AR Specialist"
    department: str = "Divisi Finance & Collection Enterprise Telkom"
    division: Optional[str] = "ERS"
    avatar_url: str = ""
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class UserPublic(BaseModel):
    """Public-facing user representation (no password_hash)."""
    id: str
    email: str
    name: str
    role: str
    department: str
    division: Optional[str] = "ERS"
    avatar_url: str
    auth_provider: str = "jwt"

    @classmethod
    def from_stored(cls, user: StoredUser, auth_provider: str = "jwt") -> "UserPublic":
        return cls(
            id=user.id,
            email=user.email,
            name=user.name,
            role=user.role,
            department=user.department,
            division=user.division or "ERS",
            avatar_url=user.avatar_url,
            auth_provider=auth_provider,
        )
