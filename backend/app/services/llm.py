"""Local LLM access through Ollama, plus a clearly identified mock mode for tests.

No cloud/paid AI API is ever contacted. Only the configured Ollama base URL is used.
"""
import json
import logging
from collections.abc import Iterator
from dataclasses import dataclass

import httpx

from app.config import Settings, get_settings

log = logging.getLogger("autosense.llm")


class LlmUnavailable(Exception):
    """Ollama is not reachable, the model is missing, or inference failed."""


@dataclass
class LlmReply:
    text: str
    mode: str  # "ollama" | "mock"
    model: str


class OllamaClient:
    mode = "ollama"

    def __init__(self, settings: Settings):
        self.s = settings
        self.model = settings.ollama_model

    def _payload(self, messages: list[dict], json_mode: bool, stream: bool) -> dict:
        p = {"model": self.model, "messages": messages, "stream": stream,
             "options": {"temperature": self.s.ollama_temperature}, "keep_alive": "30m"}
        if json_mode:
            p["format"] = "json"
        return p

    def _client(self) -> httpx.Client:
        return httpx.Client(base_url=self.s.ollama_base_url, timeout=httpx.Timeout(self.s.ollama_timeout_seconds, connect=3.0))

    def health(self) -> tuple[bool, str]:
        try:
            with httpx.Client(base_url=self.s.ollama_base_url, timeout=3.0) as c:
                r = c.get("/api/tags")
                r.raise_for_status()
                names = [m.get("name", "") for m in r.json().get("models", [])]
        except Exception as e:  # noqa: BLE001
            return False, f"Ollama not reachable at {self.s.ollama_base_url} ({type(e).__name__})"
        if not any(n == self.model or n.split(":")[0] == self.model for n in names):
            return False, f"Model '{self.model}' is not installed. Run: ollama pull {self.model}"
        return True, f"Ollama ready, model '{self.model}'"

    def chat(self, messages: list[dict], json_mode: bool = False) -> LlmReply:
        try:
            with self._client() as c:
                r = c.post("/api/chat", json=self._payload(messages, json_mode, False))
                r.raise_for_status()
                return LlmReply(r.json()["message"]["content"], self.mode, self.model)
        except httpx.HTTPStatusError as e:
            raise LlmUnavailable(f"Ollama returned HTTP {e.response.status_code}: {e.response.text[:200]}") from e
        except (httpx.HTTPError, KeyError, ValueError) as e:
            raise LlmUnavailable(f"Ollama request failed: {type(e).__name__}: {e}") from e

    def stream(self, messages: list[dict]) -> Iterator[str]:
        try:
            with self._client() as c, c.stream("POST", "/api/chat", json=self._payload(messages, False, True)) as r:
                if r.status_code != 200:
                    r.read()
                    raise LlmUnavailable(f"Ollama returned HTTP {r.status_code}: {r.text[:200]}")
                for line in r.iter_lines():
                    if not line:
                        continue
                    chunk = json.loads(line)
                    if tok := chunk.get("message", {}).get("content"):
                        yield tok
                    if chunk.get("done"):
                        return
        except httpx.HTTPError as e:
            raise LlmUnavailable(f"Ollama request failed: {type(e).__name__}: {e}") from e


MOCK_TAG = "[MOCK MODE - not a real AI response]"


class MockClient:
    """Deterministic stand-in used ONLY for automated tests (LLM_MODE=mock)."""
    mode = "mock"
    model = "mock-llm"

    def health(self) -> tuple[bool, str]:
        return True, "MOCK MODE active: responses are canned test output, not real AI."

    def chat(self, messages: list[dict], json_mode: bool = False) -> LlmReply:
        if json_mode:
            body = json.dumps({
                "summary": f"{MOCK_TAG} Preliminary analysis placeholder.",
                "hypotheses": [{"cause": "Mock hypothesis (test only)", "reasoning": "Canned reasoning.", "confidence": "low"}],
                "follow_up_questions": ["When did the symptom first appear?"],
            })
            return LlmReply(body, self.mode, self.model)
        return LlmReply(f"{MOCK_TAG} This is a canned reply used for automated tests.", self.mode, self.model)

    def stream(self, messages: list[dict]) -> Iterator[str]:
        for w in self.chat(messages).text.split(" "):
            yield w + " "


_override = None


def get_llm():
    if _override is not None:
        return _override
    s = get_settings()
    return MockClient() if s.llm_mode == "mock" else OllamaClient(s)


def set_llm_override(client) -> None:  # used by tests
    global _override
    _override = client
