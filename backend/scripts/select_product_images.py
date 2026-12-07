"""Copy the hand-picked candidate images into frontend/assets/products and
write CREDITS.md with the attribution each licence requires.

Usage:
    uv run --with pillow python -m scripts.select_product_images --root <scratch dir>

<root> holds the candidate batches produced by fetch_product_images.py
(batch "openverse") and fetch_commons_images.py (batches "commons*").
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[2] / "frontend" / "assets" / "products"

# sku -> (batch dir, candidate file, optional crop box as fractions l,t,r,b)
PICKS: dict[str, tuple[str, str, tuple[float, float, float, float] | None]] = {
    "nc-headphones-x1": ("cand2", "earbuds-lite_0.jpg", None),
    "earbuds-lite": ("cand2", "earbuds-pro_2.jpg", None),
    "earbuds-pro": ("cand2", "earbuds-pro_0.jpg", None),
    "speaker-boom": ("cand2", "speaker-boom_3.jpg", None),
    "soundbar-s2": ("cand3", "soundbar-s2_0.jpg", None),
    "mic-halo": ("cand2", "mic-halo_1.jpg", None),
    "watch-active2": ("cand3", "band-fit_3.jpg", None),
    "band-fit": ("cand3", "band-fit_2.jpg", None),
    "keyboard-mk75": ("cand3", "keyboard-mk75_4.jpg", None),
    "mouse-glide": ("cand3", "mouse-glide_3.jpg", None),
    "monitor-27q": ("cand2", "monitor-27q_4.jpg", None),
    "webcam-4k": ("cand3", "webcam-4k_1.jpg", None),
    "usbc-hub-7in1": ("candidates", "usbc-hub-7in1_2.jpg", None),
    "dock-tb4": ("cand2", "usbc-hub-7in1_3.jpg", None),
    "laptop-stand-al": ("candidates", "laptop-stand-al_3.jpg", None),
    "lamp-halo": ("cand2", "lamp-halo_1.jpg", None),
    "chair-atlas": ("cand2", "chair-atlas_1.jpg", None),
    "laptop-air14": ("cand3", "laptop-air14_0.jpg", None),
    "tablet-11": ("cand4", "tablet-11_0.jpg", None),
    "ssd-1tb": ("cand4", "ssd-1tb_5.jpg", None),
    "ereader-folio": ("cand3", "ereader-folio_2.jpg", None),
    "powerbank-20k": ("cand4", "powerbank-20k_0.jpg", None),
    "charger-65w": ("cand2", "charger-65w_0.jpg", None),
    "cable-c2c": ("cand2", "cable-c2c_0.jpg", None),
    "pad-wireless": ("cand2", "pad-wireless_3.jpg", None),
    "drone-skylark": ("cand2", "drone-skylark_0.jpg", None),
    "actioncam-trail": ("cand3", "actioncam-trail_3.jpg", None),
    "camera-prism": ("cand2", "camera-prism_0.jpg", None),
    "vr-horizon": ("cand2", "vr-horizon_1.jpg", None),
    "gamepad-arc": ("cand2", "gamepad-arc_2.jpg", None),
    "headset-gx": ("cand2", "headset-gx_2.jpg", None),
    "speaker-hearth": ("cand2", "speaker-hearth_0.jpg", None),
    "bulb-hearth": ("cand2", "bulb-hearth_0.jpg", None),
    "cam-hearth": ("cand4", "cam-hearth_0.jpg", (0.63, 0.0, 1.0, 1.0)),
    "router-mesh": ("cand2", "router-mesh_2.jpg", None),
}


def _meta(root: Path, batch: str, file: str) -> dict:
    data = json.loads((root / batch / "candidates.json").read_text())
    for items in data.values():
        for item in items:
            if item["file"] == file:
                return item
    raise KeyError(f"{batch}/{file} not in candidates.json")


def main(root: Path) -> None:
    from PIL import Image

    ASSETS.mkdir(parents=True, exist_ok=True)
    credits = ["# Product image credits", "",
               "All product photos are openly licensed (CC0, public domain, CC BY or",
               "CC BY-SA) and were sourced via Openverse and Wikimedia Commons. Product",
               "names, brands and prices in this demo are fictional; the photos are",
               "illustrative only.", "",
               "| SKU | Title | Creator | Licence | Source |", "|---|---|---|---|---|"]
    for sku, (batch, file, crop) in PICKS.items():
        img = Image.open(root / batch / file).convert("RGB")
        if crop:
            w, h = img.size
            img = img.crop((int(crop[0] * w), int(crop[1] * h),
                            int(crop[2] * w), int(crop[3] * h)))
        img.thumbnail((800, 800))
        img.save(ASSETS / f"{sku}.jpg", "JPEG", quality=82, optimize=True, progressive=True)
        m = _meta(root, batch, file)
        licence = m.get("license", "")
        if m.get("license_version"):
            licence = f"CC {licence.upper()} {m['license_version']}"
        creator = (m.get("creator") or "Unknown").replace("|", "/").replace("\n", " ")
        title = (m.get("title") or "").replace("|", "/")
        credits.append(f"| {sku} | {title} | {creator} | {licence} | "
                       f"[link]({m.get('landing_url')}) |")
    (ASSETS / "CREDITS.md").write_text("\n".join(credits) + "\n")
    print(f"wrote {len(PICKS)} images to {ASSETS}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    main(ap.parse_args().root)
