import time

from app.config import Settings
from app.services import auth


def test_protected_routes_require_token(anon_client):
    for path in ("/api/vehicles", "/api/dashboard", "/api/obd/codes", "/api/diagnostics", "/api/conversations"):
        r = anon_client.get(path)
        assert r.status_code == 401, path
        assert r.json()["error"] == "http_error"
    assert anon_client.post("/api/chat", json={"message": "hi"}).status_code == 401


def test_health_and_docs_stay_public(anon_client):
    assert anon_client.get("/api/health").status_code == 200


def test_login_flow_with_temporary_otp(anon_client):
    r = anon_client.post("/api/auth/request-otp", json={"identifier": "Driver@Example.com "})
    assert r.status_code == 200 and r.json()["temporary_otp"] is True and "1234" in r.json()["message"]
    bad = anon_client.post("/api/auth/verify-otp", json={"identifier": "driver@example.com", "otp": "0000"})
    assert bad.status_code == 401
    ok = anon_client.post("/api/auth/verify-otp", json={"identifier": "driver@example.com", "otp": "1234"})
    assert ok.status_code == 200 and ok.json()["identifier"] == "driver@example.com"
    h = {"Authorization": f"Bearer {ok.json()['token']}"}
    assert anon_client.get("/api/auth/me", headers=h).json() == {"identifier": "driver@example.com", "kind": "email"}
    assert anon_client.get("/api/vehicles", headers=h).status_code == 200


def test_input_validation(anon_client):
    assert anon_client.post("/api/auth/request-otp", json={"identifier": "nope"}).status_code == 422
    assert anon_client.post("/api/auth/verify-otp", json={"identifier": "a@b.co", "otp": "12ab"}).status_code == 422


def test_tampered_and_expired_tokens_rejected(anon_client):
    token, _ = auth.create_token("a@b.co")
    payload, sig = token.split(".")
    assert auth.read_token(f"{payload}.{sig[:-2]}xx") is None
    assert auth.read_token("garbage") is None
    expired, _ = auth.create_token("a@b.co", Settings(auth_token_ttl_hours=-1))
    assert auth.read_token(expired) is None
    assert anon_client.get("/api/vehicles", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    assert anon_client.get("/api/vehicles", headers={"Authorization": "Basic abc"}).status_code == 401


def test_token_signed_with_other_secret_rejected():
    token, _ = auth.create_token("a@b.co", Settings(auth_secret="other"))
    assert auth.read_token(token) is None


def test_otp_attempts_are_rate_limited():
    from fastapi.testclient import TestClient
    from app.main import create_app
    from app.config import get_settings
    s = get_settings(); old = s.auth_rate_limit_per_minute
    s.auth_rate_limit_per_minute = 3
    try:
        with TestClient(create_app()) as c:
            codes = [c.post("/api/auth/verify-otp", json={"identifier": "a@b.co", "otp": "0000"}).status_code for _ in range(5)]
        assert codes[:3] == [401, 401, 401] and codes[3:] == [429, 429]
    finally:
        s.auth_rate_limit_per_minute = old


def test_login_with_phone_number(anon_client):
    r = anon_client.post("/api/auth/request-otp", json={"identifier": "+1 (555) 123-4567"})
    assert r.status_code == 200 and r.json()["identifier"] == "+15551234567" and r.json()["kind"] == "phone"
    assert "SMS" in r.json()["message"] and "1234" in r.json()["message"]
    ok = anon_client.post("/api/auth/verify-otp", json={"identifier": "555 123 4567", "otp": "1234"})
    assert ok.status_code == 200 and ok.json()["identifier"] == "5551234567" and ok.json()["kind"] == "phone"
    h = {"Authorization": f"Bearer {ok.json()['token']}"}
    assert anon_client.get("/api/auth/me", headers=h).json() == {"identifier": "5551234567", "kind": "phone"}
    assert anon_client.get("/api/vehicles", headers=h).status_code == 200


def test_invalid_phone_numbers_rejected(anon_client):
    for bad in ("12345", "abcdefghij", "+1234567890123456", "555-CALL-NOW", ""):
        assert anon_client.post("/api/auth/request-otp", json={"identifier": bad}).status_code == 422, bad
