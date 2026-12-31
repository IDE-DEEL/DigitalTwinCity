"""Access-code scoped history; never accept an owner from a client payload."""

from collections.abc import Mapping
from datetime import datetime, timezone
from urllib.parse import urlsplit

from fastapi import HTTPException


def authorized_owner(payload: dict, db) -> str:
    """Check current authorization, including access-code revocation."""
    from backend.domain.access_codes import AccessCode

    subject = payload.get("sub")
    if subject == "admin" and payload.get("role") == "admin":
        return subject
    if isinstance(subject, str) and subject.startswith("code_"):
        code_id = subject.removeprefix("code_")
        if code_id.isascii() and code_id.isdecimal() and len(code_id) <= 10:
            key = int(code_id)
            if 0 < key <= 2147483647 and subject == f"code_{key}":
                code = db.get(AccessCode, key)
                if code is not None and not code.is_revoked:
                    expiry = code.expires_at
                    if expiry.tzinfo is None:
                        expiry = expiry.replace(tzinfo=timezone.utc)
                    if expiry > datetime.now(timezone.utc):
                        return subject
    raise HTTPException(status_code=401, detail="De toegangscode is niet meer geldig.")


def trusted_origin(connection, allowed_origins) -> bool:
    origin = connection.headers.get("origin")
    if origin is None or origin in allowed_origins:
        return True
    try:
        parsed = urlsplit(origin)
    except ValueError:
        return False
    return parsed.scheme in {"http", "https"} and parsed.netloc == connection.url.netloc


def websocket_owner(websocket) -> str | None:
    """Determine ownership at start, using a verified session and trusted origin.

    Anonymous legacy clients may still simulate, but cannot create or read history.
    """
    cookies = getattr(websocket, "cookies", {})
    if not isinstance(cookies, Mapping) or not cookies:
        return None

    from backend.core.config import settings
    from backend.api.v1.auth_dependencies import verify_access_token
    from backend.data.db.database import SessionLocal

    if not cookies.get(settings.SESSION_COOKIE_NAME):
        return None

    # CORS does not protect WebSockets. Allow configured frontend origins and
    # the same HTTP(S) host (including reverse-proxied TLS connections).
    if not trusted_origin(websocket, settings.cors_allow_origins):
        return None

    try:
        payload = verify_access_token(websocket)
        with SessionLocal() as db:
            return authorized_owner(payload, db)
    except HTTPException:
        return None
