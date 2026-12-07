import { useEffect, useRef, useState } from "react";
import { formatRupees, humanizeBadge } from "../lib/humanize";
import type { Product, Variant } from "../lib/types";
import { CartIcon, CashIcon, CloseIcon, ReturnIcon, ShieldIcon, TruckIcon } from "./icons";
import { ProductImage } from "./ProductImage";

interface Props {
  product: Product;
  inCartBySku: ReadonlyMap<string, number>;
  disabled: boolean;
  openedBy: "shopper" | "associate";
  associateName: string;
  onAdd: (sku: string) => Promise<boolean>;
  onRemove: (sku: string) => Promise<void>;
  onClose: () => void;
}

function deliveryText(days: [number, number]): string {
  return days[1] === 0 ? "Delivered instantly by email" : `Delivery in ${days[0]}–${days[1]} days`;
}

/** Product page as a drawer over the store area (never over the log). */
export function ProductDrawer({ product: p, inCartBySku, disabled, openedBy, associateName, onAdd, onRemove, onClose }: Props) {
  const [variant, setVariant] = useState<Variant>(p.variants[0]);
  const [busy, setBusy] = useState(false);
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    setVariant(p.variants[0]);
    closeRef.current?.focus();
  }, [p]);

  useEffect(() => {
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [onClose]);

  const badge = humanizeBadge(p.badge);
  const pol = p.policy;
  const inCart = inCartBySku.get(variant.sku) ?? 0;

  const add = async () => {
    setBusy(true);
    await onAdd(variant.sku);
    setBusy(false);
  };

  const removeOne = async () => {
    setBusy(true);
    await onRemove(variant.sku);
    setBusy(false);
  };

  return (
    <div className="drawer-layer" role="dialog" aria-modal="true" aria-labelledby="drawer-title">
      <button type="button" className="drawer-scrim" aria-label="Close product details" onClick={onClose} />
      <aside className="drawer">
        <header className="drawer-head">
          {openedBy === "associate" ? (
            <span className="eyebrow">Opened by {associateName}</span>
          ) : (
            <span className="eyebrow">{p.product_type_label}</span>
          )}
          <button ref={closeRef} type="button" className="drawer-close" onClick={onClose}>
            <CloseIcon width={18} height={18} />
            <span className="sr-only">Close</span>
          </button>
        </header>

        <div className="drawer-body">
          <div className="drawer-media">
            {badge && <span className={`badge badge-${p.badge}`}>{badge}</span>}
            <ProductImage sku={p.handle} name={p.title} />
          </div>

          <span className="pcard-brand">{p.vendor}</span>
          <h2 id="drawer-title" className="drawer-title">
            {p.title}
          </h2>
          <div className="drawer-price">
            <span className="price">{formatRupees(variant.price_minor)}</span>
            {variant.compare_at_minor !== null && (
              <span className="compare">{formatRupees(variant.compare_at_minor)}</span>
            )}
            {p.price_includes_tax && <span className="tax-note">Inclusive of GST</span>}
          </div>

          {p.options.map((opt) => (
            <fieldset key={opt.name} className="variant-picker">
              <legend>{opt.name}</legend>
              <div className="variant-options">
                {p.variants.map((v) => (
                  <button
                    key={v.sku}
                    type="button"
                    aria-pressed={v.sku === variant.sku}
                    disabled={!v.available}
                    onClick={() => setVariant(v)}
                  >
                    {v.options[opt.name] ?? v.title}
                  </button>
                ))}
              </div>
            </fieldset>
          ))}

          <p className="drawer-desc">{p.body}</p>

          {pol && (
            <ul className="policy-grid">
              <li>
                <TruckIcon width={16} height={16} />
                {deliveryText(pol.delivery_days)}
              </li>
              <li className={pol.cod_available ? "" : "is-off"}>
                <CashIcon width={16} height={16} />
                {pol.cod_available ? "Cash on delivery available" : "Prepaid only (no COD)"}
              </li>
              <li className={pol.returnable ? "" : "is-off"}>
                <ReturnIcon width={16} height={16} />
                {pol.returnable ? `${pol.return_window_days}-day returns` : "Non-returnable"}
              </li>
              <li className={pol.warranty_months ? "" : "is-off"}>
                <ShieldIcon width={16} height={16} />
                {pol.warranty_months ? `${pol.warranty_months}-month warranty` : "No warranty"}
              </li>
            </ul>
          )}

          {p.specs.length > 0 && (
            <dl className="spec-list">
              {p.specs.map((s) => (
                <div key={s.name}>
                  <dt>{s.name}</dt>
                  <dd>{s.value}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>

        <footer className={`drawer-foot${inCart ? " has-remove" : ""}`}>
          {inCart > 0 && (
            <button type="button" className="btn-remove" disabled={disabled || busy} onClick={removeOne}
              aria-label={inCart === 1 ? "Remove from cart" : "Remove one from cart"}>
              &minus;
            </button>
          )}
          <button
            type="button"
            className="btn-primary wide"
            disabled={disabled || busy || !variant.available}
            onClick={add}
          >
            <CartIcon width={16} height={16} />
            {busy ? "Adding…" : inCart ? `Add another · ${inCart} in cart` : "Add to cart"}
          </button>
        </footer>
      </aside>
    </div>
  );
}
