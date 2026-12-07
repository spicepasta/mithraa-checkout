"""Credential Provider (card issuer / wallet) role.

Holds the user's payment methods. Shares only masked descriptions, and
issues a one-time token only for a Payment Mandate the user signed.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass

from ap2.sdk.generated.payment_mandate import PaymentMandate
from ap2.sdk.mandate import MandateClient

from app.keys import KeyPair
from app.payments.models import CheckoutError, Instrument

INSTRUMENTS: tuple[Instrument, ...] = (
    Instrument("pi-card-4242", "card", "Visa •••• 4242"),
    Instrument("pi-upi-demo", "UPI", "UPI · akshat@okdemo"),
)


@dataclass(frozen=True)
class IssuedToken:
    token: str
    transaction_id: str
    amount_minor: int
    instrument_id: str


def find_instrument(instrument_id: str) -> Instrument | None:
    return next((i for i in INSTRUMENTS if i.id == instrument_id), None)


class CredentialProvider:
    def __init__(self) -> None:
        self._issued: dict[str, IssuedToken] = {}

    def issue_token(self, payment_mandate: str, user_key: KeyPair) -> IssuedToken:
        try:
            mandate = MandateClient().verify(
                token=payment_mandate,
                key_or_provider=user_key.public_key(),
                payload_type=PaymentMandate,
            ).mandate_payload
        except Exception as exc:  # noqa: BLE001
            raise CheckoutError("credential_provider", f"mandate signature invalid: {exc}")
        if find_instrument(mandate.payment_instrument.id) is None:
            raise CheckoutError("credential_provider", "unknown payment instrument")
        issued = IssuedToken(
            token=f"tok_{secrets.token_hex(8)}",
            transaction_id=mandate.transaction_id,
            amount_minor=mandate.payment_amount.amount,
            instrument_id=mandate.payment_instrument.id,
        )
        self._issued = {**self._issued, issued.token: issued}
        return issued

    def redeem(self, token: str, transaction_id: str, amount_minor: int) -> IssuedToken:
        """Single use: the token is bound to one transaction and amount."""
        issued = self._issued.get(token)
        if issued is None:
            raise CheckoutError("credential_provider", "token unknown or already used")
        if issued.transaction_id != transaction_id:
            raise CheckoutError("credential_provider", "token bound to another transaction")
        if issued.amount_minor != amount_minor:
            raise CheckoutError("credential_provider", "token bound to another amount")
        self._issued = {k: v for k, v in self._issued.items() if k != token}
        return issued
