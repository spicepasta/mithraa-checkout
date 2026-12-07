"""Immutable records for the checkout and payment flow."""

from __future__ import annotations

from dataclasses import dataclass


class CheckoutError(RuntimeError):
    """A deterministic check failed. ``step`` names which role rejected it."""

    def __init__(self, step: str, reason: str) -> None:
        super().__init__(f"{step}: {reason}")
        self.step = step
        self.reason = reason


@dataclass(frozen=True)
class Instrument:
    id: str
    type: str  # AP2 payment_instrument.type, e.g. "card", "UPI"
    description: str  # masked, safe to show the agent and the user


@dataclass(frozen=True)
class CheckoutRecord:
    """What the merchant signed. The cart the user approves is this, not the
    live cart, so later cart edits cannot change what gets paid."""

    checkout_id: str
    checkout_jwt: str
    checkout_hash: str
    payload: dict
    total_minor: int
    currency: str


@dataclass(frozen=True)
class PendingApproval:
    id: str
    checkout: CheckoutRecord
    instruments: tuple[Instrument, ...]
    created_at: int
    expires_at: int


@dataclass(frozen=True)
class Order:
    order_id: str
    payment_id: str
    total_minor: int
    currency: str
    instrument: Instrument
    checkout_mandate: str
    payment_mandate: str
    checkout_receipt_jwt: str
    payment_receipt_jwt: str
