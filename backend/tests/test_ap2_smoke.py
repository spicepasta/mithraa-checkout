"""Smoke test of the pinned AP2 SDK inside our environment.

Exercises the human-not-present core (delegated purchases and the
over-budget / wrong-merchant rejections): user-approved open mandate -> agent-signed closed mandate -> verify.
"""

from __future__ import annotations

import time

import pytest

from ap2.sdk.generated.open_payment_mandate import (
    AllowedPayees,
    AmountRange,
    OpenPaymentMandate,
)
from ap2.sdk.generated.payment_mandate import PaymentMandate
from ap2.sdk.generated.types.amount import Amount
from ap2.sdk.generated.types.merchant import Merchant
from ap2.sdk.generated.types.payment_instrument import PaymentInstrument
from ap2.sdk.mandate import MandateClient
from ap2.sdk.payment_mandate_chain import PaymentMandateChain
from ap2.sdk.utils import compute_sha256_b64url

from app.catalog import CURRENCY, MERCHANT_ID, MERCHANT_NAME
from app.keys import RoleKey, generate_all

MERCHANT = Merchant(id=MERCHANT_ID, name=MERCHANT_NAME)
BUDGET_MAX = 2_000_000  # Rs 20,000 in paise


@pytest.fixture(scope="module")
def keys():
    return generate_all()


def _open_mandate(keys, client: MandateClient) -> str:
    now = int(time.time())
    return client.create(
        payloads=[OpenPaymentMandate(
            constraints=[
                AmountRange(currency=CURRENCY, min=0, max=BUDGET_MAX),
                AllowedPayees(allowed=[MERCHANT]),
            ],
            cnf={"jwk": keys[RoleKey.AGENT].public_jwk},
            iat=now, exp=now + 3600,
        )],
        issuer_key=keys[RoleKey.USER].private,
    )


def _close(keys, client, open_token, amount: int, payee: Merchant = MERCHANT) -> str:
    now = int(time.time())
    return client.present(
        holder_key=keys[RoleKey.AGENT].private,
        mandate_token=open_token,
        payloads=[PaymentMandate(
            transaction_id="tx-1",
            payee=payee,
            payment_amount=Amount(amount=amount, currency=CURRENCY),
            payment_instrument=PaymentInstrument(type="card", id="tok-demo",
                                                 description="Demo Visa ****4242"),
            iat=now, exp=now + 3600,
        )],
        nonce="tx-1",
        aud="merchant",
    )


def _violations(keys, client, chain: str) -> list[str]:
    payloads = client.verify(
        token=chain,
        key_or_provider=lambda _token: keys[RoleKey.USER].private,
        expected_aud="merchant",
        expected_nonce="tx-1",
    )
    return PaymentMandateChain.parse(payloads).verify(expected_transaction_id="tx-1")


def test_in_budget_purchase_verifies(keys):
    client = MandateClient()
    chain = _close(keys, client, _open_mandate(keys, client), amount=1_899_000)
    assert _violations(keys, client, chain) == []
    ref = compute_sha256_b64url(client.get_closed_mandate_jwt(chain))
    assert isinstance(ref, str) and len(ref) >= 43


def test_over_budget_purchase_is_flagged(keys):
    client = MandateClient()
    chain = _close(keys, client, _open_mandate(keys, client), amount=BUDGET_MAX + 1)
    violations = _violations(keys, client, chain)
    assert any("exceeds maximum" in v for v in violations)


def test_wrong_merchant_is_flagged(keys):
    client = MandateClient()
    rogue = Merchant(id="rogue-shop", name="Rogue Shop")
    chain = _close(keys, client, _open_mandate(keys, client), 100_000, payee=rogue)
    assert _violations(keys, client, chain)


def test_tampered_chain_is_rejected(keys):
    client = MandateClient()
    chain = _close(keys, client, _open_mandate(keys, client), amount=1_899_000)
    head, sep, tail = chain.partition("~~")
    header, payload, sig = head.split("~")[0].split(".")
    flipped = sig[:-2] + ("AA" if sig[-2:] != "AA" else "BB")
    tampered = head.replace(sig, flipped, 1) + sep + tail
    with pytest.raises(Exception):
        _violations(keys, client, tampered)


def test_wrong_issuer_key_is_rejected(keys):
    client = MandateClient()
    chain = _close(keys, client, _open_mandate(keys, client), amount=1_899_000)
    with pytest.raises(Exception):
        client.verify(
            token=chain,
            key_or_provider=lambda _t: keys[RoleKey.MERCHANT].private,
            expected_aud="merchant",
            expected_nonce="tx-1",
        )
