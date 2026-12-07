import { useEffect, useRef, useState } from "react";
import { formatRupees } from "../lib/humanize";
import type { TestId } from "../lib/demoTests";
import type { Cart } from "../lib/types";
import { CartIcon, CloseIcon, CodeIcon, LogoMark, PlusIcon, RefreshIcon, ShieldIcon } from "./icons";
import { TestsMenu } from "./TestsMenu";

interface Props {
  merchant: string;
  tagline: string;
  associateName: string;
  technical: boolean;
  onToggleTechnical: () => void;
  cart: Cart;
  activeTests: ReadonlySet<TestId>;
  onToggleTest: (id: TestId) => void;
  onNewRun: () => void;
  onCheckout: () => void;
  checkoutDisabled: boolean;
  onIncrement: (sku: string) => void;
  onDecrement: (sku: string) => void;
  onRemove: (sku: string) => void;
}

export function StoreHeader({
  merchant,
  tagline,
  associateName,
  technical,
  onToggleTechnical,
  cart,
  activeTests,
  onToggleTest,
  onNewRun,
  onCheckout,
  checkoutDisabled,
  onIncrement,
  onDecrement,
  onRemove,
}: Props) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const count = cart.lines.reduce((n, l) => n + l.quantity, 0);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    window.addEventListener("mousedown", close);
    return () => window.removeEventListener("mousedown", close);
  }, [open]);

  return (
    <header className="store-header">
      <div className="brand">
        <LogoMark />
        <div>
          <div className="brand-name">{merchant}</div>
          <div className="brand-tag">{tagline}</div>
        </div>
      </div>

      <div className="header-actions">
        <TestsMenu active={activeTests} onToggle={onToggleTest} />
        <button
          type="button"
          className={`view-toggle${technical ? " is-on" : ""}`}
          aria-pressed={technical}
          onClick={onToggleTechnical}
          title={technical ? "Hide the under-the-hood log" : "Show what happens under the hood"}
        >
          <CodeIcon width={15} height={15} />
          <span className="view-toggle-label">Technical view</span>
        </button>
        <button type="button" className="icon-btn" onClick={onNewRun} title="Start a new run">
          <RefreshIcon />
          <span className="sr-only">New run</span>
        </button>
        <div className="cart-wrap" ref={ref}>
          <button
            type="button"
            className="icon-btn"
            aria-expanded={open}
            aria-haspopup="dialog"
            onClick={() => setOpen((v) => !v)}
          >
            <CartIcon width={20} height={20} />
            {count > 0 && <span className="count-bubble">{count}</span>}
            <span className="sr-only">Cart, {count} items</span>
          </button>
          {open && (
            <div className="cart-pop" role="dialog" aria-label="Cart">
              <div className="cart-pop-head">Your cart</div>
              {count === 0 ? (
                <p className="muted-sm">Empty. Ask {associateName} for ideas.</p>
              ) : (
                <>
                  <ul className="cart-lines">
                    {cart.lines.map((l) => (
                      <li key={l.sku} className="cart-line">
                        <span className="cart-line-name">{l.name}</span>
                        <span className="cart-line-total">{formatRupees(l.total_minor)}</span>
                        <div className="qty-stepper" role="group" aria-label={`Quantity of ${l.name}`}>
                          <button
                            type="button"
                            disabled={checkoutDisabled}
                            onClick={() => (l.quantity > 1 ? onDecrement(l.sku) : onRemove(l.sku))}
                            aria-label={l.quantity > 1 ? `One fewer ${l.name}` : `Remove ${l.name}`}
                          >
                            &minus;
                          </button>
                          <span aria-live="polite">{l.quantity}</span>
                          <button
                            type="button"
                            disabled={checkoutDisabled || l.quantity >= 10}
                            onClick={() => onIncrement(l.sku)}
                            aria-label={`One more ${l.name}`}
                          >
                            <PlusIcon width={12} height={12} />
                          </button>
                        </div>
                        <button
                          type="button"
                          className="cart-line-remove"
                          disabled={checkoutDisabled}
                          onClick={() => onRemove(l.sku)}
                        >
                          <CloseIcon width={12} height={12} />
                          Remove
                        </button>
                      </li>
                    ))}
                  </ul>
                  <div className="cart-total-row">
                    <span>Total</span>
                    <strong>{formatRupees(cart.total_minor)}</strong>
                  </div>
                  <button
                    type="button"
                    className="btn-primary wide"
                    disabled={checkoutDisabled}
                    onClick={() => {
                      setOpen(false);
                      onCheckout();
                    }}
                  >
                    <ShieldIcon width={15} height={15} />
                    Checkout with {associateName}
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
