import { useCallback, useState } from "react";
import { formatRupees } from "../lib/humanize";
import type { Product, ProductsDisplay } from "../lib/types";
import { CartIcon } from "./icons";
import { ProductCard } from "./ProductCard";

interface Props {
  display: ProductsDisplay;
  qty: ReadonlyMap<string, number>;
  disabled: boolean;
  /** Resolves true when the items were added, so the selection can clear. */
  onAdd: (skus: string[]) => Promise<boolean>;
  onOpen: (product: Product) => void;
}

/** A curated set from the agent. Shoppers pick several, then add them in one go. */
export function ProductRail({ display, qty, disabled, onAdd, onOpen }: Props) {
  const [selected, setSelected] = useState<ReadonlySet<string>>(() => new Set());
  const [busy, setBusy] = useState(false);

  const toggle = useCallback((p: Product) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(p.sku)) next.delete(p.sku);
      else next.add(p.sku);
      return next;
    });
  }, []);

  const picked = display.products.filter((p) => selected.has(p.sku));
  const subtotal = picked.reduce((sum, p) => sum + p.price_minor, 0);

  const addSelected = async () => {
    if (picked.length === 0 || busy) return;
    setBusy(true);
    const ok = await onAdd(picked.map((p) => p.sku));
    setBusy(false);
    if (ok) setSelected(new Set());
  };

  return (
    <div className="rail-wrap">
      <div className="rail-head">{display.heading}</div>
      <div className="rail">
        {display.products.map((p) => (
          <ProductCard
            key={p.handle}
            product={p}
            inCart={qty.get(p.handle) ?? 0}
            disabled={disabled || busy}
            variant="rail"
            selected={selected.has(p.sku)}
            reason={display.reasons?.[p.handle]}
            onAction={toggle}
            onOpen={onOpen}
          />
        ))}
      </div>
      <div className={`rail-bar${picked.length > 0 ? " is-active" : ""}`}>
        <span className="rail-bar-info">
          {picked.length > 0
            ? `${picked.length} selected · ${formatRupees(subtotal)}`
            : "Select items to add them together"}
        </span>
        {picked.length > 0 && (
          <button type="button" className="btn-ghost" disabled={busy} onClick={() => setSelected(new Set())}>
            Clear
          </button>
        )}
        <button
          type="button"
          className="btn-primary"
          disabled={picked.length === 0 || disabled || busy}
          onClick={addSelected}
        >
          <CartIcon width={14} height={14} />
          {busy ? "Adding…" : picked.length > 0 ? `Add selected (${picked.length})` : "Add selected"}
        </button>
      </div>
    </div>
  );
}
