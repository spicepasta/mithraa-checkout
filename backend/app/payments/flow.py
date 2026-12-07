"""Human-present checkout orchestration: checkout -> approval -> payment.

Each role is called in turn and every step is logged to that role's lane.
Only ``request_checkout`` is reachable from the agent; ``approve`` is called
by the Trusted Surface endpoint after the user clicks Approve.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

from ap2.sdk.mandate import MandateClient
from ap2.sdk.receipt_wrapper import ReceiptClient
from ap2.sdk.utils import compute_sha256_b64url

from app.cart import Cart
from app.events import EventBus, Kind, Lane
from app.keys import KeyPair, RoleKey
from app.payments import merchant as merchant_role
from app.payments import processor as processor_role
from app.payments import trusted_surface as ts_role
from app.payments.credential_provider import INSTRUMENTS, CredentialProvider, find_instrument
from app.payments.models import CheckoutError, Order, PendingApproval

APPROVAL_TTL_S = 10 * 60
M, CP, MPP, TS = Lane.MERCHANT, Lane.CREDENTIAL_PROVIDER, Lane.PROCESSOR, Lane.TRUSTED_SURFACE
_ERROR_LANE = {"merchant": M, "credential_provider": CP, "processor": MPP,
               "trusted_surface": TS}


@dataclass(frozen=True)
class PaymentsContext:
    bus: EventBus
    keys: dict[RoleKey, KeyPair]
    cp: CredentialProvider


def _short(value: str, keep: int = 16) -> str:
    return value if len(value) <= keep * 2 else f"{value[:keep]}…{value[-6:]}"


def request_checkout(ctx: PaymentsContext, run_id: str, cart: Cart) -> PendingApproval:
    record = merchant_role.sign_checkout(cart, ctx.keys[RoleKey.MERCHANT])
    ctx.bus.emit(run_id, M, Kind.JWT_SIGN, "Merchant signed the cart as a checkout JWT", {
        "checkout_id": record.checkout_id,
        "alg": "ES256",
        "kid": ctx.keys[RoleKey.MERCHANT].kid,
        "payload": record.payload,
        "checkout_jwt": record.checkout_jwt,
    })
    ctx.bus.emit(run_id, M, Kind.HASH_LINK, "Cart fingerprint (checkout_hash) computed", {
        "checkout_hash": record.checkout_hash,
        "algorithm": "sha-256, base64url",
    })
    ctx.bus.emit(run_id, CP, Kind.INFO, "Card issuer shared masked payment methods", {
        "instruments": [i.__dict__ for i in INSTRUMENTS],
    })
    now = int(time.time())
    approval = PendingApproval(
        id=f"apr-{uuid.uuid4().hex[:10]}",
        checkout=record,
        instruments=INSTRUMENTS,
        created_at=now,
        expires_at=now + APPROVAL_TTL_S,
    )
    ctx.bus.emit(run_id, TS, Kind.APPROVAL, "Approval screen opened, waiting for you", {
        "approval_id": approval.id,
        "total_minor": record.total_minor,
        "expires_at": approval.expires_at,
    })
    return approval


def approve(ctx: PaymentsContext, run_id: str, approval: PendingApproval,
            instrument_id: str) -> Order:
    try:
        return _approve(ctx, run_id, approval, instrument_id)
    except CheckoutError as exc:
        ctx.bus.emit(run_id, _ERROR_LANE.get(exc.step, Lane.SYSTEM), Kind.ERROR,
                     f"Rejected by {exc.step.replace('_', ' ')}", {"reason": exc.reason})
        raise


def _approve(ctx: PaymentsContext, run_id: str, approval: PendingApproval,
             instrument_id: str) -> Order:
    keys, bus, record = ctx.keys, ctx.bus, approval.checkout
    if int(time.time()) > approval.expires_at:
        raise CheckoutError("trusted_surface", "approval expired")
    instrument = find_instrument(instrument_id)
    if instrument is None or instrument not in approval.instruments:
        raise CheckoutError("trusted_surface", "payment method not offered")

    bus.emit(run_id, TS, Kind.APPROVAL, "You approved with a passkey (simulated)",
             {"instrument": instrument.description})
    checkout_mandate, payment_mandate, cm_body, pm_body = ts_role.sign_mandates(
        record, instrument, keys[RoleKey.USER])
    bus.emit(run_id, TS, Kind.JWT_SIGN, "Your key signed the Checkout Mandate",
             {"vct": cm_body["vct"], "kid": keys[RoleKey.USER].kid,
              "checkout_hash": cm_body["checkout_hash"], "sd_jwt": checkout_mandate})
    bus.emit(run_id, TS, Kind.JWT_SIGN, "Your key signed the Payment Mandate",
             {**pm_body, "kid": keys[RoleKey.USER].kid, "sd_jwt": payment_mandate})
    bus.emit(run_id, TS, Kind.HASH_LINK, "Payment is bound to this exact cart", {
        "payment.transaction_id": pm_body["transaction_id"],
        "checkout.checkout_hash": record.checkout_hash,
        "match": pm_body["transaction_id"] == record.checkout_hash,
    })

    issued = ctx.cp.issue_token(payment_mandate, keys[RoleKey.USER])
    bus.emit(run_id, CP, Kind.JWT_VERIFY, "Card issuer verified your signature",
             {"mandate": "mandate.payment.1", "signer_kid": keys[RoleKey.USER].kid})
    bus.emit(run_id, CP, Kind.INFO, "Card issuer issued a one-time payment token", {
        "token": issued.token, "bound_to_transaction": _short(issued.transaction_id),
        "amount_minor": issued.amount_minor,
    })

    merchant_role.verify_checkout_mandate(record, checkout_mandate, keys[RoleKey.USER],
                                          keys[RoleKey.MERCHANT])
    bus.emit(run_id, M, Kind.JWT_VERIFY,
             "Merchant verified your Checkout Mandate and its own cart signature",
             {"checkout_id": record.checkout_id})

    result = processor_role.process_payment(payment_mandate, issued.token, record,
                                            keys[RoleKey.USER], keys[RoleKey.MERCHANT],
                                            keys[RoleKey.PROCESSOR], ctx.cp)
    bus.emit(run_id, MPP, Kind.JWT_VERIFY, "Processor verified the Payment Mandate", {})
    bus.emit(run_id, MPP, Kind.CONSTRAINT_CHECK, "Amount, currency and payee match the signed cart",
             {"checks": [c.__dict__ for c in result.checks]})
    bus.emit(run_id, MPP, Kind.INFO, "Token redeemed with the card issuer (single use)",
             {"token": issued.token})
    bus.emit(run_id, MPP, Kind.RECEIPT, "Payment receipt signed",
             {"payment_id": result.payment_id, "reference": result.reference,
              "receipt_jwt": result.receipt_jwt})

    order_id, checkout_receipt = merchant_role.sign_checkout_receipt(
        checkout_mandate, keys[RoleKey.MERCHANT])
    bus.emit(run_id, M, Kind.RECEIPT, f"Checkout receipt signed, order {order_id}",
             {"order_id": order_id, "receipt_jwt": checkout_receipt})
    _verify_receipts(ctx, run_id, result.receipt_jwt, checkout_receipt,
                     payment_mandate, checkout_mandate)

    return Order(order_id=order_id, payment_id=result.payment_id,
                 total_minor=record.total_minor, currency=record.currency,
                 instrument=instrument, checkout_mandate=checkout_mandate,
                 payment_mandate=payment_mandate, checkout_receipt_jwt=checkout_receipt,
                 payment_receipt_jwt=result.receipt_jwt)


def _verify_receipts(ctx: PaymentsContext, run_id: str, payment_receipt: str,
                     checkout_receipt: str, payment_mandate: str,
                     checkout_mandate: str) -> None:
    """Each receipt must be signed by its issuer AND reference the hash of
    the exact closed mandate the user signed (AP2 dispute evidence chain).

    Note: the SDK's verify_receipt takes a jwcrypto JWK (despite its type
    hint) and always calls the reference callback.
    """
    client = MandateClient()
    expected_payment_ref = compute_sha256_b64url(client.get_closed_mandate_jwt(payment_mandate))
    expected_checkout_ref = compute_sha256_b64url(client.get_closed_mandate_jwt(checkout_mandate))
    rc = ReceiptClient()
    p = rc.verify_receipt(payment_receipt, ctx.keys[RoleKey.PROCESSOR].public_key(),
                          has_reference_in_store_cb=lambda ref: ref == expected_payment_ref,
                          is_payment_receipt=True)
    c = rc.verify_receipt(checkout_receipt, ctx.keys[RoleKey.MERCHANT].public_key(),
                          has_reference_in_store_cb=lambda ref: ref == expected_checkout_ref,
                          is_payment_receipt=False)
    if "error" in p or "error" in c:
        raise CheckoutError("merchant", f"receipt verification failed: {dict(p)} {dict(c)}")
    ctx.bus.emit(run_id, M, Kind.HASH_LINK,
                 "Both receipts verified and point at the mandates you signed",
                 {"payment_receipt.reference": expected_payment_ref,
                  "checkout_receipt.reference": expected_checkout_ref,
                  "signatures": "valid"})
