import { memo, useEffect, useMemo, useRef, useState } from "react";
import { qtyByHandle } from "../lib/cartQty";
import type { Cart, CatalogueFocus, Category, Product } from "../lib/types";
import { CloseIcon, SearchIcon, SparkIcon } from "./icons";
import { ProductCard } from "./ProductCard";
import { ProductImage } from "./ProductImage";

interface Props {
  categories: Category[];
  products: Product[];
  cart: Cart;
  disabled: boolean;
  focus: CatalogueFocus | null;
  associateName: string;
  onClearFocus: () => void;
  onAdd: (product: Product) => void;
  onRemove: (product: Product) => void;
  onOpen: (product: Product) => void;
}

// A representative product photo per category tile.
const TILE_SKU: Record<string, string> = {
  audio: "nc-headphones-x1",
  wearables: "watch-active2",
  desk: "chair-atlas",
  computing: "laptop-air14",
  power: "charger-65w",
  cameras: "camera-prism",
  gaming: "vr-horizon",
  "smart-home": "router-mesh",
  gift: "gift-card-500",
};

function CatalogueImpl({
  categories,
  products,
  cart,
  disabled,
  focus,
  associateName,
  onClearFocus,
  onAdd,
  onRemove,
  onOpen,
}: Props) {
  const [active, setActive] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);
  const qty = useMemo(() => qtyByHandle(cart, products), [cart, products]);

  // A new focus from the associate scrolls the shelf to the top.
  useEffect(() => {
    if (focus) rootRef.current?.scrollTo({ top: 0, behavior: "smooth" });
  }, [focus]);

  const visible = useMemo(() => {
    if (focus) {
      const byHandle = new Map(products.map((p) => [p.handle, p]));
      return focus.handles.map((h) => byHandle.get(h)).filter((p): p is Product => Boolean(p));
    }
    const q = filter.trim().toLowerCase();
    return products.filter(
      (p) =>
        (!active || p.product_type === active) &&
        (!q || `${p.title} ${p.vendor} ${p.product_type_label} ${p.tags.join(" ")}`.toLowerCase().includes(q)),
    );
  }, [products, active, filter, focus]);

  const activeLabel = categories.find((c) => c.slug === active)?.label ?? "All products";

  return (
    <div className="catalogue" ref={rootRef}>
      <div className="tiles" role="tablist" aria-label="Categories">
        {categories.map((c) => (
          <button
            key={c.slug}
            type="button"
            role="tab"
            aria-selected={!focus && active === c.slug}
            className={`tile tile-${c.slug}`}
            onClick={() => {
              onClearFocus();
              setActive((cur) => (cur === c.slug ? null : c.slug));
            }}
          >
            <span className="tile-text">
              <span className="tile-label">{c.label}</span>
              <span className="tile-count">{c.count} items</span>
            </span>
            <span className="tile-img">
              <ProductImage sku={TILE_SKU[c.slug] ?? ""} name={c.label} size="sm" />
            </span>
          </button>
        ))}
      </div>

      {focus ? (
        <div className="focus-bar" key={focus.heading + focus.handles.join()}>
          <span className="focus-chip">
            <SparkIcon width={13} height={13} />
            {associateName} is showing you
          </span>
          <h2 className="focus-title">{focus.heading}</h2>
          <button type="button" className="focus-clear" onClick={onClearFocus}>
            <CloseIcon width={14} height={14} />
            Show all products
          </button>
        </div>
      ) : (
        <div className="section-head">
          <h2>{activeLabel}</h2>
          <label className="filter">
            <SearchIcon width={15} height={15} />
            <input
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              placeholder="Filter products"
              aria-label="Filter products"
            />
          </label>
        </div>
      )}

      {visible.length === 0 ? (
        <p className="empty-inline">No products match. Try another filter or ask {associateName}.</p>
      ) : (
        <div className={`grid${focus ? " is-focused" : ""}`}>
          {visible.map((p) => (
            <ProductCard
              key={p.handle}
              product={p}
              inCart={qty.get(p.handle) ?? 0}
              disabled={disabled}
              reason={focus?.reasons[p.handle]}
              onAction={onAdd}
              onRemove={onRemove}
              onOpen={onOpen}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export const Catalogue = memo(CatalogueImpl);
