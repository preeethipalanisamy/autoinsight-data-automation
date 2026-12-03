from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.models import Customer

bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 240_000)
    return f"pbkdf2_sha256${base64.urlsafe_b64encode(salt).decode()}${base64.urlsafe_b64encode(digest).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        if not isinstance(password, str) or not isinstance(stored, str):
            return False
        scheme, salt_b64, digest_b64 = stored.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64.encode(), altchars=b"-_", validate=True)
        expected = base64.b64decode(digest_b64.encode(), altchars=b"-_", validate=True)
        if len(salt) != 16 or len(expected) != 32:
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 240_000)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, binascii.Error, UnicodeError):
        return False


def create_access_token(customer: Customer, ttl_seconds: int = 60 * 60 * 12) -> str:
    payload = {"sub": customer.id, "admin": bool(customer.is_admin), "exp": int(time.time()) + ttl_seconds}
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    signature = hmac.new(settings.app_secret.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return f"{raw}.{signature}"


def _decode_token(token: str) -> dict:
    try:
        if not isinstance(token, str) or len(token) > 2048:
            raise ValueError("token length")
        raw, signature = token.rsplit(".", 1)
        if len(signature) != 64:
            raise ValueError("signature length")
        expected = hmac.new(settings.app_secret.encode(), raw.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError("signature")
        encoded = raw.encode("ascii")
        payload_bytes = base64.b64decode(encoded + b"=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
        payload = json.loads(payload_bytes)
        if not isinstance(payload, dict):
            raise ValueError("payload")
        subject = payload.get("sub")
        expiry = payload.get("exp")
        admin_claim = payload.get("admin")
        if isinstance(subject, bool) or not isinstance(subject, int) or subject <= 0:
            raise ValueError("subject")
        if isinstance(expiry, bool) or not isinstance(expiry, int) or expiry <= int(time.time()):
            raise ValueError("expiry")
        if not isinstance(admin_claim, bool):
            raise ValueError("admin claim")
        return payload
    except (ValueError, TypeError, UnicodeError, binascii.Error, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token") from exc


def get_current_customer(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Customer:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    payload = _decode_token(credentials.credentials)
    customer = db.get(Customer, payload["sub"])
    if customer is None or not customer.is_active:
        raise HTTPException(status_code=401, detail="Account is unavailable")
    return customer


def require_admin(customer: Customer = Depends(get_current_customer)) -> Customer:
    if not customer.is_admin:
        raise HTTPException(status_code=403, detail="Administrator access required")
    return customer
