"""Fetch openly licensed product photo candidates from Wikimedia Commons.

Usage:
    uv run --with pillow python -m scripts.fetch_commons_images --out <dir>

Tries "<query> white background" first (studio-style shots), then the plain
query. Keeps CC0 / public domain / CC BY / CC BY-SA only and records the
attribution needed for each.
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
from pathlib import Path

from app.catalog_data import ROWS
from scripts.fetch_product_images import _get, contact_sheet, to_jpeg

API = "https://commons.wikimedia.org/w/api.php"
OK_LICENSE = re.compile(r"^(CC0|Public domain|CC BY(-SA)? [0-9.]+)", re.I)


def _strip_html(s: str | None) -> str:
    return re.sub(r"<[^>]+>", "", s or "").strip()


def search(query: str, limit: int = 20) -> list[dict]:
    params = urllib.parse.urlencode({
        "action": "query", "format": "json", "generator": "search",
        "gsrnamespace": 6, "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": limit,
        "prop": "imageinfo", "iiprop": "url|size|extmetadata", "iiurlwidth": 900,
    })
    data = json.loads(_get(f"{API}?{params}"))
    pages = sorted(data.get("query", {}).get("pages", {}).values(),
                   key=lambda p: p.get("index", 99))
    out = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata", {})
        lic = _strip_html(meta.get("LicenseShortName", {}).get("value"))
        if not OK_LICENSE.match(lic) or (ii.get("width") or 0) < 600:
            continue
        out.append({
            "title": p["title"], "license": lic,
            "license_url": _strip_html(meta.get("LicenseUrl", {}).get("value")),
            "creator": _strip_html(meta.get("Artist", {}).get("value"))[:120],
            "landing_url": ii.get("descriptionurl"), "url": ii.get("thumburl") or ii.get("url"),
            "source": "wikimedia",
        })
    return out


def main(out: Path, per_sku: int, only: set[str]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    meta: dict[str, list[dict]] = {}
    for row in ROWS:
        sku, query = row[0], row[9]
        if not query or (only and sku not in only):
            continue
        seen: set[str] = set()
        results: list[dict] = []
        for q in (f"{query} white background", f"{query} isolated", query):
            try:
                for r in search(q):
                    if r["title"] not in seen:
                        seen.add(r["title"])
                        results.append(r)
            except Exception as exc:  # noqa: BLE001
                print(f"{sku}: search failed ({q}): {exc}")
            time.sleep(1.5)
            if len(results) >= per_sku * 2:
                break
        kept = []
        for r in results:
            if len(kept) >= per_sku:
                break
            try:
                jpg = to_jpeg(_get(r["url"]))
            except Exception:  # noqa: BLE001
                continue
            path = out / f"{sku}_{len(kept)}.jpg"
            path.write_bytes(jpg)
            kept.append({**r, "file": path.name})
        meta[sku] = kept
        print(f"{sku}:{len(kept)}", end=" ", flush=True)
    (out / "candidates.json").write_text(json.dumps(meta, indent=2))
    flat = [(f"{sku}_{i}", out / c["file"]) for sku, cs in meta.items()
            for i, c in enumerate(cs)]
    for n in range(0, len(flat), 48):
        contact_sheet(flat[n:n + 48], out / f"sheet_{n // 48}.jpg")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--per-sku", type=int, default=6)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    main(a.out, a.per_sku, {s for s in a.only.split(",") if s})
