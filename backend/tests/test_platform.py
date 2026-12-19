import httpx

from app.config import Settings, get_settings
from app.main import create_app
from app.services.llm import LlmUnavailable, OllamaClient
from fastapi.testclient import TestClient


def test_rate_limiting(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "3")
    get_settings.cache_clear()
    try:
        from app.services.auth import create_token
        with TestClient(create_app(), headers={"Authorization": f"Bearer {create_token('t@example.com')[0]}"}) as c:
            codes = [c.get("/api/vehicles").status_code for _ in range(5)]
            assert codes[:3] == [200, 200, 200] and codes[3] == 429
            r = c.get("/api/vehicles")
            assert r.json()["error"] == "rate_limited" and "Retry-After" in r.headers
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


def test_ollama_unreachable_is_graceful():
    client = OllamaClient(Settings(ollama_base_url="http://127.0.0.1:9", llm_mode="ollama"))
    ok, msg = client.health()
    assert not ok and "not reachable" in msg
    try:
        client.chat([{"role": "user", "content": "hi"}])
        raise AssertionError("expected LlmUnavailable")
    except LlmUnavailable:
        pass


def test_ollama_client_parses_response(monkeypatch):
    def handler(request: httpx.Request):
        assert request.url.path == "/api/chat"
        return httpx.Response(200, json={"message": {"content": "hello"}})
    transport = httpx.MockTransport(handler)
    real = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(transport=transport, **kw))
    out = OllamaClient(Settings(llm_mode="ollama")).chat([{"role": "user", "content": "x"}])
    assert out.text == "hello" and out.mode == "ollama"


def test_unknown_route_and_error_shape(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and r.json()["error"] == "http_error"


def test_cors_restricted(client):
    r = client.options("/api/vehicles", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert "access-control-allow-origin" not in r.headers
