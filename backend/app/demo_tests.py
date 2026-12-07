"""Registry of demo test scenarios a session can opt into.

Each test id switches on one adversarial condition for the whole session.
The frontend lists the same ids (frontend/src/lib/demoTests.ts); unknown ids
are rejected at the API boundary.
"""

from __future__ import annotations

TAMPERED_LISTING = "tampered_listing"

KNOWN_TESTS: frozenset[str] = frozenset({TAMPERED_LISTING})


def validate_tests(ids: list[str]) -> frozenset[str]:
    unknown = sorted(set(ids) - KNOWN_TESTS)
    if unknown:
        raise ValueError(f"unknown test id(s): {', '.join(unknown)}")
    return frozenset(ids)
