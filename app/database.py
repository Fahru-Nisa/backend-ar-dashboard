"""
In-memory user database — mirrors the USERS_DB Map in server.ts.
Thread-safe using a threading.Lock.
"""
import threading
from typing import Dict, Optional

import bcrypt as _bcrypt

from app.models.user import StoredUser

# ─────────────────────────────────────────────────────────────────────────────
# Password hashing (using bcrypt directly — passlib 1.7.4 is not compatible with bcrypt 5.x)
# ─────────────────────────────────────────────────────────────────────────────

DEFAULT_PASSWORD_HASH = _bcrypt.hashpw(b"TelkomAR2026!", _bcrypt.gensalt()).decode()

# ─────────────────────────────────────────────────────────────────────────────
# Thread-safe in-memory user store
# ─────────────────────────────────────────────────────────────────────────────
_lock = threading.Lock()

_USERS: Dict[str, StoredUser] = {
    "makalalagfajrikun@gmail.com": StoredUser(
        id="usr-fajri-1",
        email="makalalagfajrikun@gmail.com",
        password_hash=DEFAULT_PASSWORD_HASH,
        name="Fajri Makalalag",
        role="Finance AR Specialist",
        department="Divisi Finance & Collection Enterprise Telkom",
        division="ERS",
        avatar_url="https://api.dicebear.com/7.x/bottts/svg?seed=makalalagfajrikun@gmail.com",
    )
}


# ─────────────────────────────────────────────────────────────────────────────
# CRUD helpers
# ─────────────────────────────────────────────────────────────────────────────

def get_user(email: str) -> Optional[StoredUser]:
    """Retrieve a user by email (case-insensitive)."""
    with _lock:
        return _USERS.get(email.strip().lower())


def set_user(user: StoredUser) -> None:
    """Insert or update a user record."""
    with _lock:
        _USERS[user.email.strip().lower()] = user


def user_exists(email: str) -> bool:
    """Check if a user exists."""
    with _lock:
        return email.strip().lower() in _USERS


def list_users() -> list[StoredUser]:
    """Return all users as a list."""
    with _lock:
        return list(_USERS.values())


def user_count() -> int:
    with _lock:
        return len(_USERS)


def hash_password(plain: str) -> str:
    return _bcrypt.hashpw(plain.encode(), _bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return _bcrypt.checkpw(plain.encode(), hashed.encode())
    except Exception:
        return False
