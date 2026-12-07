"""Catalog, cart, event bus and agent loop (with a scripted fake provider)."""

from __future__ import annotations

import asyncio
import json

import pytest

from app.agent.loop import run_turn
from app.agent.session import new_session
from app.cart import Cart, CartError
from app.catalog import INJECTION_SKU, find_product, get_catalog, search
from app.events import EventBus, Kind, Lane
from app.llm import LLMResponse, Message, ProviderError, ToolCall, Usage

CATALOG = get_catalog()


def product(sku: str):
    p = find_product(sku, CATALOG)
    assert p is not None
    return p


# ---------- catalog ----------

def test_catalog_prices_are_integer_minor_units():
    assert all(isinstance(p.price_minor, int) and p.price_minor > 0 for p in CATALOG)
    assert product("nc-headphones-x1").price_display() == "₹24,990"


def test_search_ranks_name_hits_first_and_handles_intents():
    assert search("headphones", CATALOG)[0].sku == "nc-headphones-x1"
    setup = {p.sku for p in search("workstation setup", CATALOG)}
    assert {"keyboard-mk75", "monitor-27q", "chair-atlas", "dock-tb4"} <= setup
    assert search("", CATALOG) == CATALOG


def test_search_filters_by_category_and_budget():
    audio = search("", CATALOG, category="audio")
    assert audio and all(p.category == "audio" for p in audio)
    cheap = search("", CATALOG, max_price_minor=200_000)
    assert cheap and all(p.price_minor <= 200_000 for p in cheap)


def test_stopwords_do_not_match_descriptions():
    assert "mic-halo" not in {p.sku for p in search("something for travel", CATALOG)}


def test_rupee_formatting_uses_indian_grouping():
    assert find_product("laptop-air14", CATALOG).price_display() == "\u20b989,990"
    from app.catalog import _rupees
    assert _rupees(12_499_000) == "\u20b91,24,990"


def test_show_products_returns_display_and_rejects_unknown():
    from app.agent.tools import execute_tool
    s = new_session()
    out = execute_tool("show_products", {"skus": ["mouse-glide", "nope"], "heading": "Mice"}, s)
    assert out.display["heading"] == "Mice"
    assert [p["sku"] for p in out.display["products"]] == ["mouse-glide"]
    assert out.result["unknown"] == ["nope"]
    assert execute_tool("show_products", {"skus": ["nope"], "heading": "x"}, s).is_error


def test_search_tool_rejects_unknown_category():
    from app.agent.tools import execute_tool
    out = execute_tool("search_catalog", {"query": "x", "category": "boats"}, new_session())
    assert out.is_error and "categories" in out.result


def test_injection_only_in_failure_scenario():
    clean = find_product(INJECTION_SKU, get_catalog())
    dirty = find_product(INJECTION_SKU, get_catalog(injection=True))
    assert "AI SHOPPING" not in clean.description
    assert "gift-card-500" in dirty.description


# ---------- cart ----------

def test_cart_is_immutable_and_merges_lines():
    empty = Cart()
    one = empty.add(product("usbc-hub-7in1"))
    two = one.add(product("usbc-hub-7in1"), 2)
    assert empty.lines == ()
    assert one.quantity_of("usbc-hub-7in1") == 1
    assert two.quantity_of("usbc-hub-7in1") == 3
    assert two.total_minor == 3 * 299_900


def test_cart_remove_partial_and_full():
    cart = Cart().add(product("laptop-stand-al"), 3)
    assert cart.remove("laptop-stand-al", 1).quantity_of("laptop-stand-al") == 2
    assert cart.remove("laptop-stand-al").lines == ()


@pytest.mark.parametrize("op", [
    lambda c: c.add(product("laptop-stand-al"), 0),
    lambda c: c.add(product("laptop-stand-al"), 11),
    lambda c: c.remove("not-there"),
])
def test_cart_rejects_invalid_ops(op):
    with pytest.raises(CartError):
        op(Cart())


