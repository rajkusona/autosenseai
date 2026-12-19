import os
import tempfile

# Must be set before the app is imported: tests run in MOCK mode with an isolated database.
_tmp = tempfile.mkdtemp(prefix="autosense-test-")
os.environ["LLM_MODE"] = "mock"
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["LLM_RATE_LIMIT_PER_MINUTE"] = "100000"
os.environ["AUTH_RATE_LIMIT_PER_MINUTE"] = "100000"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import llm as llm_mod  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    from app import models  # noqa: F401
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    llm_mod.set_llm_override(None)
    yield
    llm_mod.set_llm_override(None)


@pytest.fixture
def client():
    from app.services.auth import create_token
    with TestClient(app, headers={"Authorization": f"Bearer {create_token('tester@example.com')[0]}"}) as c:
        yield c


@pytest.fixture
def anon_client():
    with TestClient(app) as c:
        yield c


VEHICLE = {"manufacturer": "Toyota", "model": "Corolla", "year": 2018, "fuel_type": "petrol",
           "transmission": "cvt", "engine_capacity_cc": 1798, "odometer_km": 84500}


@pytest.fixture
def vehicle(client):
    return client.post("/api/vehicles", json=VEHICLE).json()


class FakeLlm:
    """Configurable fake model for exercising failure/edge paths."""
    mode = "ollama"
    model = "fake-qwen"

    def __init__(self, text: str = "", error: Exception | None = None):
        self.text, self.error, self.calls = text, error, []

    def health(self):
        return (self.error is None), "fake"

    def chat(self, messages, json_mode=False):
        self.calls.append(messages)
        if self.error:
            raise self.error
        return llm_mod.LlmReply(self.text, self.mode, self.model)

    def stream(self, messages):
        self.calls.append(messages)
        if self.error:
            raise self.error
        yield from (w + " " for w in self.text.split())


@pytest.fixture
def fake_llm():
    def _set(text="", error=None):
        f = FakeLlm(text, error)
        llm_mod.set_llm_override(f)
        return f
    return _set
