// Groups raw events into the narrative view: one block per actor turn, each
// with a few plain-language steps. Repeated steps collapse into counts.
import { LANE_LABELS, eventDetail, formatRupees } from "./humanize";
import type { Kind, Lane, LogEvent } from "./types";

export type ActorKey = Lane | "user";
export type BlockTone = "human" | "ai" | "verified" | "error" | "neutral";

export interface NarrativeStep {
  key: string;
  label: string;
  detail: string | null;
  quote: boolean; // render detail as a quoted message
  count: number;
}

export interface NarrativeBlock {
  id: string;
  actor: ActorKey;
  title: string;
  subtitle: string;
  tone: BlockTone;
  startTs: number;
  steps: NarrativeStep[];
}

const ACTOR_TITLES: Record<ActorKey, [string, string]> = {
  user: ["You", "Human"],
  shopping_agent: ["Shopping agent", "AI (LLM)"],
  merchant: ["Merchant", "Store systems"],
  credential_provider: ["Card issuer", "Holds your payment details"],
  processor: ["Payment processor", "Moves the money"],
  trusted_surface: ["Approval screen", "Non-AI, you decide here"],
  system: ["System", ""],
};

const DETERMINISTIC: readonly Kind[] = ["jwt.sign", "jwt.verify", "hash.link", "constraint.check", "receipt"];
const QUOTE_MAX = 180;

function actorOf(e: LogEvent): ActorKey {
  return e.kind === "user.message" ? "user" : e.lane;
}

function clip(text: string): string {
  const t = text.replace(/\*\*/g, "").replace(/\s+/g, " ").trim();
  return t.length > QUOTE_MAX ? `${t.slice(0, QUOTE_MAX - 1)}…` : t;
}

