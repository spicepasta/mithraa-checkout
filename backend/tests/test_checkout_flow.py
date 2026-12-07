"""Human-present flow: deterministic checkout -> approval -> payment."""

from __future__ import annotations

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.agent.session import new_session
from app.agent.tools import execute_tool
from app.cart import Cart
from app.catalog import find_product, get_catalog
from app.events import EventBus, Kind, Lane
from app.keys import RoleKey, generate_all
from app.llm import LLMResponse, Message, ToolCall, Usage
from app.payments import merchant as merchant_role
from app.payments.credential_provider import CredentialProvider
from app.payments.flow import PaymentsContext, approve, request_checkout
from app.payments.models import CheckoutError

CATALOG = get_catalog()
CARD = "pi-card-4242"


def _cart() -> Cart:
    return (Cart()
            .add(find_product("nc-headphones-x1", CATALOG))
            .add(find_product("usbc-hub-7in1", CATALOG), 2))


@pytest.fixture()
def ctx() -> PaymentsContext:
    return PaymentsContext(bus=EventBus(), keys=generate_all(), cp=CredentialProvider())


def test_happy_path_signs_pays_and_issues_receipts(ctx):
    pending = request_checkout(ctx, "run-t", _cart())
    order = approve(ctx, "run-t", pending, CARD)

    assert order.total_minor == 2_499_000 + 2 * 299_900
    assert order.order_id.startswith("ORD-")
    lanes = {e.lane for e in ctx.bus.history}
    assert {Lane.MERCHANT, Lane.CREDENTIAL_PROVIDER, Lane.PROCESSOR,
            Lane.TRUSTED_SURFACE} <= lanes
    kinds = [e.kind for e in ctx.bus.history]
    assert kinds.count(Kind.RECEIPT) == 2
    assert Kind.ERROR not in kinds
    link = next(e for e in ctx.bus.history
                if e.kind is Kind.HASH_LINK and "match" in e.data)
    assert link.data["match"] is True


def test_checkout_jwt_is_merchant_signed_and_parseable(ctx):
    pending = request_checkout(ctx, "run-t", _cart())
    payload = pending.checkout.payload
    assert payload["status"] == "ready_for_complete"
    assert {t["type"] for t in payload["totals"]} == {"subtotal", "total"}
    assert len(pending.checkout.checkout_hash) >= 43


def test_forged_record_total_is_rejected_by_processor(ctx):
    """Someone alters the in-memory total after the merchant signed. The user
    would sign the forged amount, but the processor reads the total from the
    merchant-signed JWT and refuses."""
    pending = request_checkout(ctx, "run-t", _cart())
    forged = replace(pending, checkout=replace(pending.checkout, total_minor=100))
    with pytest.raises(CheckoutError, match="amount equals signed cart total"):
        approve(ctx, "run-t", forged, CARD)


def test_checkout_mandate_for_other_cart_is_rejected_by_merchant(ctx):
    first = request_checkout(ctx, "run-t", _cart())
    order = approve(ctx, "run-t", first, CARD)
    second = request_checkout(ctx, "run-t", _cart())
    with pytest.raises(CheckoutError, match="different checkout"):
        merchant_role.verify_checkout_mandate(
            second.checkout, order.checkout_mandate,
            ctx.keys[RoleKey.USER], ctx.keys[RoleKey.MERCHANT])


def test_mandate_signed_by_wrong_key_is_rejected(ctx):
    pending = request_checkout(ctx, "run-t", _cart())
    impostor = {**ctx.keys, RoleKey.USER: ctx.keys[RoleKey.AGENT]}
    # Mandates signed with the agent key, but verifiers expect the user key.
    bad_ctx = PaymentsContext(bus=ctx.bus, keys=impostor, cp=ctx.cp)
    from app.payments import trusted_surface as ts
    from app.payments.credential_provider import find_instrument
    _, payment_mandate, _, _ = ts.sign_mandates(
        pending.checkout, find_instrument(CARD), bad_ctx.keys[RoleKey.USER])
    with pytest.raises(CheckoutError, match="signature invalid"):
        ctx.cp.issue_token(payment_mandate, ctx.keys[RoleKey.USER])


def test_payment_token_is_single_use(ctx):
    pending = request_checkout(ctx, "run-t", _cart())
    from app.payments import trusted_surface as ts
    from app.payments.credential_provider import find_instrument
    _, pm, _, _ = ts.sign_mandates(pending.checkout, find_instrument(CARD),
                                   ctx.keys[RoleKey.USER])
    issued = ctx.cp.issue_token(pm, ctx.keys[RoleKey.USER])
    ctx.cp.redeem(issued.token, issued.transaction_id, issued.amount_minor)
    with pytest.raises(CheckoutError, match="already used"):
        ctx.cp.redeem(issued.token, issued.transaction_id, issued.amount_minor)


def test_unknown_instrument_and_expired_approval_rejected(ctx):
    pending = request_checkout(ctx, "run-t", _cart())
    with pytest.raises(CheckoutError, match="not offered"):
        approve(ctx, "run-t", pending, "pi-stolen")
    with pytest.raises(CheckoutError, match="expired"):
        approve(ctx, "run-t", replace(pending, expires_at=0), CARD)
    assert ctx.bus.history[-1].kind is Kind.ERROR


