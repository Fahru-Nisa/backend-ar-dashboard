"""
Health check router — GET /api/health
Mirrors the /api/health route in server.ts.
"""
from datetime import datetime, timezone

from fastapi import APIRouter

from app.database import user_count

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Service health check")
async def health_check():
    return {
        "status": "ok",
        "service": "Telkom AR Enterprise Service",
        "jwt_enabled": True,
        "rate_limit_enabled": True,
        "registered_testers": user_count(),
        "server_time": datetime.now(timezone.utc).isoformat(),
    }
