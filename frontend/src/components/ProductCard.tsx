import { memo } from "react";
import { formatRupees, humanizeBadge } from "../lib/humanize";
import type { Product } from "../lib/types";
import { CartIcon, CheckIcon, PlusIcon, SparkIcon } from "./icons";
import { ProductImage } from "./ProductImage";

interface Props {
  product: Product;
  inCart: number;
  disabled: boolean;
  /** "grid": the button adds straight to the cart. "rail": it toggles selection. */
  variant?: "grid" | "rail";
  selected?: boolean;
  reason?: string;
  onAction: (product: Product) => void;
  /** Grid only: take one unit back out of the cart (single-variant products). */
  onRemove?: (product: Product) => void;
  onOpen?: (product: Product) => void;
}

function ProductCardImpl({
  product: p,
  inCart,
  disabled,
  variant = "grid",
  selected = false,
  reason,
  onAction,
  onRemove,
  onOpen,
}: Props) {
  const label = humanizeBadge(p.badge);
  const isRail = variant === "rail";
  const fromPrice = p.variants.length > 1 && new Set(p.variants.map((v) => v.price_minor)).size > 1;
  return (
    <article className={`pcard pcard-${variant}${selected ? " is-selected" : ""}${reason ? " is-picked" : ""}`}>
      {label && <span className={`badge badge-${p.badge}`}>{label}</span>}
      <button
        type="button"
        className="pcard-open"
        onClick={() => onOpen?.(p)}
        disabled={!onOpen}
        aria-label={`View details: ${p.title}`}
      >
        <ProductImage sku={p.handle} name={p.title} size={isRail ? "sm" : "md"} />
      </button>
      <div className="pcard-body">
        <span className="pcard-brand">{p.vendor}</span>
        <h3 className="pcard-name">
          {onOpen ? (
            <button type="button" className="link-reset" onClick={() => onOpen(p)}>
              {p.title}
            </button>
          ) : (
            p.title
          )}
        </h3>
        <div className="pcard-price">
          <span className="price">
            {fromPrice && <span className="from">from </span>}
            {formatRupees(p.price_minor)}
          </span>
          {p.compare_at_minor !== null && <span className="compare">{formatRupees(p.compare_at_minor)}</span>}
        </div>
        {p.variants.length > 1 && (
          <span className="pcard-variants">
            {p.variants.length} {p.options[0]?.name.toLowerCase() ?? "options"}s
          </span>
        )}
        {reason && (
          <span className="pcard-reason">
            <SparkIcon width={11} height={11} />
            {reason}
          </span>
        )}
        {isRail && inCart > 0 && <span className="pcard-incart">In cart · {inCart}</span>}
      </div>
      {isRail ? (
        <button
          type="button"
          className={`btn-select${selected ? " is-on" : ""}`}
          aria-pressed={selected}
          disabled={disabled}
          onClick={() => onAction(p)}
        >
          {selected ? <CheckIcon width={14} height={14} /> : <PlusIcon width={14} height={14} />}
          {selected ? "Selected" : "Select"}
        </button>
      ) : inCart > 0 && p.variants.length === 1 && onRemove ? (
        <div className="card-stepper" role="group" aria-label={`${p.title} in cart`}>
          <button type="button" disabled={disabled} onClick={() => onRemove(p)}
            aria-label={inCart === 1 ? `Remove ${p.title} from cart` : `Remove one ${p.title}`}>
            &minus;
          </button>
          <span aria-live="polite"><CheckIcon width={14} height={14} />In cart · {inCart}</span>
          <button type="button" disabled={disabled || inCart >= 10} onClick={() => onAction(p)}
            aria-label={`Add one more ${p.title}`}>
            +
          </button>
        </div>
      ) : (
        <button
          type="button"
          className={`btn-primary${inCart ? " is-added" : ""}`}
          disabled={disabled}
          onClick={() => onAction(p)}
        >
          {inCart ? <CheckIcon width={15} height={15} /> : <CartIcon width={15} height={15} />}
          {p.variants.length > 1
            ? inCart
              ? `In cart · ${inCart} · Options`
              : "Choose options"
            : inCart
              ? `In cart · ${inCart} · Add`
              : "Add to cart"}
        </button>
      )}
    </article>
  );
}

export const ProductCard = memo(ProductCardImpl);
