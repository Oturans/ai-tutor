from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Literal

from dotenv import load_dotenv

load_dotenv()


def _get_env(key: str, default: str = "") -> str:
    return os.getenv(key, default)


def _get_env_list(key: str, default: list[str] | None = None) -> list[str]:
    raw = os.getenv(key, "")
    if not raw:
        return default or []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _get_env_bool(key: str, default: bool = False) -> bool:
    raw = os.getenv(key, "")
    if not raw:
        return default
    return raw.lower() in ("1", "true", "yes", "on")


@dataclass
class Settings:
    environment: Literal["dev", "prod", "test"] = field(
        default_factory=lambda: _get_env("ENVIRONMENT", "dev")  # type: ignore[return-value]
    )
    log_level: str = field(default_factory=lambda: _get_env("LOG_LEVEL", "INFO"))
    database_url: str = field(default_factory=lambda: _get_env("DATABASE_URL", ""))

    ollama_base_url: str = field(default_factory=lambda: _get_env("OLLAMA_BASE_URL", "http://localhost:11434/v1"))
    ollama_api_key: str = field(default_factory=lambda: _get_env("OLLAMA_API_KEY", "ollama"))
    ollama_model: str = field(default_factory=lambda: _get_env("OLLAMA_MODEL", "deepseek-v4-flash:0731-cloud"))

    whisper_model: str = field(default_factory=lambda: _get_env("WHISPER_MODEL", "tiny"))
    whisper_device: str = field(default_factory=lambda: _get_env("WHISPER_DEVICE", "auto"))
    whisper_compute_type: str = field(default_factory=lambda: _get_env("WHISPER_COMPUTE_TYPE", "int8"))

    tts_language: str = field(default_factory=lambda: _get_env("TTS_LANGUAGE", "en"))
    tts_speaker: str = field(default_factory=lambda: _get_env("TTS_SPEAKER", "en_0"))

    cors_origins: list[str] = field(default_factory=lambda: _get_env_list("CORS_ORIGINS", ["http://localhost:5173"]))

    llm_timeout: float = field(default_factory=lambda: float(_get_env("LLM_TIMEOUT", "60")))
    stt_timeout: float = field(default_factory=lambda: float(_get_env("STT_TIMEOUT", "60")))
    tts_timeout: float = field(default_factory=lambda: float(_get_env("TTS_TIMEOUT", "60")))
    tts_engine: str = field(default_factory=lambda: _get_env("TTS_ENGINE", "silero").lower())
    say_voice: str = field(default_factory=lambda: _get_env("SAY_VOICE", "Karen"))
    max_audio_size: int = field(default_factory=lambda: int(_get_env("MAX_AUDIO_SIZE", str(10 * 1024 * 1024))))
    preload_workers: bool = field(default_factory=lambda: _get_env_bool("PRELOAD_WORKERS", True))
    perf_log_enabled: bool = field(default_factory=lambda: _get_env_bool("PERF_LOG_ENABLED", False))


settings = Settings()
