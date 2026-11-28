"""Environment configuration. No secret is stored in source or diagnostics."""

from __future__ import annotations

import math
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit

from .errors import ConfigurationError


def read_env_file(path: Path) -> dict[str, str]:
    """Read a small dotenv subset: KEY=value, comments and quoted values.

    No interpolation, inline comments or shell execution is performed.
    """
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not separator or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise ConfigurationError(f"Invalid .env assignment on line {number}.")
        if value.startswith(("'", '"')):
            if len(value) < 2 or value[-1] != value[0]:
                raise ConfigurationError(f"Unclosed .env quote on line {number}.")
            value = value[1:-1]
        values[key] = value
    return values


@dataclass(frozen=True, slots=True)
class Settings:
    provider: str = "mock"
    model: str = "mock-v1"
    base_url: str = "https://api.openai.com/v1"
    timeout_seconds: float = 30.0
    api_key: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        if self.provider not in {"mock", "openai-compatible"}:
            raise ConfigurationError("LLM provider must be mock or openai-compatible.")
        if not self.model.strip():
            raise ConfigurationError("OR_DISCOVERY_LLM_MODEL must be set.")
        if not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise ConfigurationError("LLM timeout must be a finite positive number.")
        try:
            url = urlsplit(self.base_url)
            valid = (
                url.scheme in {"http", "https"}
                and url.hostname
                and not url.username
                and not url.password
                and not url.query
                and not url.fragment
                and not any(c.isspace() for c in self.base_url)
            )
            _ = url.port
        except ValueError:
            valid = False
        if not valid:
            raise ConfigurationError("LLM base URL must be an HTTP(S) URL without credentials, query or fragment.")
        if self.provider == "openai-compatible" and not self.api_key.strip():
            raise ConfigurationError("OR_DISCOVERY_LLM_API_KEY is required for openai-compatible.")
        if "\r" in self.api_key or "\n" in self.api_key:
            raise ConfigurationError("LLM API key must not contain line breaks.")

    @classmethod
    def from_env(
        cls, env_file: Path | None = Path(".env"), environ: Mapping[str, str] | None = None
    ) -> Settings:
        values = read_env_file(env_file) if env_file is not None else {}
        values.update(os.environ if environ is None else environ)
        provider = values.get("OR_DISCOVERY_LLM_PROVIDER", "mock").strip().lower()
        model = values.get("OR_DISCOVERY_LLM_MODEL", "").strip()
        if not model and provider == "mock":
            model = "mock-v1"
        try:
            timeout = float(values.get("OR_DISCOVERY_LLM_TIMEOUT_SECONDS", "30"))
        except ValueError:
            raise ConfigurationError("LLM timeout must be a finite positive number.") from None
        return cls(
            provider=provider,
            model=model,
            base_url=values.get("OR_DISCOVERY_LLM_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
            timeout_seconds=timeout,
            api_key=values.get("OR_DISCOVERY_LLM_API_KEY", "").strip(),
        )

    def safe_dict(self) -> dict[str, object]:
        return {
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "timeout_seconds": self.timeout_seconds,
            "api_key_configured": bool(self.api_key),
        }

