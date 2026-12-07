import type { Cart, Product } from "./types";

/** Units in the cart per product handle (all variants summed). */
export function qtyByHandle(cart: Cart, products: readonly Product[]): Map<string, number> {
  const handleOf = new Map<string, string>();
  for (const p of products) for (const v of p.variants) handleOf.set(v.sku, p.handle);
  const out = new Map<string, number>();
  for (const line of cart.lines) {
    const h = handleOf.get(line.sku) ?? line.sku;
    out.set(h, (out.get(h) ?? 0) + line.quantity);
  }
  return out;
}
