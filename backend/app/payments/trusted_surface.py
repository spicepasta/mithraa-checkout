"""Trusted Surface role: the non-agentic screen where the user consents.

In this demo the user's key lives server-side behind this module and the
"passkey" is simulated. The agent module never imports it.
"""

from __future__ import annotations

import time

from ap2.sdk.generated.checkout_mandate import CheckoutMandate
from ap2.sdk.generated.payment_mandate import PaymentMandate
from ap2.sdk.generated.types.amount import Amount
from ap2.sdk.generated.types.payment_instrument import PaymentInstrument
from ap2.sdk.mandate import MandateClient

from app.keys import KeyPair
from app.payments.merchant import MERCHANT
from app.payments.models import CheckoutRecord, Instrument

MANDATE_TTL_S = 10 * 60


def sign_mandates(
    record: CheckoutRecord, instrument: Instrument, user_key: KeyPair
) -> tuple[str, str, dict, dict]:
    """Human-present flow: the user's key signs both closed mandates.

    Returns (checkout_mandate, payment_mandate, checkout_payload, payment_payload).
    """
    now = int(time.time())
    checkout = CheckoutMandate(
        checkout_jwt=record.checkout_jwt,
        checkout_hash=record.checkout_hash,
        iat=now,
        exp=now + MANDATE_TTL_S,
    )
    payment = PaymentMandate(
        transaction_id=record.checkout_hash,  # links payment to this exact cart
        payee=MERCHANT,
        payment_amount=Amount(amount=record.total_minor, currency=record.currency),
        payment_instrument=PaymentInstrument(
            id=instrument.id, type=instrument.type, description=instrument.description
        ),
        iat=now,
        exp=now + MANDATE_TTL_S,
    )
    client = MandateClient()
    checkout_token = client.create(payloads=[checkout], issuer_key=user_key.private)
    payment_token = client.create(payloads=[payment], issuer_key=user_key.private)
    return (
        checkout_token,
        payment_token,
        checkout.model_dump(mode="json", exclude_none=True),
        payment.model_dump(mode="json", exclude_none=True),
    )
