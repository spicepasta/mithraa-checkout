"""Merchant role: signs the checkout and the checkout receipt.

The checkout payload follows the AP2/UCP ``Checkout`` model, so the SDK's
own parser (``CheckoutMandateChain.extract_parsed_checkout_object``) can
read it.
"""

from __future__ import annotations

import time
import uuid

from ap2.sdk.generated.checkout_mandate import CheckoutMandate
from ap2.sdk.generated.types.checkout import Checkout, Status
from ap2.sdk.generated.types.item import Item
from ap2.sdk.generated.types.line_item import LineItem
from ap2.sdk.generated.types.link import Link
from ap2.sdk.generated.types.merchant import Merchant
from ap2.sdk.generated.types.total import Total
from ap2.sdk.jwt_helper import create_jwt, verify_jwt
from ap2.sdk.mandate import MandateClient
from ap2.sdk.receipt_wrapper import ReceiptClient
from ap2.sdk.utils import compute_sha256_b64url

from app.cart import Cart
from app.catalog import CURRENCY, MERCHANT_ID, MERCHANT_NAME
from app.keys import KeyPair
from app.payments.models import CheckoutError, CheckoutRecord

MERCHANT = Merchant(id=MERCHANT_ID, name=MERCHANT_NAME)
CHECKOUT_TTL_S = 15 * 60
TERMS_URL = "https://example.com/demo-electronics/terms"


def _checkout_model(cart: Cart, checkout_id: str) -> Checkout:
    lines = [
        LineItem(
            id=f"li-{i + 1}",
            item=Item(id=line.sku, title=line.name, price=line.unit_price_minor),
            quantity=line.quantity,
            totals=[Total(type="subtotal", amount=line.total_minor)],
        )
        for i, line in enumerate(cart.lines)
    ]
    return Checkout(
        id=checkout_id,
        merchant=MERCHANT,
        line_items=lines,
        status=Status.ready_for_complete,
        currency=CURRENCY,
        totals=[
            Total(type="subtotal", amount=cart.total_minor),
            Total(type="total", amount=cart.total_minor),
        ],
        links=[Link(type="terms_of_service", url=TERMS_URL)],
    )


def sign_checkout(cart: Cart, merchant_key: KeyPair) -> CheckoutRecord:
    if not cart.lines:
        raise CheckoutError("merchant", "cart is empty")
    checkout_id = f"chk-{uuid.uuid4().hex[:10]}"
    now = int(time.time())
    payload = {
        **_checkout_model(cart, checkout_id).model_dump(mode="json", exclude_none=True),
        "iat": now,
        "exp": now + CHECKOUT_TTL_S,
    }
    header = {"alg": "ES256", "typ": "JWT", "kid": merchant_key.kid}
    checkout_jwt = create_jwt(header, payload, merchant_key.private)
    return CheckoutRecord(
        checkout_id=checkout_id,
        checkout_jwt=checkout_jwt,
        checkout_hash=compute_sha256_b64url(checkout_jwt),
        payload=payload,
        total_minor=cart.total_minor,
        currency=CURRENCY,
    )


def verify_checkout_mandate(
    record: CheckoutRecord,
    checkout_mandate: str,
    user_key: KeyPair,
    merchant_key: KeyPair,
) -> CheckoutMandate:
    """Merchant-side checks before accepting payment."""
    try:
        mandate = MandateClient().verify(
            token=checkout_mandate,
            key_or_provider=user_key.public_key(),
            payload_type=CheckoutMandate,
        ).mandate_payload
    except Exception as exc:  # noqa: BLE001 - SDK raises several types
        raise CheckoutError("merchant", f"checkout mandate signature invalid: {exc}")
    if mandate.checkout_jwt != record.checkout_jwt:
        raise CheckoutError("merchant", "mandate is for a different checkout")
    if mandate.checkout_hash != compute_sha256_b64url(mandate.checkout_jwt):
        raise CheckoutError("merchant", "checkout_hash does not match checkout_jwt")
    try:
        verify_jwt(mandate.checkout_jwt, merchant_key.public_key())
    except Exception as exc:  # noqa: BLE001
        raise CheckoutError("merchant", f"checkout JWT not signed by us: {exc}")
    return mandate


def sign_checkout_receipt(checkout_mandate: str, merchant_key: KeyPair) -> tuple[str, str]:
    """Returns (order_id, receipt_jwt). ``reference`` binds the receipt to
    the exact mandate the user signed."""
    order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
    reference = compute_sha256_b64url(MandateClient().get_closed_mandate_jwt(checkout_mandate))
    receipt = ReceiptClient().create_checkout_receipt(
        merchant=MERCHANT_ID, reference=reference, order_id=order_id
    )
    header = {"alg": "ES256", "typ": "JWT", "kid": merchant_key.kid}
    jwt = create_jwt(header, receipt.model_dump(mode="json", exclude_none=True),
                     merchant_key.private)
    return order_id, jwt
