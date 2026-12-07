"""Per-merchant configuration: branding, associate persona, policies, playbook.

One JSON file per store under backend/stores/. Swapping the file re-skins the
storefront and re-briefs the agent without code changes. Selected by the
STORE_CONFIG env var (default: lumora).
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field

STORES_DIR = Path(__file__).resolve().parent.parent / "stores"
_HEX = r"^#[0-9a-fA-F]{6}$"


class StoreInfo(BaseModel, frozen=True):
    id: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=40)
    tagline: str = ""
    description: str = "an online store"
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    locale: str = "en-IN"


class Associate(BaseModel, frozen=True):
    name: str = Field(min_length=1, max_length=24)
    role: str = "Shopping assistant"
    voice: str
    greeting: str = ""
    suggestions: tuple[str, ...] = ()


class Theme(BaseModel, frozen=True):
    accent: str = Field(pattern=_HEX)
    accent_hover: str = Field(pattern=_HEX)
    accent_soft: str = Field(pattern=_HEX)
    header_from: str = Field(pattern=_HEX)
    header_to: str = Field(pattern=_HEX)


class Faq(BaseModel, frozen=True):
    q: str
    a: str


class Playbook(BaseModel, frozen=True):
    pitch: str = ""
    upsell_rules: tuple[str, ...] = ()
    faq: tuple[Faq, ...] = ()


class StoreConfig(BaseModel, frozen=True):
    store: StoreInfo
    associate: Associate
    theme: Theme
    policies: dict[str, str]
    playbook: Playbook = Playbook()

    def public(self) -> dict:
        """What the storefront needs. The playbook stays server-side."""
        return self.model_dump(include={"store", "associate", "theme", "policies"})


@lru_cache(maxsize=4)
def load_store(name: str | None = None) -> StoreConfig:
    slug = name or os.environ.get("STORE_CONFIG", "lumora")
    if not slug.replace("-", "").isalnum():
        raise ValueError(f"invalid store config name {slug!r}")
    path = STORES_DIR / f"{slug}.json"
    return StoreConfig.model_validate(json.loads(path.read_text(encoding="utf-8")))
