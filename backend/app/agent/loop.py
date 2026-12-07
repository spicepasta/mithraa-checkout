"""Provider-agnostic tool-use loop for the shopping agent."""

from __future__ import annotations

import time
from dataclasses import dataclass, replace

from app.agent.prompts import build_system_prompt
from app.agent.session import Session
from app.agent.tools import TOOL_SPECS, execute_tool
from app.events import EventBus, Kind, Lane
from app.llm import LLMProvider, Message, ProviderError
from app.payments.flow import PaymentsContext

DEFAULT_MAX_TURNS = 10
# Tools that act on the merchant's systems; the rest are agent/UI-side.
MERCHANT_TOOLS = frozenset({"search_catalog", "view_cart", "add_to_cart",
                            "remove_from_cart", "start_checkout"})
SA = Lane.SHOPPING_AGENT


@dataclass(frozen=True)
class TurnResult:
    session: Session
    reply: str
    stopped_reason: str
    displays: tuple[dict, ...] = ()  # product cards etc. for the chat UI


def _log_llm(bus: EventBus, s: Session, provider: LLMProvider, resp, ms: int) -> None:
    calls = [c.name for c in resp.message.tool_calls]
    summary = (
        f"Model chose tools: {', '.join(calls)}" if calls else "Model replied to the user"
    )
    bus.emit(s.id, SA, Kind.LLM_CALL, summary, {
        "provider": resp.provider or provider.name,
        "model": resp.model or provider.model,
        "stop": resp.stop,
        "latency_ms": ms,
        "input_tokens": resp.usage.input_tokens,
        "output_tokens": resp.usage.output_tokens,
        "tool_calls": [{"name": c.name, "arguments": c.arguments}
                       for c in resp.message.tool_calls],
    })


def _run_tools(bus: EventBus, session: Session, msg: Message,
               ctx: PaymentsContext | None) -> tuple[Session, list[dict]]:
    results: list[Message] = []
    displays: list[dict] = []
    for call in msg.tool_calls:
        bus.emit(session.id, SA, Kind.TOOL_CALL, f"Agent calls {call.name}",
                 {"id": call.id, "name": call.name, "arguments": call.arguments})
        outcome = execute_tool(call.name, call.arguments, session, ctx)
        session = outcome.session
        if outcome.display is not None:
            displays.append(outcome.display)
        lane = Lane.MERCHANT if call.name in MERCHANT_TOOLS else SA
        bus.emit(session.id, lane, Kind.TOOL_RESULT,
                 f"{call.name} {'failed' if outcome.is_error else 'returned'}",
                 {"id": call.id, "is_error": outcome.is_error,
                  "result": outcome.result})
        results.append(Message(role="tool", text=outcome.text, tool_call_id=call.id,
                               tool_name=call.name, is_error=outcome.is_error))
    return replace(session, history=(*session.history, *results)), displays


async def run_turn(
    provider: LLMProvider,
    bus: EventBus,
    session: Session,
    user_text: str,
    max_turns: int = DEFAULT_MAX_TURNS,
    ctx: PaymentsContext | None = None,
) -> TurnResult:
    bus.emit(session.id, SA, Kind.USER_MESSAGE, "User message", {"text": user_text})
    session = replace(
        session, history=(*session.history, Message(role="user", text=user_text))
    )
    system = build_system_prompt(session.catalog)
    displays: list[dict] = []
    for _ in range(max_turns):
        started = time.perf_counter()
        try:
            resp = await provider.complete(system, session.history, TOOL_SPECS)
        except ProviderError as exc:
            bus.emit(session.id, SA, Kind.ERROR, "Model call failed", {"error": str(exc)})
            return TurnResult(session, "Sorry, I could not reach the model.", "error",
                              tuple(displays))
        _log_llm(bus, session, provider,
                 resp, int((time.perf_counter() - started) * 1000))
        session = replace(session, history=(*session.history, resp.message))
        if resp.stop == "tool_calls" and resp.message.tool_calls:
            session, new_displays = _run_tools(bus, session, resp.message, ctx)
            displays.extend(new_displays)
            continue
        reply = resp.message.text or _fallback_reply(resp.stop)
        bus.emit(session.id, SA, Kind.AGENT_MESSAGE, "Agent replied", {"text": reply})
        return TurnResult(session, reply, resp.stop, tuple(displays))
    bus.emit(session.id, SA, Kind.ERROR, f"Stopped after {max_turns} model calls", {})
    return TurnResult(session, "I hit my step limit for this request.", "max_turns",
                      tuple(displays))


def _fallback_reply(stop: str) -> str:
    if stop == "refusal":
        return "I can't help with that request."
    if stop == "max_tokens":
        return "My reply was cut off. Could you ask again?"
    return "Done."
