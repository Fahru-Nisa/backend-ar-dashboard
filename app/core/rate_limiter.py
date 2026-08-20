"""
SlowAPI rate limiter configuration.
Mirrors express-rate-limit configuration in server.ts.
"""
from slowapi import Limiter
from slowapi.util import get_remote_address

# Single shared limiter instance used across the entire app
limiter = Limiter(key_func=get_remote_address, default_limits=["1500/15minutes"])

# Per-route limit strings (pass these directly to @limiter.limit decorator)
AUTH_LIMIT = "100/15minutes"          # Auth endpoints (login, register, etc.)
SHAREPOINT_LIMIT = "120/minute"       # SharePoint sync endpoints
GLOBAL_LIMIT = "1500/15minutes"       # General API endpoints
