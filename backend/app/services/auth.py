"""
Production Authentication & Role-Based Access Control (RBAC).
- Salted PBKDF2-HMAC-SHA256 password hashing (200,000 iterations).
- HMAC-SHA256 signed URL-safe JSON session tokens (zero external C/Rust dependencies).
- Clean FastAPI Dependencies supporting Bearer Authorization header and optional query `?token=` for file/image previews.
- Respects settings.AUTH_ENABLED dynamically so automated unit tests can run isolated while company production defaults to Fail-Closed Auth=True.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Optional

from fastapi import Depends, HTTPException, Query, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.config import settings

_bearer_scheme = HTTPBearer(auto_error=False)
_PBKDF2_ITERATIONS = 200_000


class AuthenticatedUser(BaseModel):
    user_id: str
    username: str
    full_name: str = ""
    role: str = "analyst"  # admin | analyst | viewer
    is_active: bool = True


def is_auth_enabled() -> bool:
    """Check effective auth toggle dynamically (settings + env override)."""
    env_val = os.environ.get("OPENNOTEBOOK_AUTH_ENABLED")
    if env_val is not None:
        return env_val.lower() in ("1", "true", "yes")
    return bool(settings.AUTH_ENABLED)


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a 16-byte random salt."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash in constant time."""
    try:
        algo, iter_str, salt_b64, dk_b64 = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = base64.b64decode(salt_b64.encode())
        expected = base64.b64decode(dk_b64.encode())
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _b64u_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64u_decode(s: str) -> bytes:
    pad = "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode((s + pad).encode("ascii"))


def _signing_key() -> bytes:
    key = os.environ.get("OPENNOTEBOOK_SECRET_KEY") or settings.SECRET_KEY
    return key.encode("utf-8")


def create_access_token(user: AuthenticatedUser, ttl_minutes: Optional[int] = None) -> str:
    """Create a signed session token embedding sub, uid, role, and exp."""
    ttl = ttl_minutes if ttl_minutes is not None else settings.TOKEN_TTL_MINUTES
    now = int(time.time())
    header = _b64u_encode(json.dumps({"alg": "HS256", "typ": "ONB"}).encode("utf-8"))
    payload = _b64u_encode(
        json.dumps(
            {
                "uid": user.user_id,
                "sub": user.username,
                "name": user.full_name,
                "role": user.role,
                "iat": now,
                "exp": now + ttl * 60,
            }
        ).encode("utf-8")
    )
    msg = f"{header}.{payload}".encode("ascii")
    sig = _b64u_encode(hmac.new(_signing_key(), msg, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def decode_access_token(token: str) -> Optional[AuthenticatedUser]:
    """Validate token signature and expiration, returning AuthenticatedUser or None."""
    try:
        parts = token.strip().split(".")
        if len(parts) != 3:
            return None
        header_s, payload_s, sig_s = parts
        msg = f"{header_s}.{payload_s}".encode("ascii")
        expected_sig = _b64u_encode(hmac.new(_signing_key(), msg, hashlib.sha256).digest())
        if not hmac.compare_digest(sig_s, expected_sig):
            return None
        claims = json.loads(_b64u_decode(payload_s).decode("utf-8"))
        if int(claims.get("exp", 0)) < int(time.time()):
            return None
        return AuthenticatedUser(
            user_id=str(claims["uid"]),
            username=str(claims["sub"]),
            full_name=str(claims.get("name", "")),
            role=str(claims.get("role", "analyst")),
            is_active=True,
        )
    except Exception:
        return None


def get_current_user(
    request: Request,
    creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
    token: Optional[str] = Query(None, description="Optional access token for image/file download URLs"),
) -> AuthenticatedUser:
    """Enforce authentication when AUTH_ENABLED=True; allow synthetic admin only when explicitly disabled."""
    if not is_auth_enabled():
        return AuthenticatedUser(
            user_id="dev-local",
            username="local-dev",
            full_name="Local Development",
            role="admin",
            is_active=True,
        )

    raw_token = creds.credentials if (creds and creds.credentials) else token
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in to access OpenNotebook AI.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = decode_access_token(raw_token)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    request.state.user = user
    return user


def require_role(*allowed_roles: str):
    """FastAPI dependency enforcing RBAC roles (`admin`, `analyst`, `viewer`)."""
    def _dep(user: AuthenticatedUser = Depends(get_current_user)) -> AuthenticatedUser:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions for role '{user.role}'. Required: {', '.join(allowed_roles)}.",
            )
        return user
    return _dep


require_auth = get_current_user
require_analyst_or_admin = require_role("admin", "analyst")
require_admin = require_role("admin")
