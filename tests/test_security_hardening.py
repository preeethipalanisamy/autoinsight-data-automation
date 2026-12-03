import base64
import hashlib
import hmac
import json
import time

from app.core.config import settings
from app.core.security import hash_password, verify_password


def _signed_token(payload):
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    signature = hmac.new(settings.app_secret.encode(), raw.encode(), hashlib.sha256).hexdigest()
    return f"{raw}.{signature}"


def test_password_hash_uses_unique_salts_and_verifies():
    first = hash_password("A-Long-Enough-Test-Password")
    second = hash_password("A-Long-Enough-Test-Password")
    assert first != second
    assert verify_password("A-Long-Enough-Test-Password", first)
    assert not verify_password("wrong-password", first)


def test_password_verification_rejects_malformed_hashes():
    for value in ["", "unknown$scheme$value", "pbkdf2_sha256$%%%$%%%", None]:
        assert not verify_password("anything", value)


def test_signed_token_with_invalid_subject_returns_401(client):
    token = _signed_token({"sub": "not-an-integer", "admin": True, "exp": int(time.time()) + 600})
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_expired_signed_token_returns_401(client):
    token = _signed_token({"sub": 1, "admin": False, "exp": int(time.time()) - 1})
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_pipeline_run_history_requires_admin(client, admin_token, customer_token):
    assert client.get("/api/pipeline/runs").status_code == 401
    assert client.get("/api/pipeline/runs", headers={"Authorization": f"Bearer {customer_token}"}).status_code == 403
    assert client.get("/api/pipeline/runs", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200


def test_security_headers_are_present(client):
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
