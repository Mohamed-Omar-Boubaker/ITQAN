"""Engine settings, read from LLMFORGE_* environment variables."""
from __future__ import annotations

import ipaddress
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


def is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LLMFORGE_", extra="ignore")

    data_dir: Path = Field(default_factory=lambda: Path.home() / "LLMForgeData")
    host: str = "127.0.0.1"
    port: int = 8001
    allow_non_loopback: bool = False
    # Shared secret between Java and Python; when set, every non-health request must carry it.
    internal_token: str | None = None

    llama_cpp_dir: Path | None = None
    llama_cpp_convert_script: Path | None = None
    converter_python: Path | None = None

    max_concurrent_jobs: int = Field(default=1, ge=1, le=8)
    default_process_timeout_s: int = Field(default=6 * 3600, ge=1)
    hf_endpoint: str = "https://huggingface.co"
    hf_token: SecretStr | None = None      # optional, for gated/private repos; never logged or returned
    ollama_exe: Path | None = None
    ollama_host: str = "http://127.0.0.1:11434"
    ollama_timeout_s: float = 30.0

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    @property
    def tmp_dir(self) -> Path:
        return self.data_dir / "tmp"

    @property
    def datasets_dir(self) -> Path:
        return self.data_dir / "datasets"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    def ensure_dirs(self) -> None:
        for d in (self.models_dir, self.jobs_dir, self.tmp_dir, self.datasets_dir, self.logs_dir):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
