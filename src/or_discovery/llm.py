"""A synchronous LLM contract with offline Mock and OpenAI-compatible HTTP."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Protocol, Sequence
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .config import Settings
from .errors import LLMError


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: str
    content: str

    def __post_init__(self) -> None:
        if self.role not in {"system", "developer", "user", "assistant"}:
            raise ValueError("Unsupported chat role.")
        if not isinstance(self.content, str) or not self.content.strip():
            raise ValueError("Chat content must be non-empty text.")


@dataclass(frozen=True, slots=True)
class LLMResponse:
    content: str
    model: str
    provider: str
    usage: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"content": self.content, "model": self.model, "provider": self.provider, "usage": dict(self.usage)}


class LLMAdapter(Protocol):
    def complete(self, messages: Sequence[ChatMessage]) -> LLMResponse:
        """Return one non-streaming text completion."""
        ...


def _messages(messages: Sequence[ChatMessage]) -> list[dict[str, str]]:
    if not messages or any(not isinstance(message, ChatMessage) for message in messages):
        raise LLMError("At least one ChatMessage is required.")
    return [{"role": m.role, "content": m.content} for m in messages]


class MockLLMAdapter:
    """Deterministic echo response, with no network or credentials."""

    def __init__(self, model: str = "mock-v1") -> None:
        self.model = model

    def complete(self, messages: Sequence[ChatMessage]) -> LLMResponse:
        _messages(messages)
        prompt = next((m.content for m in reversed(messages) if m.role == "user"), messages[-1].content)
        return LLMResponse(content=f"[mock] {prompt}", model=self.model, provider="mock")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        # Never forward an Authorization header to a redirected endpoint.
        return None


class OpenAICompatibleAdapter:
    MAX_RESPONSE_BYTES = 8 * 1024 * 1024

    def __init__(self, settings: Settings) -> None:
        if settings.provider != "openai-compatible":
            raise ValueError("OpenAICompatibleAdapter requires openai-compatible settings.")
        self.settings = settings

    def complete(self, messages: Sequence[ChatMessage]) -> LLMResponse:
        body = json.dumps({"model": self.settings.model, "messages": _messages(messages)}, ensure_ascii=False).encode("utf-8")
        request = Request(
            self.settings.base_url.rstrip("/") + "/chat/completions",
            data=body, method="POST",
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.settings.api_key},
        )
        try:
            with build_opener(_NoRedirect()).open(request, timeout=self.settings.timeout_seconds) as response:
                raw = response.read(self.MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            code = exc.code
            exc.close()
            raise LLMError(f"LLM request failed (HTTP {code}); check endpoint, model and credentials.") from None
        except (URLError, OSError, TimeoutError):
            raise LLMError("LLM connection failed or timed out.") from None
        if len(raw) > self.MAX_RESPONSE_BYTES:
            raise LLMError("LLM response exceeded the size limit.")
        try:
            data = json.loads(raw)
            content = data["choices"][0]["message"]["content"]
            model = data.get("model", self.settings.model)
            usage = data.get("usage") or {}
            if not isinstance(content, str) or not content.strip() or not isinstance(model, str) or not isinstance(usage, dict):
                raise ValueError("Unsupported text completion.")
        except (ValueError, TypeError, KeyError, IndexError, UnicodeError):
            raise LLMError("LLM returned an invalid or non-text chat completion.") from None
        return LLMResponse(content=content, model=model, provider="openai-compatible", usage=usage)


def create_adapter(settings: Settings) -> LLMAdapter:
    if settings.provider == "mock":
        return MockLLMAdapter(settings.model)
    return OpenAICompatibleAdapter(settings)

