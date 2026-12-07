"""Fetch openly licensed product photo candidates from Openverse.

Usage:
    uv run --with pillow python -m scripts.fetch_product_images --out <dir>

For each SKU, downloads up to N candidates (CC0 / public domain / CC BY)
into <dir>/<sku>_<n>.jpg plus <dir>/candidates.json with licence and
attribution metadata, and writes contact sheets for manual review.
Final picks are copied by scripts/select_product_images.py.
"""

from __future__ import annotations

import argparse
import io
import json
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path

from app.catalog_data import ROWS

API = "https://api.openverse.org/v1/images/"
UA = "ap2-checkout-demo/0.1 (portfolio demo; image attribution recorded)"
SOURCE_RANK = {"stocksnap": 0, "rawpixel": 1, "wikimedia": 2, "flickr": 3}
LICENSES = "cc0,pdm,by"


def _ssl_context() -> ssl.SSLContext:
    import certifi  # python.org builds ship without a CA bundle

    return ssl.create_default_context(cafile=certifi.where())


_CTX = _ssl_context()


def _get(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
        return r.read()


SOURCES = "rawpixel,stocksnap,wikimedia"


def search(query: str) -> list[dict]:
    params = urllib.parse.urlencode({
        "q": query, "license": LICENSES, "page_size": 30, "mature": "false",
        "source": SOURCES,
    })
    data = json.loads(_get(f"{API}?{params}"))
    results = [r for r in data.get("results", [])
               if (r.get("width") or 0) >= 500 and (r.get("height") or 0) >= 400]
    return sorted(results, key=lambda r: (SOURCE_RANK.get(r.get("source"), 9),
                                          -(r.get("width") or 0)))


def to_jpeg(raw: bytes, max_side: int = 900) -> bytes:
    from PIL import Image

    img = Image.open(io.BytesIO(raw)).convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=84, optimize=True)
    return buf.getvalue()


def contact_sheet(paths: list[tuple[str, Path]], out: Path, cell: int = 220) -> None:
    from PIL import Image, ImageDraw

    cols = 8
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell, rows * (cell + 18)), "white")
    draw = ImageDraw.Draw(sheet)
    for i, (label, p) in enumerate(paths):
        img = Image.open(p)
        img.thumbnail((cell - 8, cell - 8))
        x, y = (i % cols) * cell, (i // cols) * (cell + 18)
        sheet.paste(img, (x + 4, y + 4))
        draw.text((x + 4, y + cell), label, fill="black")
    sheet.save(out, "JPEG", quality=80)


def main(out: Path, per_sku: int, only: set[str]) -> None:
    out.mkdir(parents=True, exist_ok=True)
    meta: dict[str, list[dict]] = {}
    for row in ROWS:
        sku, query = row[0], row[9]
        if not query or (only and sku not in only):
            continue
        try:
            results = search(query)
        except Exception as exc:  # noqa: BLE001
            print(f"{sku}: search failed: {exc}")
            continue
        kept: list[dict] = []
        for r in results:
            if len(kept) >= per_sku:
                break
            try:
                jpg = to_jpeg(_get(r["url"]))
            except Exception:  # noqa: BLE001
                continue
            path = out / f"{sku}_{len(kept)}.jpg"
            path.write_bytes(jpg)
            kept.append({
                "file": path.name, "title": r.get("title"), "creator": r.get("creator"),
                "license": r.get("license"), "license_version": r.get("license_version"),
                "license_url": r.get("license_url"), "source": r.get("source"),
                "landing_url": r.get("foreign_landing_url"), "url": r.get("url"),
            })
        meta[sku] = kept
        print(f"{sku}: {len(kept)} candidates")
        time.sleep(1.2)  # stay well under anonymous rate limits
    (out / "candidates.json").write_text(json.dumps(meta, indent=2))

    flat = [(f"{sku}_{i}", out / c["file"]) for sku, cs in meta.items()
            for i, c in enumerate(cs)]
    for n in range(0, len(flat), 32):
        contact_sheet(flat[n:n + 32], out / f"sheet_{n // 32}.jpg")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--per-sku", type=int, default=4)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    main(a.out, a.per_sku, {s for s in a.only.split(",") if s})
