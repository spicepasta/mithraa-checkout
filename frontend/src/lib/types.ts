// Mirrors backend/app/events.py, cart.py and catalog.py.

export type Lane =
  | "shopping_agent"
  | "merchant"
  | "credential_provider"
  | "processor"
  | "trusted_surface"
  | "system";

export type Kind =
  | "llm.call"
  | "tool.call"
  | "tool.result"
  | "jwt.sign"
  | "jwt.verify"
  | "hash.link"
  | "constraint.check"
  | "receipt"
  | "approval"
  | "info"
  | "user.message"
  | "agent.message"
  | "error";

export interface LogEvent {
  seq: number;
  ts: number;
  run_id: string;
  lane: Lane;
  kind: Kind;
  summary: string;
  data: Record<string, unknown>;
}

export type Badge = "new" | "bestseller" | "sale";

// Shopify-shaped product (mirrors backend/app/agent/tools.py product_view).
export interface Variant {
  sku: string;
  title: string;
  options: Record<string, string>;
  price_minor: number;
  compare_at_minor: number | null;
  available: boolean;
}

export interface ProductPolicy {
  cod_available: boolean;
  returnable: boolean;
  return_window_days: number;
  delivery_days: [number, number];
  warranty_months: number;
}

export interface Product {
  handle: string;
  sku: string;
  title: string;
  vendor: string;
  product_type: string;
  product_type_label: string;
  body: string;
  tags: string[];
  collections: string[];
  options: { name: string; values: string[] }[];
  variants: Variant[];
  price_minor: number;
  compare_at_minor: number | null;
  badge: Badge | null;
  available: boolean;
  specs: { name: string; value: string }[];
  policy: ProductPolicy | null;
  hsn_code: string;
  gst_rate_pct: number;
  price_includes_tax: boolean;
}

export interface Category {
  slug: string;
  label: string;
  count: number;
}

export interface ProductsDisplay {
  type: "products";
  heading: string;
  products: Product[];
  reasons?: Record<string, string>;
  total_minor: number;
}

export interface DetailDisplay {
  type: "detail";
  product: Product;
}

export type Display = ProductsDisplay | DetailDisplay;

/** The catalogue's current "Lumi is showing you" state. */
export interface CatalogueFocus {
  heading: string;
  handles: string[];
  reasons: Record<string, string>;
}

export interface StoreConfig {
  store: { id: string; name: string; tagline: string; currency: string; locale: string };
  associate: { name: string; role: string; greeting: string; suggestions: string[] };
  theme: { accent: string; accent_hover: string; accent_soft: string; header_from: string; header_to: string };
  policies: Record<string, string>;
}

export interface CartLine {
  sku: string;
  name: string;
  unit_price_minor: number;
  quantity: number;
  total_minor: number;
}

export interface Cart {
  lines: CartLine[];
  total_minor: number;
}

export interface ChatTurn {
  id: string;
  role: "user" | "agent" | "system" | "receipt" | "notice";
  text: string;
  displays?: Display[];
}

export interface Instrument {
  id: string;
  type: string;
  description: string;
}

export interface ApprovalLine {
  name: string;
  quantity: number;
  unit_price_minor: number;
  total_minor: number;
}

export interface Approval {
  id: string;
  checkout_id: string;
  merchant: string | null;
  lines: ApprovalLine[];
  total_minor: number;
  currency: string;
  checkout_hash: string;
  instruments: Instrument[];
  expires_at: number;
}

export interface OrderSummary {
  order_id: string;
  payment_id: string;
  total_minor: number;
  currency: string;
  instrument: string;
}
