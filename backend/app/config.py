"""Application settings, loaded from environment variables / .env (no secrets required)."""
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR.parent / ".env", extra="ignore")

    app_name: str = "AutoSense AI"
    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = f"sqlite:///{BASE_DIR / 'autosense.db'}"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # LLM: always local. "ollama" = real local inference, "mock" = deterministic test stub.
    llm_mode: Literal["ollama", "mock"] = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"
    ollama_timeout_seconds: float = 240.0
    ollama_temperature: float = Field(0.2, ge=0, le=1)

    # Login (email + one-time code). TEMPORARY: the OTP is a fixed dev code, no email/SMS is sent.
    # Replace with real OTP delivery and a strong, private AUTH_SECRET before any real deployment.
    otp_dev_code: str = "1234"
    auth_secret: str = "dev-only-insecure-secret-change-me"
    auth_token_ttl_hours: int = 12
    auth_rate_limit_per_minute: int = 10

    rate_limit_per_minute: int = 120
    llm_rate_limit_per_minute: int = 20
    chat_history_window: int = 10

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
