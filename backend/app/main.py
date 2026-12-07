"""FastAPI entrypoint.

Run locally:  uv run uvicorn app.main:app --reload
This server is for local demos only; the public site uses replay mode.
"""

from __future__ import annotations

import logging
import os
from dataclasses import replace
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agent.loop import DEFAULT_MAX_TURNS, run_turn
from app.agent.session import Session, SessionStore
from app.cart import Cart, CartError
from app.store_config import load_store
from app.demo_tests import TAMPERED_LISTING, validate_tests
from app.agent.tools import product_view
from app.catalog import COLLECTIONS, CURRENCY, MERCHANT_NAME, category_summary, find_sellable, get_catalog
from app.events import EventBus, Kind, Lane
from app.keys import generate_all, public_jwks
from app.llm import ConfigError, LLMProvider, Message, create_provider
from app.payments.credential_provider import CredentialProvider
from app.payments.flow import PaymentsContext, approve
from app.payments.models import CheckoutError, Order, PendingApproval

load_dotenv()
logger = logging.getLogger(__name__)

RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"

app = FastAPI(title="AP2 Agentic Checkout Demo")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

bus = EventBus(runs_dir=RUNS_DIR)
sessions = SessionStore()
keys = generate_all()
payments = PaymentsContext(bus=bus, keys=keys, cp=CredentialProvider())
_provider: LLMProvider | None = None


def get_provider() -> LLMProvider:
    global _provider
    if _provider is None:
        try:
            _provider = create_provider()
        except ConfigError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    return _provider


class NewSessionRequest(BaseModel):
    tests: list[str] = Field(default_factory=list, max_length=16)


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=2000)


class AddItemsRequest(BaseModel):
    skus: list[str] = Field(min_length=1, max_length=12)