function plural(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`;
}

interface Acc {
  tools: Map<string, number>;
  chose: Set<string>;
  model: string;
  found: number;
  searches: number;
}

/** Turns one event into a step (or merges it into an existing one). */
function addEvent(block: NarrativeBlock, acc: Acc, e: LogEvent, toolName: string | undefined): void {
  const upsert = (key: string, label: string, detail: string | null, quote = false) => {
    const found = block.steps.find((s) => s.key === key);
    if (found) {
      found.count += 1;
      found.detail = detail ?? found.detail;
    } else {
      block.steps.push({ key, label, detail, quote, count: 1 });
    }
  };
  const d = e.data;
  switch (e.kind) {
    case "user.message":
      upsert(`msg-${e.seq}`, "Message sent", typeof d.text === "string" ? clip(d.text) : null, true);
      return;
    case "agent.message":
      upsert("reply", "Replied", typeof d.text === "string" ? clip(d.text) : null, true);
      return;
    case "llm.call": {
      acc.model = String(d.model ?? "model").replace(/-\d{4}-\d{2}-\d{2}$/, "");
      const calls = Array.isArray(d.tool_calls) ? (d.tool_calls as { name: string }[]) : [];
      if (calls.length === 0) {
        upsert("wrote", "Wrote the reply", acc.model);
        return;
      }
      calls.forEach((c) => acc.chose.add(c.name));
      upsert("chose", "Chose tools", `${acc.model} chose ${[...acc.chose].join(", ")}`);
      block.steps.find((s) => s.key === "chose")!.count = 1;
      return;
    }
    case "tool.call": {
      const name = String(d.name ?? "tool");
      acc.tools.set(name, (acc.tools.get(name) ?? 0) + 1);
      const detail = [...acc.tools].map(([n, c]) => (c > 1 ? `${n} ×${c}` : n)).join(" · ");
      upsert("used", "Used tools", detail);
      block.steps.find((s) => s.key === "used")!.count = 1;
      return;
    }
    case "tool.result":
      resultStep(block, acc, e, toolName ?? "tool", upsert);
      return;
    default: {
      const tone = DETERMINISTIC.includes(e.kind) ? "check" : e.kind;
      upsert(`${tone}-${e.summary}`, e.summary, eventDetail(e));
    }
  }
}

type Upsert = (key: string, label: string, detail: string | null, quote?: boolean) => void;

function resultStep(block: NarrativeBlock, acc: Acc, e: LogEvent, name: string, upsert: Upsert): void {
  const r = (e.data.result ?? {}) as Record<string, unknown>;
  if (typeof r.error === "string") {
    const extra = typeof r.over_by === "string" ? ` (over by ${r.over_by}), so the agent re-picked` : "";
    upsert(`err-${name}-${e.seq}`, `${name} pushed back`, `${r.error.replace(/_/g, " ")}${extra}`);
    return;
  }
  if (Array.isArray(r.results)) {
    acc.searches += 1;
    acc.found += r.results.length;
    upsert("search", `Returned ${name} results`, `${plural(acc.found, "product")} found across ${plural(acc.searches, "search", "searches")}`);
    block.steps.find((s) => s.key === "search")!.count = 1;
    return;
  }
  if (Array.isArray(r.shown)) {
    const total = typeof r.total_of_shown === "string" ? ` · ${r.total_of_shown} total` : "";
    upsert("shown", "Showed you product cards", `${plural(r.shown.length, "product")}${total}`);
    return;
  }
  if (typeof r.opened === "string") {
    upsert("opened", "Opened a product page", r.opened);
    return;
  }
  if (r.cart && typeof r.cart === "object") {
    const c = r.cart as { lines?: { quantity: number }[]; total_minor?: number };
    const items = (c.lines ?? []).reduce((n, l) => n + l.quantity, 0);
    upsert("cart", "Updated the cart", `${plural(items, "item")} · ${formatRupees(c.total_minor)}`);
    return;
  }
  if (r.status === "awaiting_user_approval") {
    upsert("checkout", "Prepared the checkout", `Signed cart ${formatRupees(r.total_minor as number)}, waiting for your approval`);
    return;
  }
  upsert(`res-${name}`, `Returned ${name}`, null);
}

function toneOf(actor: ActorKey, events: LogEvent[]): BlockTone {
  if (events.some((e) => e.kind === "error")) return "error";
  if (actor === "user" || actor === "trusted_surface") return "human";
  if (actor === "shopping_agent") return "ai";
  if (events.some((e) => DETERMINISTIC.includes(e.kind))) return "verified";
  return "neutral";
}

interface Open {
  block: NarrativeBlock;
  acc: Acc;
  events: LogEvent[];
}

const BATCH_KINDS: readonly Kind[] = ["tool.call", "tool.result"];

function openBlock(actor: ActorKey, e: LogEvent): Open {
  const [title, subtitle]: [string, string] = ACTOR_TITLES[actor] ?? [LANE_LABELS[e.lane], ""];
  return {
    block: { id: `b${e.seq}`, actor, title, subtitle, tone: "neutral", startTs: e.ts, steps: [] },
    acc: { tools: new Map(), chose: new Set(), model: "", found: 0, searches: 0 },
    events: [],
  };
}

/** Builds the block list. Within one tool batch (between model calls), the
 *  agent's calls and the merchant's answers each collapse into one block, so
 *  parallel calls read as "agent asked, merchant answered". */
export function buildNarrative(events: readonly LogEvent[]): NarrativeBlock[] {
  const blocks: NarrativeBlock[] = [];
  const toolNames = new Map<string, string>();
  let current: Open | null = null;
  let batch = new Map<ActorKey, Open>();

  for (const e of events) {
    if (e.kind === "tool.call" && typeof e.data.id === "string") toolNames.set(e.data.id, String(e.data.name));
    const actor = actorOf(e);
    const inBatch = BATCH_KINDS.includes(e.kind);
    if (!inBatch) batch = new Map();

    let target: Open | null = inBatch ? (batch.get(actor) ?? null) : null;
    if (!target) {
      target = current && current.block.actor === actor ? current : openBlock(actor, e);
      if (target !== current) blocks.push(target.block);
    }
    if (inBatch) batch.set(actor, target);
    current = target;

    target.events.push(e);
    const id = typeof e.data.id === "string" ? e.data.id : "";
    addEvent(target.block, target.acc, e, toolNames.get(id));
    target.block.tone = toneOf(actor, target.events);
  }
  return blocks;
}
