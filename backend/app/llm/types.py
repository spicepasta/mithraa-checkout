"""Provider-neutral LLM types.

The agent loop only ever sees these types. Each provider adapter translates
them to and from its vendor's wire format, so switching providers is an
environment-variable change, not a code change.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, Sequence

Role = Literal["user", "assistant", "tool"]
StopReason = Literal["end", "tool_calls", "max_tokens", "refusal", "other"]


class ProviderError(RuntimeError):
    """Raised when a provider returns something the agent loop cannot use."""


@dataclass(frozen=True)
class ToolSpec:
    """A tool definition, described once in plain JSON Schema."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class Message:
    """One conversation turn.

    ``raw`` holds the provider-native assistant content (for example Claude
    thinking blocks or Gemini thought signatures). The adapter that produced
    it replays it verbatim, which some models require; other adapters ignore
    it and rebuild the turn from ``text`` and ``tool_calls``.
    """

    role: Role
    text: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    tool_call_id: str | None = None
    tool_name: str | None = None
    is_error: bool = False
    raw: Any = None
    raw_provider: str | None = None


@dataclass(frozen=True)
class Usage:
    """Token usage. ``None`` means the provider did not report it (never 0)."""

    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True)
class LLMResponse:
    message: Message
    stop: StopReason
    usage: Usage = field(default_factory=Usage)
    provider: str = ""
    model: str = ""


class LLMProvider(Protocol):
    name: str
    model: str

    async def complete(
        self,
        system: str,
        messages: Sequence[Message],
        tools: Sequence[ToolSpec],
    ) -> LLMResponse: ...
