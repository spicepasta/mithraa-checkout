"""OpenAI adapter (Chat Completions with function tools)."""

from __future__ import annotations

import json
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

_STOP_MAP: dict[str, StopReason] = {
    "stop": "end",
    "tool_calls": "tool_calls",
    "length": "max_tokens",
    "content_filter": "refusal",
}


def to_wire_tools(tools: Sequence[ToolSpec]) -> list[dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": t.name,
                "description": t.description,
                "parameters": t.parameters,
            },
        }
        for t in tools
    ]


def to_wire_messages(system: str, messages: Sequence[Message]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for m in messages:
        if m.role == "user":
            out.append({"role": "user", "content": m.text})
        elif m.role == "tool":
            out.append(
                {"role": "tool", "tool_call_id": m.tool_call_id, "content": m.text}
            )
        else:
            msg: dict[str, Any] = {"role": "assistant", "content": m.text or None}
            if m.tool_calls:
                msg["tool_calls"] = [
                    {
                        "id": c.id,
                        "type": "function",
                        "function": {
                            "name": c.name,
                            "arguments": json.dumps(c.arguments),
                        },
                    }
                    for c in m.tool_calls
                ]
            out.append(msg)
    return out


def _parse_args(raw: str | None, name: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw or "{}")
    except json.JSONDecodeError as exc:
        raise ProviderError(f"openai returned invalid JSON args for {name}") from exc
    if not isinstance(parsed, dict):
        raise ProviderError(f"openai returned non-object args for {name}")
    return parsed


def from_wire_response(resp: Any, model: str) -> LLMResponse:
    if not resp.choices:
        raise ProviderError("openai returned no choices")
    choice = resp.choices[0]
    msg = choice.message
    calls = tuple(
        ToolCall(
            id=c.id,
            name=c.function.name,
            arguments=_parse_args(c.function.arguments, c.function.name),
        )
        for c in (msg.tool_calls or [])
    )
    usage = getattr(resp, "usage", None)
    return LLMResponse(
        message=Message(role="assistant", text=msg.content or "", tool_calls=calls),
        stop=_STOP_MAP.get(choice.finish_reason or "", "other"),
        usage=Usage(
            input_tokens=getattr(usage, "prompt_tokens", None),
            output_tokens=getattr(usage, "completion_tokens", None),
        ),
        provider="openai",
        model=getattr(resp, "model", None) or model,
    )


class OpenAIProvider:
    name = "openai"

    def __init__(
        self, model: str, client: Any = None, api_key: str | None = None
    ) -> None:
        if client is None:
            import openai

            client = openai.AsyncOpenAI(api_key=api_key, timeout=60.0, max_retries=2)
        self.model = model
        self._client = client

    async def complete(
        self, system: str, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> LLMResponse:
        params: dict[str, Any] = {
            "model": self.model,
            "messages": to_wire_messages(system, messages),
        }
        if tools:
            params["tools"] = to_wire_tools(tools)
        try:
            resp = await self._client.chat.completions.create(**params)
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"openai request failed: {exc}") from exc
        return from_wire_response(resp, self.model)