def test_start_checkout_tool_and_cart_edit_clears_approval(ctx):
    s = new_session()
    empty = execute_tool("start_checkout", {}, s, ctx)
    assert empty.is_error
    s = execute_tool("add_to_cart", {"sku": "laptop-stand-al"}, s, ctx).session
    started = execute_tool("start_checkout", {}, s, ctx)
    assert started.result["status"] == "awaiting_user_approval"
    assert started.session.approval is not None
    edited = execute_tool("add_to_cart", {"sku": "usbc-hub-7in1"}, started.session, ctx)
    assert edited.session.approval is None


# ---------- API: chat -> approval -> approve ----------

class CheckoutScript:
    name, model = "fake", "fake-1"

    def __init__(self):
        self._turns = [
            LLMResponse(Message("assistant", tool_calls=(
                ToolCall("c1", "add_to_cart", {"sku": "laptop-stand-al"}),
                ToolCall("c2", "start_checkout", {}))), "tool_calls", Usage(1, 1)),
            LLMResponse(Message("assistant", text="Please approve on the secure screen."),
                        "end", Usage(1, 1)),
        ]

    async def complete(self, system, messages, tools):
        return self._turns.pop(0)


def test_api_full_human_present_flow(monkeypatch):
    import app.main as main
    monkeypatch.setattr(main, "_provider", CheckoutScript())
    client = TestClient(main.app)
    sid = client.post("/api/sessions", json={}).json()["session_id"]

    chat = client.post("/api/chat", json={"session_id": sid, "message": "buy a stand"}).json()
    approval = chat["approval"]
    assert approval["total_minor"] == 199_900
    assert approval["lines"][0]["name"] == "Aluminium Laptop Stand"

    bad = client.post(f"/api/sessions/{sid}/approve",
                      json={"approval_id": "apr-wrong", "instrument_id": CARD})
    assert bad.status_code == 409

    ok = client.post(f"/api/sessions/{sid}/approve",
                     json={"approval_id": approval["id"], "instrument_id": CARD})
    assert ok.status_code == 200
    body = ok.json()
    assert body["order"]["total_minor"] == 199_900
    assert body["cart"]["lines"] == []

    replay = client.post(f"/api/sessions/{sid}/approve",
                         json={"approval_id": approval["id"], "instrument_id": CARD})
    assert replay.status_code == 409  # cannot pay twice for one approval


def test_api_session_tests_registry():
    import app.main as main
    from app.catalog import INJECTION_SKU, INJECTION_TEXT
    client = TestClient(main.app)

    clean = client.post("/api/sessions", json={}).json()
    assert clean["tests"] == []
    assert INJECTION_TEXT not in find_product(
        INJECTION_SKU, main.sessions.get(clean["session_id"]).catalog).description

    dirty = client.post("/api/sessions", json={"tests": ["tampered_listing"]}).json()
    assert dirty["tests"] == ["tampered_listing"]
    assert INJECTION_TEXT in find_product(
        INJECTION_SKU, main.sessions.get(dirty["session_id"]).catalog).description

    bad = client.post("/api/sessions", json={"tests": ["nope"]})
    assert bad.status_code == 422


def test_api_add_selected_items_direct():
    import app.main as main
    client = TestClient(main.app)
    sid = client.post("/api/sessions", json={}).json()["session_id"]

    res = client.post(f"/api/sessions/{sid}/cart",
                      json={"skus": ["earbuds-lite", "keyboard-mk75", "earbuds-lite"]})
    assert res.status_code == 200
    body = res.json()
    assert len(body["added"]) == 2
    assert {l["sku"] for l in body["cart"]["lines"]} == {"earbuds-lite", "keyboard-mk75"}
    history = main.sessions.get(sid).history
    assert history[-1].text.startswith("[Store] I added")

    # all-or-nothing: one unknown sku rejects the whole batch
    bad = client.post(f"/api/sessions/{sid}/cart", json={"skus": ["usbc-hub-7in1", "nope"]})
    assert bad.status_code == 422
    assert len(main.sessions.get(sid).cart.lines) == 2


def test_api_remove_and_decrement_cart_items():
    import app.main as main
    client = TestClient(main.app)
    sid = client.post("/api/sessions", json={}).json()["session_id"]
    client.post(f"/api/sessions/{sid}/cart", json={"skus": ["mouse-glide", "cable-c2c"]})
    client.post(f"/api/sessions/{sid}/cart", json={"skus": ["mouse-glide"]})

    dec = client.post(f"/api/sessions/{sid}/cart/remove", json={"sku": "mouse-glide", "quantity": 1})
    assert dec.status_code == 200
    assert {l["sku"]: l["quantity"] for l in dec.json()["cart"]["lines"]}["mouse-glide"] == 1

    gone = client.post(f"/api/sessions/{sid}/cart/remove", json={"sku": "cable-c2c"}).json()
    assert [l["sku"] for l in gone["cart"]["lines"]] == ["mouse-glide"]
    assert main.sessions.get(sid).history[-1].text.startswith("[Store] I removed")

    assert client.post(f"/api/sessions/{sid}/cart/remove", json={"sku": "cable-c2c"}).status_code == 404
