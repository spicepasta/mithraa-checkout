"""Google (Gemini) adapter using the google-genai SDK.

Automatic function calling is disabled: our loop executes tools itself so
every call is logged and gated.
"""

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


def to_wire_config(system: str, tools: Sequence[ToolSpec]) -> dict[str, Any]:
    config: dict[str, Any] = {
        "system_instruction": system,
        "automatic_function_calling": {"disable": True},
    }
    if tools:
        config["tools"] = [
            {
                "function_declarations": [
                    {
                        "name": t.name,
                        "description": t.description,
                        "parameters_json_schema": t.parameters,
                    }
                    for t in tools
                ]
            }
        ]
    return config


def _model_turn(m: Message) -> Any:
    if m.raw is not None and m.raw_provider == "google":
        return m.raw  # replay verbatim: keeps thought signatures valid
    parts: list[dict[str, Any]] = []
    if m.text:
        parts.append({"text": m.text})
    parts.extend(
        {"function_call": {"name": c.name, "args": c.arguments}} for c in m.tool_calls
    )
    return {"role": "model", "parts": parts}


def to_wire_contents(messages: Sequence[Message]) -> list[Any]:
    """Consecutive tool results are merged into one user turn."""
    out: list[Any] = []
    pending: list[dict[str, Any]] = []

    def flush() -> None:
        if pending:
            out.append({"role": "user", "parts": list(pending)})
            pending.clear()

    for m in messages:
        if m.role == "tool":
            pending.append(
                {
                    "function_response": {
                        "name": m.tool_name,
                        "response": {"error" if m.is_error else "result": m.text},
                    }
                }
            )
            continue
        flush()
        if m.role == "user":
            out.append({"role": "user", "parts": [{"text": m.text}]})
        else:
            out.append(_model_turn(m))
    flush()
    return out


def _stop(finish_reason: Any, has_calls: bool) -> StopReason:
    if has_calls:
        return "tool_calls"
    reason = str(getattr(finish_reason, "name", finish_reason) or "").upper()
    if reason.endswith("STOP"):
        return "end"
    if "MAX_TOKENS" in reason:
        return "max_tokens"
    if any(k in reason for k in ("SAFETY", "PROHIBITED", "BLOCKLIST")):
        return "refusal"
    return "other"


def from_wire_response(resp: Any, model: str) -> LLMResponse:
    if not resp.candidates:
        raise ProviderError("google returned no candidates")
    cand = resp.candidates[0]
    content = cand.content
    parts = list(getattr(content, "parts", None) or [])
    text = "".join(p.text for p in parts if getattr(p, "text", None))
    calls = tuple(
        ToolCall(
            id=getattr(p.function_call, "id", None) or f"call_{i}_{p.function_call.name}",
            name=p.function_call.name,
            arguments=dict(p.function_call.args or {}),
        )
        for i, p in enumerate(parts)
        if getattr(p, "function_call", None)
    )
    usage = getattr(resp, "usage_metadata", None)
    return LLMResponse(
        message=Message(
            role="assistant",
            text=text,
            tool_calls=calls,
            raw=content,
            raw_provider="google",
        ),
        stop=_stop(getattr(cand, "finish_reason", None), bool(calls)),
        usage=Usage(
            input_tokens=getattr(usage, "prompt_token_count", None),
            output_tokens=getattr(usage, "candidates_token_count", None),
        ),
        provider="google",
        model=model,
    )


class GoogleProvider:
    name = "google"

    def __init__(
        self, model: str, client: Any = None, api_key: str | None = None
    ) -> None:
        if client is None:
            from google import genai

            client = genai.Client(api_key=api_key)
        self.model = model
        self._client = client

    async def complete(
        self, system: str, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> LLMResponse:
        try:
            resp = await self._client.aio.models.generate_content(
                model=self.model,
                contents=to_wire_contents(messages),
                config=to_wire_config(system, tools),
            )
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"google request failed: {exc}") from exc
        return from_wire_response(resp, self.model)
