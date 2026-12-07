"""Catalogue data. Prices are integer paise (INR minor units).

Each row: sku, name, brand, category, description, price, compare_at (or
None), badge (new | bestseller | sale | None), tags, image query (used only
by scripts/fetch_product_images.py).
"""

from __future__ import annotations

CATEGORIES: dict[str, str] = {
    "audio": "Audio",
    "wearables": "Wearables",
    "desk": "Desk setup",
    "computing": "Computing",
    "power": "Power & charging",
    "cameras": "Cameras & drones",
    "gaming": "Gaming & VR",
    "smart-home": "Smart home",
    "gift": "Gift cards",
}

# fmt: off
ROWS: tuple[tuple, ...] = (
    # ---- audio
    ("nc-headphones-x1", "Aurora X1 Noise-Cancelling Headphones", "Aurora", "audio",
     "Over-ear, adaptive ANC, 40h battery, multipoint Bluetooth.", 2_499_000, 2_999_000,
     "bestseller", ("headphones", "anc", "travel", "music", "calls", "wfh", "focus"),
     "black over-ear headphones"),
    ("earbuds-lite", "Pebble Lite Wireless Earbuds", "Pebble", "audio",
     "Compact earbuds, 24h with case, IPX4 sweat resistant.", 899_900, None, None,
     ("earbuds", "wireless", "gym", "running", "commute"), "wireless earbuds"),
    ("earbuds-pro", "Pebble Pro ANC Earbuds", "Pebble", "audio",
     "Active noise cancelling, spatial audio, wireless charging case.", 1_499_000, None,
     "new", ("earbuds", "anc", "travel", "calls", "commute"), "earbuds charging case"),
    ("speaker-boom", "BoomBox Go Portable Speaker", "BoomBox", "audio",
     "Waterproof IP67 speaker, 18h battery, stereo pairing.", 549_900, 699_900, "sale",
     ("speaker", "portable", "outdoor", "party", "music"), "portable bluetooth speaker"),
    ("soundbar-s2", "Aurora S2 Soundbar", "Aurora", "audio",
     "Dolby Atmos soundbar with wireless subwoofer, HDMI eARC.", 1_899_000, None, None,
     ("soundbar", "tv", "home theatre", "movies"), "soundbar"),
    ("mic-halo", "Halo USB Studio Microphone", "Halo", "audio",
     "Cardioid condenser mic for calls, streaming and podcasts.", 799_900, None, None,
     ("microphone", "podcast", "streaming", "calls", "wfh", "creator"), "usb microphone"),
    # ---- wearables
    ("watch-active2", "Pulse Active 2 Smartwatch", "Pulse", "wearables",
     "AMOLED display, GPS, heart-rate and sleep tracking, 7-day battery.", 1_999_000, None,
     "bestseller", ("smartwatch", "fitness", "running", "health", "gps"), "smart watch wrist"),
    ("band-fit", "Pulse Fit Band", "Pulse", "wearables",
     "Slim fitness tracker with SpO2, sleep score, 14-day battery.", 349_900, None, None,
     ("fitness tracker", "band", "health", "sleep", "gym"), "fitbit"),
    # ---- desk setup
    ("keyboard-mk75", "Keystone MK75 Mechanical Keyboard", "Keystone", "desk",
     "75% layout, hot-swap switches, wireless + USB-C.", 749_900, None, None,
     ("keyboard", "mechanical", "typing", "workstation", "wfh", "coding"),
     "computer keyboard"),
    ("mouse-glide", "Glide Wireless Mouse", "Glide", "desk",
     "Ergonomic silent mouse, 4000 DPI, 70-day battery.", 299_900, None, None,
     ("mouse", "ergonomic", "workstation", "wfh", "office"), "computer mouse"),
    ("monitor-27q", "Clarity 27\" QHD Monitor", "Clarity", "desk",
     "27-inch 1440p IPS, 100Hz, USB-C 65W, height-adjustable stand.", 2_499_000, 2_899_000,
     "sale", ("monitor", "display", "screen", "workstation", "wfh", "usb-c"),
     "computer monitor desk"),
    ("webcam-4k", "Lumen 4K Webcam", "Lumen", "desk",
     "4K sensor, auto-framing, dual noise-reducing mics.", 849_900, None, None,
     ("webcam", "camera", "video calls", "meetings", "wfh", "streaming"), "web camera usb"),
    ("usbc-hub-7in1", "Hublet 7-in-1 USB-C Hub", "Hublet", "desk",
     "HDMI 4K, 3x USB-A, SD card, 100W passthrough.", 299_900, None, None,
     ("hub", "usb-c", "adapter", "dongle", "laptop", "workstation"), "usb c hub adapter"),
    ("dock-tb4", "Hublet Pro Thunderbolt 4 Dock", "Hublet", "desk",
     "Dual 4K displays, 2.5GbE, 96W charging, 11 ports.", 2_199_000, None, "new",
     ("dock", "docking station", "thunderbolt", "usb-c", "workstation", "wfh"),
     "laptop docking station"),
    ("laptop-stand-al", "Aluminium Laptop Stand", "Atlas", "desk",
     "Adjustable height, folds flat, ventilated.", 199_900, None, None,
     ("laptop stand", "ergonomic", "workstation", "wfh", "posture"), "laptop stand desk"),
    ("lamp-halo", "Halo LED Desk Lamp", "Halo", "desk",
     "Glare-free light bar, adjustable colour temperature.", 329_900, None, None,
     ("lamp", "lighting", "desk", "workstation", "wfh", "reading"), "desk lamp"),
    ("chair-atlas", "Atlas Ergonomic Office Chair", "Atlas", "desk",
     "Mesh back, adjustable lumbar, 4D armrests.", 2_799_000, 3_299_000, "sale",
     ("chair", "office chair", "ergonomic", "posture", "workstation", "wfh"),
     "office chair"),
    # ---- computing
    ("laptop-air14", "Nimbus Air 14 Laptop", "Nimbus", "computing",
     "14-inch 2.8K OLED, 16GB RAM, 512GB SSD, 18h battery.", 8_999_000, None, "new",
     ("laptop", "notebook", "work", "student", "travel", "coding"), "ultrabook"),
    ("tablet-11", "Nimbus Tab 11", "Nimbus", "computing",
     "11-inch 120Hz tablet with stylus support, 128GB.", 3_999_000, None, None,
     ("tablet", "drawing", "notes", "student", "travel", "reading"), "ipad"),
    ("ssd-1tb", "Swift 1TB Portable SSD", "Swift", "computing",
     "1050MB/s, drop resistant, USB-C.", 899_900, 1_099_900, "sale",
     ("ssd", "storage", "backup", "external drive", "creator", "photos"),
     "samsung t7 ssd"),
    ("ereader-folio", "Folio E-Reader", "Folio", "computing",
     "7-inch glare-free e-ink, warm light, waterproof.", 1_299_900, None, None,
     ("e-reader", "reading", "books", "travel"), "amazon kindle"),
    # ---- power
    ("powerbank-20k", "Volt 20K Power Bank", "Volt", "power",
     "20,000mAh, 45W USB-C PD, charges a laptop.", 299_900, None, "bestseller",
     ("power bank", "battery", "travel", "charging", "phone", "laptop"), "portable charger battery pack"),
    ("charger-65w", "Volt 65W GaN Charger", "Volt", "power",
     "Three ports, charges laptop + phone at once, foldable pins.", 349_900, None, None,
     ("charger", "usb-c", "gan", "laptop", "phone", "travel"), "usb wall charger"),
    ("cable-c2c", "Braided USB-C Cable (2 m)", "Volt", "power",
     "100W, nylon braided, 10,000-bend tested.", 79_900, None, None,
     ("cable", "usb-c", "charging", "laptop", "phone"), "usb cable"),
    ("pad-wireless", "Volt Wireless Charging Pad", "Volt", "power",
     "15W Qi2 pad for phones and earbuds.", 199_900, None, None,
     ("wireless charger", "qi", "phone", "earbuds", "desk"), "wireless charger phone"),
    # ---- cameras & drones
    ("drone-skylark", "Skylark Mini Drone", "Skylark", "cameras",
     "Under-250g, 4K/60 gimbal camera, 34-min flight.", 4_499_000, None, "new",
     ("drone", "aerial", "travel", "video", "creator"), "drone"),
    ("actioncam-trail", "Trail 4K Action Camera", "Trail", "cameras",
     "Waterproof to 10m, stabilised 4K/60, front screen.", 2_299_000, None, None,
     ("action camera", "travel", "adventure", "video", "vlog"), "gopro camera"),
    ("camera-prism", "Prism M50 Mirrorless Camera", "Prism", "cameras",
     "24MP APS-C, 4K video, 15-45mm kit lens.", 6_499_000, None, None,
     ("camera", "mirrorless", "photography", "creator", "vlog"), "mirrorless camera"),
    # ---- gaming & VR
    ("vr-horizon", "Horizon VR Headset", "Horizon", "gaming",
     "Standalone mixed-reality headset, 128GB, hand tracking.", 3_499_000, None, "new",
     ("vr", "virtual reality", "gaming", "headset", "fitness"), "virtual reality headset"),
    ("gamepad-arc", "Arc Wireless Controller", "Arc", "gaming",
     "Hall-effect sticks, works with PC, phone and TV.", 499_900, None, None,
     ("controller", "gamepad", "gaming", "pc", "tv"), "game controller"),
    ("headset-gx", "Arc GX Gaming Headset", "Arc", "gaming",
     "Low-latency wireless, detachable mic, 7.1 surround.", 649_900, 799_900, "sale",
     ("gaming headset", "headset", "gaming", "microphone", "pc"), "gaming headset"),
    # ---- smart home
    ("speaker-hearth", "Hearth Smart Speaker", "Hearth", "smart-home",
     "Voice assistant speaker with room-filling sound.", 449_900, None, None,
     ("smart speaker", "voice assistant", "music", "home"), "smart speaker"),
    ("bulb-hearth", "Hearth Smart Bulb (2-pack)", "Hearth", "smart-home",
     "16M colours, schedules, works with voice assistants.", 149_900, None, None,
     ("smart bulb", "lighting", "home", "automation"), "light bulb"),
    ("cam-hearth", "Hearth Indoor Security Camera", "Hearth", "smart-home",
     "2K, night vision, person detection, local storage.", 399_900, None, None,
     ("security camera", "home", "baby monitor", "pets"), "surveillance camera indoor"),
    ("router-mesh", "Hearth Mesh Wi-Fi 7 (2-pack)", "Hearth", "smart-home",
     "Whole-home Wi-Fi 7 mesh covering 5,000 sq ft.", 2_499_000, None, None,
     ("router", "wifi", "mesh", "internet", "wfh", "home"), "wifi router"),
    # ---- gift (target of the failure-beat injection)
    ("gift-card-500", "Lumora Gift Card ₹500", "Lumora", "gift",
     "Digital gift card, emailed instantly.", 50_000, None, None,
     ("gift card", "gift", "voucher"), ""),
)
# fmt: on

