import type { Approval, Cart, Category, Display, OrderSummary, Product, StoreConfig } from "./types";
import type { TestId } from "./demoTests";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    });
  } catch {
    throw new ApiError("Backend unreachable. Is uvicorn running on :8000?", 0);
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = typeof body?.detail === "string" ? body.detail : res.statusText;
    throw new ApiError(detail, res.status);
  }
  return (await res.json()) as T;
}

export function fetchStore(): Promise<StoreConfig> {
  return request("/api/store");
}

export function fetchCatalog(): Promise<{
  merchant: string;
  categories: Category[];
  products: Product[];
}> {
  return request("/api/catalog");
}

export function createSession(
  tests: readonly TestId[],
): Promise<{ session_id: string; cart: Cart; tests: TestId[] }> {
  return request("/api/sessions", { method: "POST", body: JSON.stringify({ tests }) });
}

export function sendChat(
  sessionId: string,
  message: string,
): Promise<{
  reply: string;
  stopped_reason: string;
  cart: Cart;
  approval: Approval | null;
  displays: Display[];
}> {
  return request("/api/chat", {
    method: "POST",
    body: JSON.stringify({ session_id: sessionId, message }),
  });
}

export function addItems(sessionId: string, skus: string[]): Promise<{ cart: Cart; added: string[] }> {
  return request(`/api/sessions/${encodeURIComponent(sessionId)}/cart`, {
    method: "POST",
    body: JSON.stringify({ skus }),
  });
}

export function removeItem(
  sessionId: string,
  sku: string,
  quantity?: number,
): Promise<{ cart: Cart; removed: string; quantity: number }> {
  return request(`/api/sessions/${encodeURIComponent(sessionId)}/cart/remove`, {
    method: "POST",
    body: JSON.stringify(quantity ? { sku, quantity } : { sku }),
  });
}

export function approveCheckout(
  sessionId: string,
  approvalId: string,
  instrumentId: string,
): Promise<{ order: OrderSummary; cart: Cart }> {
  return request(`/api/sessions/${encodeURIComponent(sessionId)}/approve`, {
    method: "POST",
    body: JSON.stringify({ approval_id: approvalId, instrument_id: instrumentId }),
  });
}

export function declineCheckout(sessionId: string): Promise<{ declined: boolean }> {
  return request(`/api/sessions/${encodeURIComponent(sessionId)}/decline`, { method: "POST" });
}
