import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Catalogue } from "./components/Catalogue";
import { ChatPane } from "./components/ChatPane";
import { LogPane } from "./components/LogPane";
import { ProductDrawer } from "./components/ProductDrawer";
import { ResizableSplit } from "./components/ResizableSplit";
import { StoreHeader } from "./components/StoreHeader";
import { TrustedSurface } from "./components/TrustedSurface";
import { useAspectLayout } from "./hooks/useAspectLayout";
import { useEventStream } from "./hooks/useEventStream";
import {
  addItems,
  ApiError,
  approveCheckout,
  createSession,
  declineCheckout,
  fetchCatalog,
  fetchStore,
  removeItem,
  sendChat,
} from "./lib/api";
import type { TestId } from "./lib/demoTests";
import { formatRupees } from "./lib/humanize";
import { applyTheme } from "./lib/theme";
import type {
  Approval,
  Cart,
  CatalogueFocus,
  Category,
  ChatTurn,
  Display,
  Product,
  StoreConfig,
} from "./lib/types";

const EMPTY_CART: Cart = { lines: [], total_minor: 0 };
const VIEW_KEY = "sathi:technical-view";
const LOG_EXIT_MS = 220;

let turnSeq = 0;
const turn = (role: ChatTurn["role"], text: string, extra?: Partial<ChatTurn>): ChatTurn => ({
  id: `t${++turnSeq}`,
  role,
  text,
  ...extra,
});

