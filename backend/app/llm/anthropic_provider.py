"""Anthropic (Claude) adapter."""

from __future__ import annotations

from typing import Any, Sequence

from app.llm.types import (
    LLMResponse,
    Message,
    ProviderError,
    StopReason,
    ToolCall,
    ToolSpec,
    Usage,
)

DEFAULT_MODEL = "claude-opus-5-5"
# Server-side refusal fallback: if a safety classifier declines, the API
# retries on a suitable model instead of returning an empty refusal.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODELS = frozenset(
    {"claude-opus-5-5", "claude-opus-5", "claude-fable-5-1", "claude-sonnet-5-5"}
)

_STOP_MAP: dict[str, StopReason] = {
    "end_turn": "end",
    "tool_use": "tool_calls",
    "max_tokens": "max_tokens",
    "refusal": "refusal",
}


def to_wire_tools(tools: Sequence[ToolSpec]) -> list[dict[str, Any]]:
    return [
        {"name": t.name, "description": t.description, "input_schema": t.parameters}
        for t in tools
    ]


def _assistant_content(m: Message) -> Any:
    if m.raw is not None and m.raw_provider == "anthropic":
        return m.raw  # replay verbatim: keeps thinking blocks valid
    blocks: list[dict[str, Any]] = []
    if m.text:
        blocks.append({"type": "text", "text": m.text})
    blocks.extend(
        {"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments}
        for c in m.tool_calls
    )
    return blocks


def to_wire_messages(messages: Sequence[Message]) -> list[dict[str, Any]]:
    """Tool results become ``tool_result`` blocks in a single user turn."""
    out: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []

    def flush(extra_text: str | None = None) -> None:
        if not pending and extra_text is None:
            return
        content: list[dict[str, Any]] = list(pending)
        if extra_text is not None:
            content.append({"type": "text", "text": extra_text})
        out.append({"role": "user", "content": content})
        pending.clear()

    for m in messages:
        if m.role == "tool":
            pending.append(
                {
                    "type": "tool_result",
                    "tool_use_id": m.tool_call_id,
                    "content": m.text,
                    "is_error": m.is_error,
                }
            )
        elif m.role == "user":
            if pending:
                flush(m.text)
            elif out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], str):
                # Two user turns in a row (e.g. an approval note, then the
                # user's next message) are merged into one turn.
                out[-1] = {"role": "user", "content": f"{out[-1]['content']}\n\n{m.text}"}
            else:
                out.append({"role": "user", "content": m.text})
        else:
            flush()
            out.append({"role": "assistant", "content": _assistant_content(m)})
    flush()
    return out


def from_wire_response(resp: Any, model: str) -> LLMResponse:
    content = list(resp.content or [])
    text = "".join(b.text for b in content if getattr(b, "type", None) == "text")
    calls = tuple(
        ToolCall(id=b.id, name=b.name, arguments=dict(b.input or {}))
        for b in content
        if getattr(b, "type", None) == "tool_use"
    )
    usage = getattr(resp, "usage", None)
    return LLMResponse(
        message=Message(
            role="assistant",
            text=text,
            tool_calls=calls,
            raw=content,
            raw_provider="anthropic",
        ),
        stop=_STOP_MAP.get(resp.stop_reason or "", "other"),
        usage=Usage(
            input_tokens=getattr(usage, "input_tokens", None),
            output_tokens=getattr(usage, "output_tokens", None),
        ),
        provider="anthropic",
        model=getattr(resp, "model", None) or model,
    )


class AnthropicProvider:
    name = "anthropic"

    def __init__(
        self, model: str = DEFAULT_MODEL, client: Any = None, max_tokens: int = 16000
    ) -> None:
        if client is None:
            import anthropic

            client = anthropic.AsyncAnthropic(timeout=60.0, max_retries=2)
        self.model = model
        self._client = client
        self._max_tokens = max_tokens

    async def complete(
        self, system: str, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> LLMResponse:
        params: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self._max_tokens,
            "system": system,
            "messages": to_wire_messages(messages),
        }
        if tools:
            params["tools"] = to_wire_tools(tools)
        try:
            if self.model in FALLBACK_MODELS:
                resp = await self._client.beta.messages.create(
                    **params, betas=[FALLBACK_BETA], fallbacks="default"
                )
            else:
                resp = await self._client.messages.create(**params)
        except Exception as exc:  # noqa: BLE001 - normalised for the agent loop
            raise ProviderError(f"anthropic request failed: {exc}") from exc
        return from_wire_response(resp, self.model)
