import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { qtyByHandle } from "../lib/cartQty";
import type { Cart, ChatTurn, Product } from "../lib/types";
import { Markdown } from "./Markdown";
import { ProductRail } from "./ProductRail";
import { ArrowRightIcon, CartIcon, CheckIcon, EyeIcon, SparkIcon } from "./icons";

interface Props {
  turns: ChatTurn[];
  cart: Cart;
  pending: boolean;
  disabled: boolean;
  onSend: (text: string) => void;
  onAdd: (skus: string[]) => Promise<boolean>;
  onOpen: (product: Product) => void;
  products: Product[];
  associateName: string;
  associateRole: string;
  greeting: string;
  suggestions: string[];
}

export function ChatPane({ turns, cart, pending, disabled, onSend, onAdd, onOpen, products, associateName, associateRole, greeting, suggestions }: Props) {
  const [draft, setDraft] = useState("");
  const logRef = useRef<HTMLDivElement>(null);
  const lastTurnRef = useRef<HTMLDivElement>(null);
  const qty = useMemo(() => qtyByHandle(cart, products), [cart, products]);
  const last = turns[turns.length - 1];

  // New agent replies scroll to their *start* so the text is read before the
  // product rail; anything else (user message, typing) pins to the bottom.
  useEffect(() => {
    const log = logRef.current;
    if (!log) return;
    if (!pending && last?.role === "agent" && lastTurnRef.current) {
      log.scrollTo({ top: lastTurnRef.current.offsetTop - 12, behavior: "smooth" });
    } else {
      log.scrollTo({ top: log.scrollHeight, behavior: "smooth" });
    }
  }, [turns.length, pending, last?.role]);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const text = draft.trim();
    if (!text || pending || disabled) return;
    onSend(text);
    setDraft("");
  };

  return (
    <section className="chat" aria-label={`Chat with ${associateName}`}>
      <div className="chat-head">
        <span className="avatar" aria-hidden="true">
          <SparkIcon width={16} height={16} />
        </span>
        <div>
          <div className="chat-title">{associateName}</div>
          <div className="chat-sub">{associateRole} &middot; can fill your cart, never pay</div>
        </div>
      </div>

      <div className="chat-log" ref={logRef} aria-live="polite" style={{ position: "relative" }}>
        {turns.length === 0 && (
          <div className="welcome">
            <p className="eyebrow">Ask, don&rsquo;t scroll</p>
            <h3>{greeting}</h3>
            <div className="suggestions">
              {suggestions.map((s) => (
                <button key={s} type="button" disabled={disabled} onClick={() => onSend(s)}>
                  {s}
                  <ArrowRightIcon width={14} height={14} />
                </button>
              ))}
            </div>
          </div>
        )}

        {turns.map((t) => (
          <div
            key={t.id}
            ref={t === last ? lastTurnRef : undefined}
            className={`turn turn-${t.role}`}
          >
            {t.role === "receipt" ? (
              <div className="receipt-pill">
                <CheckIcon width={15} height={15} />
                {t.text}
              </div>
            ) : t.role === "notice" ? (
              <div className="notice-pill">
                <CartIcon width={15} height={15} />
                {t.text}
              </div>
            ) : (
              <div className={`bubble bubble-${t.role}`}>
                {t.role === "agent" ? <Markdown text={t.text} /> : t.text}
              </div>
            )}
            {t.displays?.map((d, i) =>
              d.type === "products" ? (
                <ProductRail
                  key={i}
                  display={d}
                  qty={qty}
                  disabled={disabled || pending}
                  onAdd={onAdd}
                  onOpen={onOpen}
                />
              ) : (
                <button key={i} type="button" className="detail-chip" onClick={() => onOpen(d.product)}>
                  <EyeIcon width={14} height={14} />
                  Opened <strong>{d.product.title}</strong>
                  <span className="detail-chip-cta">View</span>
                </button>
              ),
            )}
          </div>
        ))}

        {pending && (
          <div className="turn turn-agent">
            <div className="bubble bubble-agent typing" aria-label={`${associateName} is typing`}>
              <span />
              <span />
              <span />
            </div>
          </div>
        )}
      </div>

      <form className="composer" onSubmit={submit}>
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={`Ask ${associateName} for ideas, comparisons or a bundle…`}
          maxLength={2000}
          disabled={disabled}
          aria-label={`Message ${associateName}`}
        />
        <button type="submit" className="btn-primary" disabled={!draft.trim() || pending || disabled}>
          Send
        </button>
      </form>
    </section>
  );
}
