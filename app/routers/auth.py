"""
Authentication router — all /api/auth/* endpoints.
Mirrors every auth route in server.ts exactly.
"""
import math
import random
import string
from datetime import datetime, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings
from app.core.rate_limiter import limiter, AUTH_LIMIT
from app.core.security import build_jwt_payload, create_access_token, verify_token
from app.database import (
    get_user,
    hash_password,
    list_users,
    set_user,
    user_count,
    user_exists,
    verify_password,
)
from app.models.user import StoredUser, UserPublic
from app.schemas.auth import (
    AuthResponse,
    GoogleAuthRequest,
    LoginRequest,
    MeResponse,
    MicrosoftProfileResponse,
    MicrosoftUrlResponse,
    MicrosoftVerifyRequest,
    ProfileUpdateRequest,
    QuickTesterRequest,
    RegisterRequest,
    TestersResponse,
    UserPayload,
)

router = APIRouter(tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False)


# ─────────────────────────────────────────────────────────────────────────────
# Helper: build UserPayload from StoredUser
# ─────────────────────────────────────────────────────────────────────────────
def _user_payload(user: StoredUser, auth_provider: str = "jwt") -> UserPayload:
    return UserPayload(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role,
        department=user.department,
        division=user.division or "ERS",
        avatar_url=user.avatar_url,
        auth_provider=auth_provider,
    )


def _rand_id(prefix: str = "usr") -> str:
    ts = int(datetime.now(timezone.utc).timestamp() * 1000)
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=4))
    return f"{prefix}-{ts}-{suffix}"


def _name_from_email(email: str) -> str:
    local = email.split("@")[0]
    return " ".join(w.capitalize() for w in local.replace(".", " ").replace("_", " ").replace("-", " ").split())


