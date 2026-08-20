"""
Application configuration — reads from .env file using pydantic-settings.
"""
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── JWT ──────────────────────────────────────────────────────────────────
    jwt_secret: str = "telkom_ar_enterprise_jwt_secret_key_2026_secure"
    jwt_expires_days: int = 7

    # ── Server ───────────────────────────────────────────────────────────────
    host: str = "127.0.0.1"
    port: int = 8000
    app_url: str = "http://localhost:8000"

    # ── CORS ─────────────────────────────────────────────────────────────────
    # Comma-separated list of allowed origins
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://localhost:8080"

    # ── Microsoft Azure AD ───────────────────────────────────────────────────
    microsoft_client_id: str = "c06631be-4a6f-4050-bf8c-1e82a6320070"
    microsoft_client_secret: str = ""
    microsoft_tenant_id: str = "common"

    # ── Gemini AI ────────────────────────────────────────────────────────────
    gemini_api_key: str = ""

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse comma-separated CORS origins into a list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