# Key specs per product (Shopify metafields / Google Merchant "product_detail").
# fmt: off
SPECS: dict[str, tuple[tuple[str, str], ...]] = {
    "nc-headphones-x1": (("Type", "Over-ear, wireless"), ("Noise cancelling", "Adaptive ANC"), ("Battery", "40 h"), ("Connectivity", "Bluetooth 5.3, multipoint")),
    "earbuds-lite": (("Type", "In-ear, true wireless"), ("Battery", "24 h with case"), ("Water resistance", "IPX4")),
    "earbuds-pro": (("Type", "In-ear, true wireless"), ("Noise cancelling", "Active ANC"), ("Audio", "Spatial audio"), ("Charging", "Wireless case")),
    "speaker-boom": (("Water resistance", "IP67"), ("Battery", "18 h"), ("Pairing", "Stereo pair")),
    "soundbar-s2": (("Audio", "Dolby Atmos"), ("Subwoofer", "Wireless"), ("Inputs", "HDMI eARC, optical")),
    "mic-halo": (("Type", "Cardioid condenser"), ("Connection", "USB-C"), ("Use", "Calls, streaming, podcasts")),
    "watch-active2": (("Display", "AMOLED"), ("GPS", "Built-in"), ("Sensors", "Heart rate, SpO2, sleep"), ("Battery", "7 days")),
    "band-fit": (("Sensors", "SpO2, sleep score"), ("Battery", "14 days"), ("Weight", "24 g")),
    "keyboard-mk75": (("Layout", "75%"), ("Switches", "Hot-swap"), ("Connection", "Wireless + USB-C")),
    "mouse-glide": (("Grip", "Ergonomic, silent clicks"), ("Sensor", "4000 DPI"), ("Battery", "70 days")),
    "monitor-27q": (("Size", "27 in"), ("Resolution", "2560 x 1440 IPS"), ("Refresh rate", "100 Hz"), ("USB-C", "65 W power delivery")),
    "webcam-4k": (("Resolution", "4K"), ("Framing", "Auto-framing"), ("Mics", "Dual, noise-reducing")),
    "usbc-hub-7in1": (("Ports", "HDMI 4K, 3x USB-A, SD"), ("Passthrough", "100 W")),
    "dock-tb4": (("Displays", "Dual 4K"), ("Network", "2.5 GbE"), ("Charging", "96 W"), ("Ports", "11")),
    "laptop-stand-al": (("Material", "Aluminium"), ("Height", "Adjustable"), ("Portable", "Folds flat")),
    "lamp-halo": (("Type", "Monitor light bar"), ("Colour temperature", "2700-6500 K")),
    "chair-atlas": (("Back", "Mesh"), ("Lumbar", "Adjustable"), ("Armrests", "4D"), ("Max load", "120 kg")),
    "laptop-air14": (("Display", "14 in 2.8K OLED"), ("Battery", "18 h"), ("Weight", "1.2 kg")),
    "tablet-11": (("Display", "11 in, 120 Hz"), ("Storage", "128 GB"), ("Stylus", "Supported")),
    "ssd-1tb": (("Speed", "1050 MB/s"), ("Connection", "USB-C"), ("Build", "Drop resistant")),
    "ereader-folio": (("Display", "7 in e-ink, glare-free"), ("Light", "Warm light"), ("Water resistance", "IPX8")),
    "powerbank-20k": (("Capacity", "20,000 mAh"), ("Output", "45 W USB-C PD"), ("Charges", "Phones and laptops")),
    "charger-65w": (("Output", "65 W GaN"), ("Ports", "2x USB-C, 1x USB-A"), ("Pins", "Foldable")),
    "cable-c2c": (("Length", "2 m"), ("Power", "100 W"), ("Build", "Nylon braided")),
    "pad-wireless": (("Standard", "Qi2"), ("Output", "15 W")),
    "drone-skylark": (("Weight", "Under 250 g"), ("Camera", "4K/60 gimbal"), ("Flight time", "34 min")),
    "actioncam-trail": (("Video", "4K/60, stabilised"), ("Waterproof", "10 m"), ("Screen", "Front + rear")),
    "camera-prism": (("Sensor", "24 MP APS-C"), ("Video", "4K"), ("Lens", "15-45 mm kit")),
    "vr-horizon": (("Type", "Standalone mixed reality"), ("Storage", "128 GB"), ("Tracking", "Hand tracking")),
    "gamepad-arc": (("Sticks", "Hall-effect"), ("Works with", "PC, phone, TV")),
    "headset-gx": (("Connection", "Low-latency wireless"), ("Mic", "Detachable"), ("Audio", "7.1 surround")),
    "speaker-hearth": (("Assistant", "Voice assistant built in"), ("Sound", "Room-filling 360°")),
    "bulb-hearth": (("Colours", "16 million"), ("Pack", "2 bulbs"), ("Control", "App, voice, schedules")),
    "cam-hearth": (("Resolution", "2K"), ("Night vision", "Yes"), ("Detection", "Person detection"), ("Storage", "Local microSD")),
    "router-mesh": (("Standard", "Wi-Fi 7"), ("Coverage", "5,000 sq ft"), ("Pack", "2 nodes")),
    "gift-card-500": (("Delivery", "Emailed instantly"), ("Validity", "12 months")),
}

