// Product photos live in frontend/assets/products (see CREDITS.md there).
// Vite resolves them at build time; the map is keyed by SKU.
const files = import.meta.glob("../../assets/products/*.jpg", {
  eager: true,
  query: "?url",
  import: "default",
}) as Record<string, string>;

const BY_SKU: Record<string, string> = Object.fromEntries(
  Object.entries(files).map(([path, url]) => [path.split("/").pop()!.replace(/\.jpg$/, ""), url]),
);

// Lifestyle photos (non-white backgrounds) fill the well edge to edge;
// studio shots are contained and multiplied into the card tint.
const COVER = new Set([
  "band-fit",
  "drone-skylark",
  "monitor-27q",
  "laptop-stand-al",
  "pad-wireless",
  "powerbank-20k",
  "speaker-hearth",
  "ssd-1tb",
  "tablet-11",
  "watch-active2",
  "webcam-4k",
]);

export function productImage(sku: string): { src: string; fit: "cover" | "contain" } | null {
  const src = BY_SKU[sku];
  return src ? { src, fit: COVER.has(sku) ? "cover" : "contain" } : null;
}