function joinNames(names: string[]): string {
  if (names.length <= 1) return names[0] ?? "";
  return `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
}

function readView(): boolean {
  try {
    return window.localStorage.getItem(VIEW_KEY) === "1";
  } catch {
    return false;
  }
}

/** The newest product set the associate showed becomes the catalogue focus. */
function focusFrom(displays: Display[]): CatalogueFocus | null {
  const last = [...displays].reverse().find((d) => d.type === "products");
  if (!last || last.type !== "products") return null;
  return {
    heading: last.heading,
    handles: last.products.map((p) => p.handle),
    reasons: last.reasons ?? {},
  };
}

interface DrawerState {
  product: Product;
  openedBy: "shopper" | "associate";
}

export default function App() {
  const [config, setConfig] = useState<StoreConfig | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [activeTests, setActiveTests] = useState<ReadonlySet<TestId>>(() => new Set());
  const [cart, setCart] = useState<Cart>(EMPTY_CART);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [approval, setApproval] = useState<Approval | null>(null);
  const [paying, setPaying] = useState(false);
  const [payError, setPayError] = useState<string | null>(null);
  const [focus, setFocus] = useState<CatalogueFocus | null>(null);
  const [drawer, setDrawer] = useState<DrawerState | null>(null);
  const [technical, setTechnical] = useState(readView);
  const [logMounted, setLogMounted] = useState(technical);
  const storeBodyRef = useRef<HTMLDivElement>(null);
  const layout = useAspectLayout(storeBodyRef);
  const { events, status } = useEventStream(sessionId);

  const associateName = config?.associate.name ?? "Lumi";
  const qtyBySku = useMemo(() => new Map(cart.lines.map((l) => [l.sku, l.quantity])), [cart]);

  const startRun = useCallback(async (tests: ReadonlySet<TestId>) => {
    setError(null);
    try {
      const s = await createSession([...tests]);
      setSessionId(s.session_id);
      setCart(s.cart);
      setTurns([]);
      setApproval(null);
      setPayError(null);
      setFocus(null);
      setDrawer(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not start a session.");
    }
  }, []);

  useEffect(() => {
    Promise.all([fetchStore(), fetchCatalog()])
      .then(([store, c]) => {
        applyTheme(store.theme);
        document.title = `${store.store.name} · Assisted checkout`;
        setConfig(store);
        setProducts(c.products);
        setCategories(c.categories);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Store failed to load."));
    void startRun(new Set());
  }, [startRun]);

  // Slide the log out before unmounting it.
  useEffect(() => {
    try {
      window.localStorage.setItem(VIEW_KEY, technical ? "1" : "0");
    } catch {
      /* preference just isn't remembered */
    }
    if (technical) {
      setLogMounted(true);
      return;
    }
    const t = window.setTimeout(() => setLogMounted(false), LOG_EXIT_MS);
    return () => window.clearTimeout(t);
  }, [technical]);

  const handleSend = useCallback(
    async (text: string) => {
      if (!sessionId || pending) return;
      setTurns((prev) => [...prev, turn("user", text)]);
      setPending(true);
      setError(null);
      try {
        const res = await sendChat(sessionId, text);
        setCart(res.cart);
        setTurns((prev) => [...prev, turn("agent", res.reply, { displays: res.displays })]);
        setPayError(null);
        setApproval(res.approval);
        const nextFocus = focusFrom(res.displays);
        if (nextFocus) setFocus(nextFocus);
        const detail = [...res.displays].reverse().find((d) => d.type === "detail");
        if (detail && detail.type === "detail") setDrawer({ product: detail.product, openedBy: "associate" });
      } catch (e) {
        const msg = e instanceof ApiError ? e.message : "Message failed.";
        setTurns((prev) => [...prev, turn("system", msg)]);
      } finally {
        setPending(false);
      }
    },
    [sessionId, pending],
  );

  // Card adds skip the LLM: the cart changes directly, the agent is told via a
  // [Store] history note, and the chat shows one confirmation line.
  const handleAdd = useCallback(
    async (skus: string[]): Promise<boolean> => {
      if (!sessionId || pending) return false;
      try {
        const res = await addItems(sessionId, skus);
        setCart(res.cart);
        setApproval(null);
        setTurns((prev) => [
          ...prev,
          turn("notice", `Added ${joinNames(res.added)} · cart total ${formatRupees(res.cart.total_minor)}`),
        ]);
        return true;
      } catch (e) {
        const msg = e instanceof ApiError ? e.message : "Could not add to cart.";
        setTurns((prev) => [...prev, turn("system", msg)]);
        return false;
      }
    },
    [sessionId, pending],
  );

  const handleRemove = useCallback(
    async (sku: string, quantity?: number) => {
      if (!sessionId || pending) return;
      try {
        const res = await removeItem(sessionId, sku, quantity);
        setCart(res.cart);
        setApproval(null);
        setTurns((prev) => [
          ...prev,
          turn("notice", `Removed ${res.quantity > 1 ? `${res.quantity} × ` : ""}${res.removed} · cart total ${formatRupees(res.cart.total_minor)}`),
        ]);
      } catch (e) {
        const msg = e instanceof ApiError ? e.message : "Could not update the cart.";
        setTurns((prev) => [...prev, turn("system", msg)]);
      }
    },
    [sessionId, pending],
  );
  const removeLine = useCallback((sku: string) => void handleRemove(sku), [handleRemove]);
  const decrementLine = useCallback((sku: string) => void handleRemove(sku, 1), [handleRemove]);
  const incrementLine = useCallback((sku: string) => void handleAdd([sku]), [handleAdd]);

  const openProduct = useCallback((p: Product) => setDrawer({ product: p, openedBy: "shopper" }), []);
  const closeDrawer = useCallback(() => setDrawer(null), []);
  const clearFocus = useCallback(() => setFocus(null), []);
  const addFromDrawer = useCallback((sku: string) => handleAdd([sku]), [handleAdd]);

  // Products with variants open the product page to pick one, as stores do.
  const handleGridAdd = useCallback(
    (p: Product) => {
      if (p.variants.length > 1) openProduct(p);
      else void handleAdd([p.sku]);
    },
    [handleAdd, openProduct],
  );

  const handleGridRemove = useCallback((p: Product) => void handleRemove(p.sku, 1), [handleRemove]);
  const removeFromDrawer = useCallback((sku: string) => handleRemove(sku, 1), [handleRemove]);

  const handleCheckout = useCallback(() => void handleSend("I'm ready to check out."), [handleSend]);

  const handleApprove = useCallback(
    async (instrumentId: string) => {
      if (!sessionId || !approval) return;
      setPaying(true);
      setPayError(null);
      try {
        // Backend signs and settles first; the UI only changes on success.
        const res = await approveCheckout(sessionId, approval.id, instrumentId);
        setCart(res.cart);
        setApproval(null);
        const o = res.order;
        setTurns((prev) => [
          ...prev,
          turn("receipt", `Order ${o.order_id} confirmed · ${formatRupees(o.total_minor)} · ${o.instrument}`),
        ]);
      } catch (e) {
        setPayError(e instanceof ApiError ? e.message : "Payment failed.");
      } finally {
        setPaying(false);
      }
    },
    [sessionId, approval],
  );

  const handleDecline = useCallback(async () => {
    if (!sessionId) return;
    try {
      await declineCheckout(sessionId);
    } catch {
      /* declining is best-effort; the approval simply lapses */
    }
    setApproval(null);
    setTurns((prev) => [...prev, turn("system", "You declined. Nothing was charged.")]);
  }, [sessionId]);

  const toggleTest = useCallback(
    (id: TestId) => {
      const next = new Set(activeTests);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      setActiveTests(next);
      void startRun(next);
    },
    [activeTests, startRun],
  );

  const newRun = useCallback(() => void startRun(activeTests), [activeTests, startRun]);
  const toggleTechnical = useCallback(() => setTechnical((v) => !v), []);
  const closeTechnical = useCallback(() => setTechnical(false), []);
  const busy = !sessionId || pending;

  const catalogue = (
    <Catalogue
      categories={categories}
      products={products}
      cart={cart}
      disabled={busy}
      focus={focus}
      associateName={associateName}
      onClearFocus={clearFocus}
      onAdd={handleGridAdd}
      onRemove={handleGridRemove}
      onOpen={openProduct}
    />
  );
  const chat = (
    <ChatPane
      turns={turns}
      cart={cart}
      pending={pending}
      disabled={!sessionId}
      onSend={handleSend}
      onAdd={handleAdd}
      onOpen={openProduct}
      products={products}
      associateName={associateName}
      associateRole={config?.associate.role ?? "Shopping assistant"}
      greeting={config?.associate.greeting ?? ""}
      suggestions={config?.associate.suggestions ?? []}
    />
  );

  const store = (
    <section className="shop-pane" aria-label="Store">
      <StoreHeader
        merchant={config?.store.name ?? ""}
        tagline={config?.store.tagline ?? ""}
        associateName={associateName}
        technical={technical}
        onToggleTechnical={toggleTechnical}
        cart={cart}
        activeTests={activeTests}
        onToggleTest={toggleTest}
        onNewRun={newRun}
        onCheckout={handleCheckout}
        checkoutDisabled={busy}
        onIncrement={incrementLine}
        onDecrement={decrementLine}
        onRemove={removeLine}
      />
      {error && <div className="banner-error">{error}</div>}
      <div className="store-body" ref={storeBodyRef} data-layout={layout}>
        <ResizableSplit
          orientation={layout === "side" ? "horizontal" : "vertical"}
          storageKey="sathi:store-split"
          initial={layout === "side" ? 0.6 : 0.5}
          min={layout === "side" ? 0.4 : 0.2}
          max={layout === "side" ? 0.75 : 0.8}
          label="Resize catalogue and chat"
          first={catalogue}
          second={chat}
        />
      </div>
      {/* Overlays are scoped to the store area so they never cover the log. */}
      {drawer && (
        <ProductDrawer
          product={drawer.product}
          openedBy={drawer.openedBy}
          associateName={associateName}
          inCartBySku={qtyBySku}
          disabled={busy}
          onAdd={addFromDrawer}
          onRemove={removeFromDrawer}
          onClose={closeDrawer}
        />
      )}
      {approval && (
        <TrustedSurface
          key={approval.id}
          approval={approval}
          busy={paying}
          error={payError}
          onApprove={handleApprove}
          onDecline={handleDecline}
        />
      )}
    </section>
  );

  return (
    <div className="app" data-view={technical ? "technical" : "pitch"}>
      <ResizableSplit
        orientation="horizontal"
        storageKey="sathi:log-split"
        initial={0.62}
        min={0.4}
        max={0.8}
        label="Resize store and technical log"
        className={`app-split${technical ? " log-in" : " log-out"}`}
        first={store}
        second={logMounted ? <LogPane events={events} status={status} onClose={closeTechnical} /> : null}
      />
    </div>
  );
}
