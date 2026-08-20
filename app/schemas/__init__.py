# app/schemas/__init__.py
from app.schemas.auth import (
    LoginRequest, RegisterRequest, GoogleAuthRequest,
    QuickTesterRequest, ProfileUpdateRequest,
    MicrosoftVerifyRequest, AuthResponse, MeResponse,
    TestersResponse, UserPayload, MicrosoftUrlResponse,
    MicrosoftProfileResponse,
)
from app.schemas.ar import SharePointFetchRequest, SharePointFetchResponse

__all__ = [
    "LoginRequest", "RegisterRequest", "GoogleAuthRequest",
    "QuickTesterRequest", "ProfileUpdateRequest",
    "MicrosoftVerifyRequest", "AuthResponse", "MeResponse",
    "TestersResponse", "UserPayload", "MicrosoftUrlResponse",
    "MicrosoftProfileResponse", "SharePointFetchRequest", "SharePointFetchResponse",
]