class RemoveItemRequest(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    quantity: int | None = Field(default=None, ge=1, le=10)  # None removes the line


class ApproveRequest(BaseModel):
    approval_id: str = Field(min_length=1, max_length=64)
    instrument_id: str = Field(min_length=1, max_length=64)


def approval_view(a: PendingApproval | None) -> dict | None:
    """What the Trusted Surface renders: the merchant-signed cart, not the
    live cart."""
    if a is None:
        return None
    payload = a.checkout.payload
    return {
        "id": a.id,
        "checkout_id": a.checkout.checkout_id,
        "merchant": payload.get("merchant", {}).get("name"),
        "lines": [
            {"name": li["item"]["title"], "quantity": li["quantity"],
             "unit_price_minor": li["item"]["price"],
             "total_minor": li["totals"][0]["amount"]}
            for li in payload.get("line_items", [])
        ],
        "total_minor": a.checkout.total_minor,
        "currency": a.checkout.currency,
        "checkout_hash": a.checkout.checkout_hash,
        "instruments": [i.__dict__ for i in a.instruments],
        "expires_at": a.expires_at,
    }


def order_view(o: Order) -> dict:
    return {
        "order_id": o.order_id,
        "payment_id": o.payment_id,
        "total_minor": o.total_minor,
        "currency": o.currency,
        "instrument": o.instrument.description,
    }


def _add_all(cart: Cart, products: list) -> Cart:
    """Add one of each product, all-or-nothing (CartError propagates)."""
    for product in products:
        cart = cart.add(product, 1)
    return cart


def _join_names(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _require_session(session_id: str) -> Session:
    session = sessions.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="unknown session")
    return session


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/catalog")
async def catalog(response: Response) -> dict:
    response.headers["Cache-Control"] = "public, max-age=3600"
    catalog_items = get_catalog()
    return {
        "merchant": MERCHANT_NAME,
        "currency": CURRENCY,
        "categories": [{"slug": s, "label": label, "count": n}
                       for s, label, n in category_summary(catalog_items)],
        "collections": [{"handle": h, "title": t} for h, t in COLLECTIONS.items()],
        "products": [product_view(p) for p in catalog_items],
    }


@app.get("/api/store")
async def store(response: Response) -> dict:
    response.headers["Cache-Control"] = "public, max-age=300"
    return load_store().public()


@app.get("/api/keys")
async def jwks(response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"  # regenerated per process
    return public_jwks(keys)


@app.post("/api/sessions")
async def create_session(req: NewSessionRequest) -> dict:
    try:
        tests = validate_tests(req.tests)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    s = sessions.create(injection=TAMPERED_LISTING in tests)
    return {"session_id": s.id, "cart": s.cart.to_dict(), "tests": sorted(tests)}


@app.post("/api/sessions/{session_id}/cart")
async def add_items(session_id: str, req: AddItemsRequest, response: Response) -> dict:
    """Direct add from product cards: no LLM turn, but the agent is told via history."""
    response.headers["Cache-Control"] = "no-store"
    async with sessions.lock(session_id):
        session = _require_session(session_id)
        skus = list(dict.fromkeys(req.skus))
        products = [find_sellable(sku, session.catalog) for sku in skus]
        missing = [sku for sku, p in zip(skus, products) if p is None]
        if missing:
            raise HTTPException(status_code=422, detail=f"unknown product(s): {', '.join(missing)}")
        try:
            cart = _add_all(session.cart, products)
        except CartError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        names = [p.name for p in products]
        note = Message(role="user", text=(
            f"[Store] I added {_join_names(names)} to my cart using the product cards. "
            f"Cart total is now {cart.total_minor / 100:.2f} {CURRENCY}."
        ))
        sessions.save(replace(session, cart=cart, approval=None,
                              history=(*session.history, note)))
        bus.emit(session.id, Lane.MERCHANT, Kind.INFO,
                 f"Shopper added {len(names)} item(s) from product cards",
                 {"skus": skus, "cart_total_minor": cart.total_minor})
    return {"cart": cart.to_dict(), "added": names}


@app.post("/api/sessions/{session_id}/cart/remove")
async def remove_item(session_id: str, req: RemoveItemRequest, response: Response) -> dict:
    """Direct remove/decrement from the cart UI; the agent is told via history."""
    response.headers["Cache-Control"] = "no-store"
    async with sessions.lock(session_id):
        session = _require_session(session_id)
        line = next((l for l in session.cart.lines if l.sku == req.sku), None)
        if line is None:
            raise HTTPException(status_code=404, detail="item is not in the cart")
        cart = session.cart.remove(req.sku, req.quantity)
        removed = line.quantity - cart.quantity_of(req.sku)
        note = Message(role="user", text=(
            f"[Store] I removed {removed} x {line.name} from my cart. "
            f"Cart total is now {cart.total_minor / 100:.2f} {CURRENCY}."
        ))
        sessions.save(replace(session, cart=cart, approval=None,
                              history=(*session.history, note)))
        bus.emit(session.id, Lane.MERCHANT, Kind.INFO,
                 f"Shopper removed {removed} x {line.name} from the cart",
                 {"sku": req.sku, "cart_total_minor": cart.total_minor})
    return {"cart": cart.to_dict(), "removed": line.name, "quantity": removed}


@app.post("/api/chat")
async def chat(req: ChatRequest, response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    session = _require_session(req.session_id)
    provider = get_provider()
    max_turns = int(os.environ.get("AGENT_MAX_TURNS", DEFAULT_MAX_TURNS))
    async with sessions.lock(req.session_id):
        session = sessions.get(req.session_id) or session
        result = await run_turn(provider, bus, session, req.message, max_turns, payments)
        sessions.save(result.session)
    return {
        "reply": result.reply,
        "stopped_reason": result.stopped_reason,
        "cart": result.session.cart.to_dict(),
        "approval": approval_view(result.session.approval),
        "displays": list(result.displays),
    }


@app.post("/api/sessions/{session_id}/approve")
async def approve_checkout(session_id: str, req: ApproveRequest, response: Response) -> dict:
    """Trusted Surface endpoint. Only the user's click reaches this; the
    agent has no tool that calls it."""
    response.headers["Cache-Control"] = "no-store"
    async with sessions.lock(session_id):
        session = _require_session(session_id)
        pending = session.approval
        if pending is None or pending.id != req.approval_id:
            raise HTTPException(status_code=409, detail="no matching approval pending")
        try:
            order = approve(payments, session.id, pending, req.instrument_id)
        except CheckoutError as exc:
            sessions.save(replace(session, approval=None))
            raise HTTPException(status_code=422, detail=exc.reason) from exc
        note = Message(role="user", text=(
            f"[Approval screen] I approved and paid {order.total_minor / 100:.2f} "
            f"{order.currency} with {order.instrument.description}. "
            f"Order {order.order_id} is confirmed."
        ))
        sessions.save(replace(session, approval=None, cart=Cart(),
                              orders=(*session.orders, order),
                              history=(*session.history, note)))
    return {"order": order_view(order), "cart": Cart().to_dict()}


@app.post("/api/sessions/{session_id}/decline")
async def decline_checkout(session_id: str) -> dict:
    async with sessions.lock(session_id):
        session = _require_session(session_id)
        if session.approval is not None:
            bus.emit(session.id, Lane.TRUSTED_SURFACE, Kind.APPROVAL,
                     "You declined. Nothing was signed or charged.", {})
        note = Message(role="user", text="[Approval screen] I declined the payment.")
        sessions.save(replace(session, approval=None,
                              history=(*session.history, note)))
    return {"declined": True}


@app.get("/api/events")
async def events() -> StreamingResponse:
    async def stream():
        async for event in bus.subscribe():
            # No `event:` field: every kind arrives on EventSource.onmessage.
            yield f"id: {event.seq}\ndata: {event.to_json()}\n\n"

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
