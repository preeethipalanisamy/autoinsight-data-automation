"""Minimal Upstash QStash signature verification matching the official Python SDK."""
from __future__ import annotations

import base64
import hashlib
import hmac

import jwt
from jwt import InvalidTokenError


def _verify_with_key(key: str, signature: str, body: bytes, url: str) -> bool:
    if not key:
        return False
    try:
        claims = jwt.decode(
            signature,
            key,
            algorithms=["HS256"],
            issuer="Upstash",
            options={"require": ["iss", "sub", "exp", "nbf"]},
            leeway=30,
        )
    except InvalidTokenError:
        return False
    if claims.get("sub") != url:
        return False
    body_claim = claims.get("body")
    if not isinstance(body_claim, str):
        return False
    expected = base64.urlsafe_b64encode(hashlib.sha256(body).digest()).decode("ascii").rstrip("=")
    return hmac.compare_digest(body_claim.rstrip("="), expected)


def verify_qstash_signature(signature: str | None, body: bytes, url: str,
                             current_signing_key: str, next_signing_key: str) -> bool:
    """Verify the Upstash-Signature JWT using current then next rotation key."""
    if not signature or not url:
        return False
    return (_verify_with_key(current_signing_key, signature, body, url)
            or _verify_with_key(next_signing_key, signature, body, url))
