"""Per-shopper session state (immutable) and an in-memory store."""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field

from app.cart import Cart
from app.catalog import Product, get_catalog
from app.llm import Message
from app.payments.models import Order, PendingApproval


@dataclass(frozen=True)
class Session:
    id: str
    catalog: tuple[Product, ...]
    cart: Cart = field(default_factory=Cart)
    history: tuple[Message, ...] = ()
    injection: bool = False
    approval: PendingApproval | None = None  # awaiting the Trusted Surface
    orders: tuple[Order, ...] = ()


def new_session(*, injection: bool = False) -> Session:
    return Session(
        id=f"run-{uuid.uuid4().hex[:12]}",
        catalog=get_catalog(injection=injection),
        injection=injection,
    )


class SessionStore:
    """Holds the latest Session per id. A per-session lock serialises turns
    so two concurrent messages cannot fork the conversation."""

    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def create(self, *, injection: bool = False) -> Session:
        session = new_session(injection=injection)
        self._sessions = {**self._sessions, session.id: session}
        return session

    def get(self, session_id: str) -> Session | None:
        return self._sessions.get(session_id)

    def save(self, session: Session) -> None:
        self._sessions = {**self._sessions, session.id: session}

    def lock(self, session_id: str) -> asyncio.Lock:
        if session_id not in self._locks:
            self._locks = {**self._locks, session_id: asyncio.Lock()}
        return self._locks[session_id]