# ─────────────────────────────────────────────────────────────────────────────
# POST /api/auth/login
# Mirrors: app.post("/api/auth/login", authRateLimiter, ...)
# ─────────────────────────────────────────────────────────────────────────────
@router.post("/login", response_model=AuthResponse, summary="Login with email & password → JWT")
@limiter.limit(AUTH_LIMIT)
async def login(request: Request, body: LoginRequest):
    if not body.email:
        raise HTTPException(status_code=400, detail="Email wajib diisi.")

    clean_email = body.email.strip().lower()
    user = get_user(clean_email)

    if not user:
        # Dynamic user creation for seamless tester experience
        generated_name = _name_from_email(clean_email)
        pwd_hash = hash_password(body.password or "TelkomAR2026!")
        user = StoredUser(
            id=_rand_id(),
            email=clean_email,
            password_hash=pwd_hash,
            name=generated_name,
            role="Finance AR Specialist",
            department="Divisi Finance & Collection Enterprise Telkom",
            avatar_url=f"https://api.dicebear.com/7.x/bottts/svg?seed={clean_email}",
        )
        set_user(user)
    elif body.password:
        # Validate password if provided
        accepted_demo = body.password in ("TelkomAR2026!", "admin123", "password")
        if not accepted_demo and not verify_password(body.password, user.password_hash):
            raise HTTPException(
                status_code=401,
                detail="Kata sandi yang dimasukkan tidak sesuai. Silakan periksa kembali.",
            )

    token = create_access_token(build_jwt_payload(user))
    return AuthResponse(
        success=True,
        message=f"Selamat datang, {user.name}! Sesi JWT berhasil dibuat.",
        token=token,
        user=_user_payload(user, "jwt"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# POST /api/auth/register
# ─────────────────────────────────────────────────────────────────────────────
@router.post("/register", response_model=AuthResponse, status_code=201, summary="Register new user → JWT")
@limiter.limit(AUTH_LIMIT)
async def register(request: Request, body: RegisterRequest):
    clean_email = body.email.strip().lower()

    if user_exists(clean_email):
        raise HTTPException(
            status_code=409,
            detail="Alamat email ini sudah terdaftar. Silakan login langsung menggunakan email ini.",
        )

    pwd_hash = hash_password(body.password)
    new_user = StoredUser(
        id=_rand_id(),
        email=clean_email,
        password_hash=pwd_hash,
        name=body.name.strip(),
        role=body.role or "Finance AR Specialist",
        department=body.department or "Divisi Finance & Collection Enterprise Telkom",
        division=body.division or "ERS",
        avatar_url=f"https://api.dicebear.com/7.x/bottts/svg?seed={clean_email}",
    )
    set_user(new_user)
    token = create_access_token(build_jwt_payload(new_user))

    return AuthResponse(
        success=True,
        message="Pendaftaran akun berhasil! Sesi JWT mandiri telah diterbitkan.",
        token=token,
        user=_user_payload(new_user, "jwt"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# POST /api/auth/google
# ─────────────────────────────────────────────────────────────────────────────
@router.post("/google", response_model=AuthResponse, summary="Google OAuth → JWT")
@limiter.limit(AUTH_LIMIT)
async def google_auth(request: Request, body: GoogleAuthRequest):
    if not body.email:
        raise HTTPException(status_code=400, detail="Email Google diperlukan.")

    clean_email = body.email.strip().lower()
    user = get_user(clean_email)

    resolved_name = body.name or _name_from_email(clean_email)
    resolved_avatar = body.photo_url or f"https://api.dicebear.com/7.x/bottts/svg?seed={clean_email}"
    resolved_division = body.division or (user.division if user else "ERS")

    if not user:
        pwd_hash = hash_password("GoogleOAuth2026!")
        user = StoredUser(
            id=_rand_id("usr-google"),
            email=clean_email,
            password_hash=pwd_hash,
            name=resolved_name,
            role="Finance AR Specialist",
            department="Divisi Finance & Collection Enterprise Telkom",
            division=resolved_division,
            avatar_url=resolved_avatar,
        )
    else:
        if body.name:
            user = user.model_copy(update={"name": body.name})
        if body.photo_url:
            user = user.model_copy(update={"avatar_url": body.photo_url})
        if body.division:
            user = user.model_copy(update={"division": body.division})

    set_user(user)
    token = create_access_token(build_jwt_payload(user))

    return AuthResponse(
        success=True,
        message=f"Berhasil masuk dengan akun Google: {user.name} ({user.email})",
        token=token,
        user=_user_payload(user, "google"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# POST /api/auth/quick-tester
# ─────────────────────────────────────────────────────────────────────────────
@router.post("/quick-tester", response_model=AuthResponse, summary="1-click demo login for testers")
@limiter.limit(AUTH_LIMIT)
async def quick_tester(request: Request, body: QuickTesterRequest):
    target_email = "makalalagfajrikun@gmail.com"
    if body.role_key == "lead":
        target_email = "tester.lead@telkom.co.id"
    elif body.role_key == "auditor":
        target_email = "tester.auditor@telkom.co.id"

    user = get_user(target_email) or get_user("makalalagfajrikun@gmail.com")
    if not user:
        raise HTTPException(status_code=500, detail="Default tester user not found.")

    token = create_access_token(build_jwt_payload(user))
    return AuthResponse(
        success=True,
        message=f"Login cepat sebagai {user.name} berhasil. Token JWT aktif & sesi terisolasi.",
        token=token,
        user=_user_payload(user, "jwt"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# GET /api/auth/me  — requires Bearer token
# ─────────────────────────────────────────────────────────────────────────────
@router.get("/me", summary="Verify current JWT session")
async def get_me(credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme)):
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=401,
            detail="Akses ditolak: Token otentikasi JWT tidak ditemukan atau tidak valid.",
        )
    payload = verify_token(credentials.credentials)
    if not payload:
        raise HTTPException(
            status_code=401,
            detail="Sesi Anda telah kedaluwarsa atau token JWT tidak valid. Silakan login kembali.",
        )
    return {"success": True, "user": payload}


# ─────────────────────────────────────────────────────────────────────────────
# PUT /api/auth/profile
# ─────────────────────────────────────────────────────────────────────────────
@router.put("/profile", response_model=AuthResponse, summary="Update user profile → new JWT")
async def update_profile(body: ProfileUpdateRequest):
    if not body.email:
        raise HTTPException(status_code=400, detail="Email wajib disertakan.")

    clean_email = body.email.strip().lower()
    user = get_user(clean_email)

    if not user:
        # Create a new user on the fly
        from app.database import DEFAULT_PASSWORD_HASH
        user = StoredUser(
            id=_rand_id(),
            email=clean_email,
            password_hash=DEFAULT_PASSWORD_HASH,
            name=body.name or _name_from_email(clean_email),
            role=body.role or "Finance AR Specialist",
            department=body.department or "Divisi Finance & Collection Enterprise Telkom",
            division=body.division or "ERS",
            avatar_url=f"https://api.dicebear.com/7.x/bottts/svg?seed={clean_email}",
        )
    else:
        updates = {}
        if body.name:
            updates["name"] = body.name.strip()
        if body.role:
            updates["role"] = body.role.strip()
        if body.department:
            updates["department"] = body.department.strip()
        if body.division:
            updates["division"] = body.division.strip()
        if updates:
            user = user.model_copy(update=updates)

    set_user(user)
    token = create_access_token(build_jwt_payload(user))

    return AuthResponse(
        success=True,
        message="Profil pengguna & pengaturan divisi berhasil diperbarui!",
        token=token,
        user=_user_payload(user, "jwt"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# GET /api/auth/testers
# ─────────────────────────────────────────────────────────────────────────────
@router.get("/testers", response_model=TestersResponse, summary="List all tester users")
async def get_testers():
    users = list_users()
    return TestersResponse(
        success=True,
        count=len(users),
        testers=[
            {
                "id": u.id,
                "email": u.email,
                "name": u.name,
                "role": u.role,
                "department": u.department,
                "avatar_url": u.avatar_url,
            }
            for u in users
        ],
    )


# ─────────────────────────────────────────────────────────────────────────────
# GET /api/auth/microsoft/url
# ─────────────────────────────────────────────────────────────────────────────
@router.get("/microsoft/url", response_model=MicrosoftUrlResponse, summary="Get Microsoft OAuth authorization URL")
async def microsoft_oauth_url(request: Request):
    client_id = settings.microsoft_client_id
    tenant_id = settings.microsoft_tenant_id
    app_url = settings.app_url or str(request.base_url).rstrip("/")
    redirect_uri = f"{app_url}/auth/callback"

    scopes = " ".join([
        "https://graph.microsoft.com/Files.Read.All",
        "https://graph.microsoft.com/Sites.Read.All",
        "https://graph.microsoft.com/User.Read",
        "openid",
        "profile",
        "email",
    ])

    from urllib.parse import urlencode
    params = urlencode({
        "client_id": client_id,
        "response_type": "token",
        "redirect_uri": redirect_uri,
        "scope": scopes,
        "response_mode": "fragment",
        "prompt": "select_account",
    })

    auth_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/authorize?{params}"
    return MicrosoftUrlResponse(
        success=True,
        auth_url=auth_url,
        redirect_uri=redirect_uri,
        client_id=client_id,
        tenant_id=tenant_id,
    )


# ─────────────────────────────────────────────────────────────────────────────
# POST /api/auth/microsoft/verify
# ─────────────────────────────────────────────────────────────────────────────
@router.post("/microsoft/verify", response_model=MicrosoftProfileResponse, summary="Verify Microsoft token via Graph API")
async def microsoft_verify(body: MicrosoftVerifyRequest):
    if not body.token:
        raise HTTPException(status_code=400, detail="Token harus disertakan.")

    async with httpx.AsyncClient(timeout=15) as client:
        graph_res = await client.get(
            "https://graph.microsoft.com/v1.0/me",
            headers={"Authorization": f"Bearer {body.token}", "Accept": "application/json"},
        )

    if not graph_res.is_success:
        raise HTTPException(
            status_code=graph_res.status_code,
            detail="Token Microsoft tidak valid atau telah kedaluwarsa.",
        )

    profile = graph_res.json()
    return MicrosoftProfileResponse(
        success=True,
        user={
            "name": profile.get("displayName") or profile.get("givenName") or "Pengguna Microsoft Telkom",
            "email": profile.get("mail") or profile.get("userPrincipalName") or "user@telkom.co.id",
            "jobTitle": profile.get("jobTitle") or "Finance & Collection Specialist",
            "officeLocation": profile.get("officeLocation") or "Jakarta",
            "id": profile.get("id"),
        },
    )