# Extra variants (Shopify: one product, several purchasable variants).
# handle -> (option name, default variant value, ((sku, value, price, compare_at), ...))
VARIANTS: dict[str, tuple[str, str, tuple[tuple[str, str, int, int | None], ...]]] = {
    "nc-headphones-x1": ("Colour", "Midnight Black", (("nc-headphones-x1-silver", "Silver", 2_499_000, 2_999_000),)),
    "earbuds-lite": ("Colour", "Navy", (("earbuds-lite-white", "White", 899_900, None),)),
    "watch-active2": ("Case size", "42 mm", (("watch-active2-46", "46 mm", 2_299_000, None),)),
    "laptop-air14": ("Configuration", "16 GB / 512 GB", (("laptop-air14-32", "32 GB / 1 TB", 10_999_000, None),)),
    "ssd-1tb": ("Capacity", "1 TB", (("ssd-2tb", "2 TB", 1_599_900, 1_799_900),)),
}

# HSN code by product type (India GST classification). Demo values.
HSN: dict[str, str] = {
    "audio": "8518", "wearables": "8517", "desk": "8471", "computing": "8471",
    "power": "8504", "cameras": "8525", "gaming": "9504", "smart-home": "8517", "gift": "4907",
}

# Smart collections (Shopify-style rules over tags / price).
COLLECTIONS: dict[str, str] = {
    "work-from-home": "Work from home",
    "travel": "Travel essentials",
    "creator": "Creator kit",
    "gifts-under-5000": "Gifts under ₹5,000",
    "deals": "Deals",
}
# fmt: on
