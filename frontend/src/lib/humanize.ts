// Every internal enum or key that reaches the screen goes through here.
import type { Kind, Lane, LogEvent } from "./types";

export const LANES: readonly Lane[] = [
  "shopping_agent",
  "merchant",
  "credential_provider",
  "processor",
  "trusted_surface",
];

export const LANE_LABELS: Record<Lane, string> = {
  shopping_agent: "Shopping agent",
  merchant: "Merchant",
  credential_provider: "Card issuer",
  processor: "Processor",
  trusted_surface: "Approval screen",
  system: "System",
};

export const LANE_HINTS: Record<Lane, string> = {
  shopping_agent: "LLM: proposes, never pays",
  merchant: "Signs the cart",
  credential_provider: "Credential Provider: issues payment tokens",
  processor: "Merchant Payment Processor",
  trusted_surface: "Non-AI screen where you consent",
  system: "",
};

const KIND_LABELS: Record<Kind, string> = {
  "llm.call": "LLM call",
  "tool.call": "Tool call",
  "tool.result": "Tool result",
  "jwt.sign": "Signed",
  "jwt.verify": "Verified",
  "hash.link": "Hash link",
  "constraint.check": "Limit check",
  receipt: "Receipt",
  approval: "Consent",
  info: "Step",
  "user.message": "You",
  "agent.message": "Agent reply",
  error: "Error",
};

export type Tone = "agentic" | "deterministic" | "error" | "neutral";

export function humanizeKind(kind: Kind): string {
  return KIND_LABELS[kind] ?? "Event";
}

export function kindTone(kind: Kind): Tone {
  if (kind === "llm.call" || kind === "tool.call") return "agentic";
  if (kind === "error") return "error";
  if (["jwt.sign", "jwt.verify", "hash.link", "constraint.check", "receipt", "approval"].includes(kind)) {
    return "deterministic";
  }
  return "neutral";
}

const INR = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 2,
  minimumFractionDigits: 0,
});

/** Missing money is shown as an em dash, never as zero. */
export function formatRupees(minor: number | null | undefined): string {
  if (minor === null || minor === undefined || Number.isNaN(minor)) return "—";
  return INR.format(minor / 100);
}

export function shortHash(h: string): string {
  return h.length > 20 ? `${h.slice(0, 10)}\u2026${h.slice(-6)}` : h;
}

function fmtCount(n: unknown): string {
  return typeof n === "number" ? n.toLocaleString("en-IN") : "—";
}

function cartSummary(cart: unknown): string | null {
  if (!cart || typeof cart !== "object") return null;
  const c = cart as { lines?: { quantity: number }[]; total_minor?: number };
  const items = (c.lines ?? []).reduce((n, l) => n + l.quantity, 0);
  return `Cart: ${items} item${items === 1 ? "" : "s"} · ${formatRupees(c.total_minor)}`;
}

/** One plain-English detail line under the event summary (Narrative view). */
export function eventDetail(e: LogEvent): string | null {
  const d = e.data;
  switch (e.kind) {
    case "llm.call":
      return `${String(d.model ?? "model")} · ${fmtCount(d.latency_ms)} ms · ${fmtCount(
        d.input_tokens,
      )} in / ${fmtCount(d.output_tokens)} out tokens`;
    case "tool.call":
      return `${String(d.name)}(${JSON.stringify(d.arguments ?? {})})`;
    case "tool.result": {
      const r = (d.result ?? {}) as Record<string, unknown>;
      if (typeof r.error === "string") return r.error;
      if (Array.isArray(r.results)) return `${r.results.length} product(s) found`;
      return cartSummary(r.cart);
    }
    case "user.message":
    case "agent.message":
      return typeof d.text === "string" ? d.text.replace(/\*\*/g, "") : null;
    case "error":
      if (typeof d.error === "string") return d.error;
      return typeof d.reason === "string" ? d.reason : null;
    case "jwt.sign":
      return typeof d.kid === "string" ? `ES256 \u00b7 key ${d.kid}` : null;
    case "hash.link":
      if (typeof d.match === "boolean") return d.match ? "Hashes match" : "Hashes DO NOT match";
      return typeof d.checkout_hash === "string" ? `sha-256: ${shortHash(d.checkout_hash)}` : null;
    case "constraint.check": {
      const checks = Array.isArray(d.checks) ? (d.checks as { passed: boolean }[]) : [];
      const ok = checks.filter((c) => c.passed).length;
      return checks.length ? `${ok}/${checks.length} checks passed` : null;
    }
    case "receipt":
      return typeof d.order_id === "string"
        ? `Order ${d.order_id}`
        : typeof d.payment_id === "string"
          ? `Payment ${shortHash(d.payment_id)}`
          : null;
    case "info":
      if (typeof d.token === "string") return `Token ${d.token}`;
      if (Array.isArray(d.instruments)) {
        return (d.instruments as { description: string }[]).map((i) => i.description).join(" \u00b7 ");
      }
      return null;
    case "approval":
      if (typeof d.instrument === "string") return d.instrument;
      return typeof d.total_minor === "number" ? `Amount ${formatRupees(d.total_minor)}` : null;
    default:
      return null;
  }
}

const BADGE_LABELS: Record<string, string> = {
  new: "New",
  bestseller: "Bestseller",
  sale: "Sale",
};

export function humanizeBadge(badge: string | null | undefined): string | null {
  return badge ? (BADGE_LABELS[badge] ?? null) : null;
}
