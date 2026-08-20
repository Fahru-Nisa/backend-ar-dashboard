"""
Request & Response schemas for authentication endpoints.
"""
from typing import Optional
from pydantic import BaseModel, EmailStr, Field


# ─────────────────────────────────────────────────────────────────────────────
# Request Schemas
# ─────────────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    email: str = Field(..., example="makalalagfajrikun@gmail.com")
    password: Optional[str] = Field(None, example="TelkomAR2026!")


class RegisterRequest(BaseModel):
    email: str = Field(..., example="user@telkom.co.id")
    password: str = Field(..., min_length=6, example="TelkomAR2026!")
    name: str = Field(..., min_length=2, example="Fajri Makalalag")
    role: Optional[str] = "Finance AR Specialist"
    department: Optional[str] = "Divisi Finance & Collection Enterprise Telkom"
    division: Optional[str] = "ERS"


class GoogleAuthRequest(BaseModel):
    email: str
    name: Optional[str] = None
    photo_url: Optional[str] = None
    division: Optional[str] = None


class QuickTesterRequest(BaseModel):
    role_key: Optional[str] = None  # "lead" | "auditor" | None (default)


class ProfileUpdateRequest(BaseModel):
    email: str
    name: Optional[str] = None
    role: Optional[str] = None
    department: Optional[str] = None
    division: Optional[str] = None


class MicrosoftVerifyRequest(BaseModel):
    token: str


# ─────────────────────────────────────────────────────────────────────────────
# Response Schemas
# ─────────────────────────────────────────────────────────────────────────────

class UserPayload(BaseModel):
    id: str
    email: str
    name: str
    role: str
    department: str
    division: Optional[str] = "ERS"
    avatar_url: str
    auth_provider: str = "jwt"

    class Config:
        populate_by_name = True


class AuthResponse(BaseModel):
    success: bool = True
    message: str
    token: str
    user: UserPayload


class MeResponse(BaseModel):
    success: bool = True
    user: dict  # JWT decoded payload


class TestersResponse(BaseModel):
    success: bool = True
    count: int
    testers: list


class MicrosoftUrlResponse(BaseModel):
    success: bool = True
    auth_url: str
    redirect_uri: str
    client_id: str
    tenant_id: str


class MicrosoftProfileResponse(BaseModel):
    success: bool = True
    user: dict
