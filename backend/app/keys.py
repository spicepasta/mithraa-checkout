"""One ES256 (P-256) keypair per AP2 role.

Keys are generated in memory at startup. Only the role that owns a private
key can use it: the agent module is never handed the user's or the CP's key.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum

from jwcrypto.jwk import JWK


class RoleKey(str, Enum):
    USER = "user"  # held by the Trusted Surface on the user's behalf
    AGENT = "agent"  # shopping agent's own key (closes open mandates)
    MERCHANT = "merchant"  # signs checkout JWTs and checkout receipts
    CREDENTIAL_PROVIDER = "credential_provider"
    PROCESSOR = "processor"  # signs payment receipts


@dataclass(frozen=True)
class KeyPair:
    role: RoleKey
    kid: str
    private: JWK

    @property
    def public_jwk(self) -> dict:
        return json.loads(self.private.export_public())

    def public_key(self) -> JWK:
        """Public half only, as a JWK, for verifiers."""
        return JWK(**self.public_jwk)


def generate_keypair(role: RoleKey) -> KeyPair:
    kid = f"{role.value}-key-1"
    jwk = JWK.generate(kty="EC", crv="P-256", kid=kid)
    return KeyPair(role=role, kid=kid, private=jwk)


def generate_all() -> dict[RoleKey, KeyPair]:
    return {role: generate_keypair(role) for role in RoleKey}


def public_jwks(keys: dict[RoleKey, KeyPair]) -> dict:
    return {"keys": [k.public_jwk for k in keys.values()]}
