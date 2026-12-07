"""Merchant Payment Processor role: final checks, then the payment receipt."""

from __future__ import annotations

from dataclasses import dataclass

from ap2.sdk.generated.payment_mandate import PaymentMandate
from ap2.sdk.jwt_helper import create_jwt, verify_jwt
from ap2.sdk.mandate import MandateClient
from ap2.sdk.receipt_wrapper import ReceiptClient
from ap2.sdk.utils import compute_sha256_b64url

from app.keys import KeyPair
from app.payments.credential_provider import CredentialProvider
from app.payments.merchant import MERCHANT
from app.payments.models import CheckoutError, CheckoutRecord


@dataclass(frozen=True)
class Check:
    name: str
    passed: bool
    expected: str
    actual: str


@dataclass(frozen=True)
class PaymentResult:
    payment_id: str
    receipt_jwt: str
    reference: str
    checks: tuple[Check, ...]


def _signed_terms(record: CheckoutRecord, merchant_key: KeyPair) -> tuple[int, str]:
    """Total and currency read from the merchant-SIGNED checkout JWT, never
    from in-memory state, so a forged record cannot change what is charged."""
    try:
        payload = verify_jwt(record.checkout_jwt, merchant_key.public_key())
    except Exception as exc:  # noqa: BLE001
        raise CheckoutError("processor", f"checkout JWT signature invalid: {exc}")
    total = next((t["amount"] for t in payload.get("totals", []) if t.get("type") == "total"),
                 None)
    if not isinstance(total, int):
        raise CheckoutError("processor", "signed checkout has no total")
    return total, str(payload.get("currency", ""))


def _checks(m: PaymentMandate, record: CheckoutRecord, total: int,
            currency: str) -> tuple[Check, ...]:
    signed_hash = compute_sha256_b64url(record.checkout_jwt)
    return (
        Check("transaction_id is the signed cart's hash", m.transaction_id == signed_hash,
              signed_hash, m.transaction_id),
        Check("amount equals signed cart total", m.payment_amount.amount == total,
              str(total), str(m.payment_amount.amount)),
        Check("currency matches", m.payment_amount.currency == currency,
              currency, m.payment_amount.currency),
        Check("payee is this merchant", m.payee.id == MERCHANT.id, MERCHANT.id, m.payee.id),
    )


def process_payment(
    payment_mandate: str,
    token: str,
    record: CheckoutRecord,
    user_key: KeyPair,
    merchant_key: KeyPair,
    processor_key: KeyPair,
    cp: CredentialProvider,
) -> PaymentResult:
    try:
        mandate = MandateClient().verify(
            token=payment_mandate,
            key_or_provider=user_key.public_key(),
            payload_type=PaymentMandate,
        ).mandate_payload
    except Exception as exc:  # noqa: BLE001
        raise CheckoutError("processor", f"payment mandate signature invalid: {exc}")

    total, currency = _signed_terms(record, merchant_key)
    checks = _checks(mandate, record, total, currency)
    failed = [c.name for c in checks if not c.passed]
    if failed:
        raise CheckoutError("processor", "failed checks: " + "; ".join(failed))

    cp.redeem(token, mandate.transaction_id, mandate.payment_amount.amount)

    reference = compute_sha256_b64url(MandateClient().get_closed_mandate_jwt(payment_mandate))
    receipt = ReceiptClient().create_payment_receipt(mandate, reference)
    receipt_body = {**receipt.model_dump(mode="json", exclude_none=True), "iss": "demo-processor"}
    header = {"alg": "ES256", "typ": "JWT", "kid": processor_key.kid}
    return PaymentResult(
        payment_id=receipt.root.payment_id,
        receipt_jwt=create_jwt(header, receipt_body, processor_key.private),
        reference=reference,
        checks=checks,
    )