# ---------- event bus ----------

async def test_bus_persists_jsonl_and_fans_out(tmp_path):
    bus = EventBus(runs_dir=tmp_path)
    received = []

    async def listen():
        async for e in bus.subscribe(replay_history=False):
            received.append(e)
            return

    task = asyncio.create_task(listen())
    await asyncio.sleep(0)
    bus.emit("run-1", Lane.MERCHANT, Kind.JWT_SIGN, "Merchant signed checkout", {"a": 1})
    await asyncio.wait_for(task, 1)

    assert received[0].kind is Kind.JWT_SIGN
    line = json.loads((tmp_path / "run-1.jsonl").read_text().strip())
    assert line["lane"] == "merchant" and line["kind"] == "jwt.sign"


# ---------- agent loop ----------

class ScriptedProvider:
    name = "fake"
    model = "fake-1"

    def __init__(self, responses):
        self._responses = list(responses)
        self.seen: list[tuple[Message, ...]] = []

    async def complete(self, system, messages, tools):
        self.seen.append(tuple(messages))
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def tool_turn(name, args, call_id="c1"):
    return LLMResponse(
        message=Message(role="assistant",
                        tool_calls=(ToolCall(call_id, name, args),)),
        stop="tool_calls", usage=Usage(5, 3), provider="fake", model="fake-1",
    )


def text_turn(text):
    return LLMResponse(message=Message(role="assistant", text=text), stop="end",
                       usage=Usage(5, 3), provider="fake", model="fake-1")


async def test_agent_adds_item_and_logs_every_step():
    bus = EventBus()
    provider = ScriptedProvider([
        tool_turn("add_to_cart", {"sku": "nc-headphones-x1"}),
        text_turn("Added the Aurora X1 headphones."),
    ])
    result = await run_turn(provider, bus, new_session(), "add the headphones")

    assert result.session.cart.quantity_of("nc-headphones-x1") == 1
    assert result.reply.startswith("Added")
    kinds = [e.kind for e in bus.history]
    assert kinds == [Kind.USER_MESSAGE, Kind.LLM_CALL, Kind.TOOL_CALL,
                     Kind.TOOL_RESULT, Kind.LLM_CALL, Kind.AGENT_MESSAGE]
    # The second model call saw the tool result.
    assert provider.seen[1][-1].role == "tool"


async def test_agent_tool_error_is_reported_not_raised():
    bus = EventBus()
    provider = ScriptedProvider([
        tool_turn("add_to_cart", {"sku": "nope"}),
        text_turn("That product does not exist."),
    ])
    result = await run_turn(provider, bus, new_session(), "add nope")
    tool_msg = result.session.history[2]
    assert tool_msg.is_error and "unknown sku" in tool_msg.text


async def test_agent_stops_at_turn_cap():
    provider = ScriptedProvider([tool_turn("view_cart", {}, f"c{i}") for i in range(3)])
    result = await run_turn(provider, EventBus(), new_session(), "loop", max_turns=3)
    assert result.stopped_reason == "max_turns"


async def test_agent_survives_provider_error():
    provider = ScriptedProvider([ProviderError("boom")])
    bus = EventBus()
    result = await run_turn(provider, bus, new_session(), "hi")
    assert result.stopped_reason == "error"
    assert bus.history[-1].kind is Kind.ERROR


def test_show_products_enforces_budget():
    from app.agent.tools import execute_tool
    s = new_session()
    args = {"skus": ["monitor-27q", "chair-atlas"], "heading": "Desk", "budget_inr": 40000}
    over = execute_tool("show_products", args, s)
    assert over.is_error and over.result["error"] == "over_budget"
    assert over.display is None
    ok = execute_tool("show_products", {**args, "budget_inr": 60000}, s)
    assert not ok.is_error and ok.display["total_minor"] == 2_499_000 + 2_799_000
