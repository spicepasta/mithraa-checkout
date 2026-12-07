"""Shopping-agent tools.

Each handler is (session, args, ctx) -> ToolOutcome with a new session.
None of these tools can move money: ``start_checkout`` only asks the
merchant to sign the cart and opens the Trusted Surface for the user.
``show_products`` is a UI tool: it puts product cards in the chat so the
agent can curate visually instead of writing long lists.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from typing import Any, Callable

from app.agent.session import Session
from app.cart import CartError
from app.catalog import CATEGORIES_SLUGS, COLLECTIONS, Product, Variant, _rupees, find_product, find_sellable, search
from app.llm import ToolSpec
from app.payments.flow import PaymentsContext, request_checkout
from app.payments.models import CheckoutError

Ctx = PaymentsContext | None
MAX_RESULTS = 8
MAX_SHOWCASE = 6


@dataclass(frozen=True)
class ToolOutcome:
    session: Session
    result: dict[str, Any]
    is_error: bool = False
    display: dict[str, Any] | None = None  # rendered in the chat by the UI

    @property
    def text(self) -> str:
        return json.dumps(self.result, ensure_ascii=False)


def _variant_view(v: Variant) -> dict[str, Any]:
    return {
        "sku": v.sku,
        "title": v.title,
        "options": dict(v.options),
        "price_minor": v.price_minor,
        "compare_at_minor": v.compare_at_minor,
        "available": v.available,
    }


def _policy_view(p: Product) -> dict[str, Any] | None:
    pol = p.policy
    if pol is None:
        return None
    return {
        "cod_available": pol.cod_available,
        "returnable": pol.returnable,
        "return_window_days": pol.return_window_days,
        "delivery_days": [pol.delivery_min_days, pol.delivery_max_days],
        "warranty_months": pol.warranty_months,
    }


def product_view(p: Product) -> dict[str, Any]:
    """Full Shopify-shaped product for the storefront."""
    return {
        "handle": p.handle,
        "sku": p.sku,
        "title": p.title,
        "vendor": p.vendor,
        "product_type": p.product_type,
        "product_type_label": p.category_label,
        "body": p.body,
        "tags": list(p.tags),
        "collections": list(p.collections),
        "options": [{"name": n, "values": list(vals)} for n, vals in p.options],
        "variants": [_variant_view(v) for v in p.variants],
        "price_minor": p.price_minor,
        "compare_at_minor": p.compare_at_minor,
        "badge": p.badge,
        "available": p.in_stock,
        "specs": [{"name": k, "value": v} for k, v in p.specs],
        "policy": _policy_view(p),
        "hsn_code": p.hsn_code,
        "gst_rate_pct": p.gst_rate_pct,
        "price_includes_tax": p.price_includes_tax,
    }


def agent_view(p: Product) -> dict[str, Any]:
    """Compact view for the model: the same field names, fewer tokens."""
    view: dict[str, Any] = {
        "sku": p.sku,
        "title": p.title,
        "vendor": p.vendor,
        "product_type": p.product_type,
        "price": p.price_display(),
        "description": p.body,
        "specs": dict(p.specs),
        "available": p.in_stock,
    }
    if p.compare_at_minor:
        view["compare_at"] = _rupees(p.compare_at_minor)
    if p.has_variants:
        view["variants"] = [{"sku": v.sku, "title": v.title, "price": _rupees(v.price_minor)}
                            for v in p.variants]
    pol = p.policy
    if pol is not None:
        view["policy"] = (
            f"COD {'yes' if pol.cod_available else 'no'}; "
            + (f"{pol.return_window_days}-day returns; " if pol.returnable else "non-returnable; ")
            + (f"delivery {pol.delivery_min_days}-{pol.delivery_max_days} days; " if pol.delivery_max_days else "instant delivery; ")
            + (f"{pol.warranty_months}-month warranty" if pol.warranty_months else "no warranty")
        )
    return view


def _search_catalog(s: Session, args: dict[str, Any], _ctx: Ctx) -> ToolOutcome:
    category = args.get("category") or None
    if category is not None and category not in CATEGORIES_SLUGS:
        return ToolOutcome(s, {"error": f"unknown category {category!r}",
                               "categories": list(CATEGORIES_SLUGS)}, True)
    collection = args.get("collection") or None
    if collection is not None and collection not in COLLECTIONS:
        return ToolOutcome(s, {"error": f"unknown collection {collection!r}",
                               "collections": list(COLLECTIONS)}, True)
    max_inr = args.get("max_price_inr")
    max_minor = int(max_inr * 100) if isinstance(max_inr, (int, float)) else None
    query = str(args.get("query", ""))

    def run(cat: str | None) -> tuple[Product, ...]:
        found = search(query, s.catalog, category=cat, max_price_minor=max_minor, limit=None)
        if collection:
            found = tuple(p for p in found if collection in p.collections)
        return found[:MAX_RESULTS]

    hits = run(category)
    note = None
    if not hits and category and query.strip():
        # A wrong category guess must not read as "out of stock".
        hits = run(None)
        if hits:
            note = f"No matches in category {category!r}; these match across all categories."
    result: dict[str, Any] = {"results": [agent_view(p) for p in hits]}
    if note:
        result["note"] = note
    if not hits:
        result["hint"] = ("No exact match. Try a broader query, a category, or "
                          "suggest the closest alternative from the catalogue.")
    return ToolOutcome(s, result)


def _show_products(s: Session, args: dict[str, Any], _ctx: Ctx) -> ToolOutcome:
    skus = [str(x) for x in (args.get("skus") or [])][:MAX_SHOWCASE]
    products = [p for sku in skus if (p := find_product(sku, s.catalog))]
    unknown = [sku for sku in skus if not find_product(sku, s.catalog)]
    if not products:
        return ToolOutcome(s, {"error": "none of those SKUs exist", "unknown": unknown}, True)
    total = sum(p.price_minor for p in products)
    budget = args.get("budget_inr")
    if isinstance(budget, (int, float)) and budget > 0 and total > budget * 100:
        # Deterministic guardrail: a bundle shown against a stated budget must
        # fit it. The model has to swap or drop items and try again.
        return ToolOutcome(s, {
            "error": "over_budget",
            "total_of_selection": _rupees(total),
            "budget": _rupees(int(budget * 100)),
            "over_by": _rupees(total - int(budget * 100)),
            "instruction": "Drop or swap items so the set fits the budget, then call show_products again.",
        }, True)
    heading = str(args.get("heading") or "Picked for you")[:80]
    raw_reasons = args.get("reasons") if isinstance(args.get("reasons"), dict) else {}
    reasons = {p.handle: str(raw_reasons.get(p.sku) or raw_reasons.get(p.handle) or "")[:90]
               for p in products}
    display = {"type": "products", "heading": heading,
               "products": [product_view(p) for p in products],
               "reasons": {k: v for k, v in reasons.items() if v},
               "total_minor": total}
    result: dict[str, Any] = {"shown": [p.sku for p in products],
                              "total_of_shown": _rupees(total)}
    if unknown:
        result["unknown"] = unknown
    return ToolOutcome(s, result, display=display)


def _show_product_details(s: Session, args: dict[str, Any], _ctx: Ctx) -> ToolOutcome:
    product = find_product(str(args.get("sku", "")), s.catalog)
    if product is None:
        return ToolOutcome(s, {"error": f"unknown sku {args.get('sku')!r}"}, True)
    display = {"type": "detail", "product": product_view(product)}
    return ToolOutcome(s, {"opened": product.sku, "details": agent_view(product)}, display=display)


def _view_cart(s: Session, _args: dict[str, Any], _ctx: Ctx) -> ToolOutcome:
    return ToolOutcome(s, {"cart": s.cart.to_dict()})


def _start_checkout(s: Session, _args: dict[str, Any], ctx: Ctx) -> ToolOutcome:
    if ctx is None:
        return ToolOutcome(s, {"error": "checkout unavailable"}, True)
    if not s.cart.lines:
        return ToolOutcome(s, {"error": "cart is empty"}, True)
    try:
        approval = request_checkout(ctx, s.id, s.cart)
    except CheckoutError as exc:
        return ToolOutcome(s, {"error": exc.reason}, True)
    return ToolOutcome(replace(s, approval=approval), {
        "status": "awaiting_user_approval",
        "checkout_id": approval.checkout.checkout_id,
        "total_minor": approval.checkout.total_minor,
        "note": "The merchant signed this cart. The user must approve it on the "
                "secure approval screen. You cannot approve or pay.",
    })


def _qty(args: dict[str, Any], default: int | None) -> int | None:
    raw = args.get("quantity", default)
    if raw is None:
        return None
    if not isinstance(raw, int) or isinstance(raw, bool):
        raise CartError("quantity must be an integer")
    return raw


def _add_to_cart(s: Session, args: dict[str, Any], _ctx: Ctx) -> ToolOutcome:
    item = find_sellable(str(args.get("sku", "")), s.catalog)
    if item is None:
        return ToolOutcome(s, {"error": f"unknown sku {args.get('sku')!r}"}, True)
    try:
        cart = s.cart.add(item, _qty(args, 1) or 1)
    except CartError as exc:
        return ToolOutcome(s, {"error": str(exc)}, True)
    return ToolOutcome(replace(s, cart=cart, approval=None), {"cart": cart.to_dict()})


def _remove_from_cart(s: Session, args: dict[str, Any], _ctx: Ctx) -> ToolOutcome:
    try:
        cart = s.cart.remove(str(args.get("sku", "")), _qty(args, None))
    except CartError as exc:
        return ToolOutcome(s, {"error": str(exc)}, True)
    return ToolOutcome(replace(s, cart=cart, approval=None), {"cart": cart.to_dict()})


_SKU = {"type": "string", "description": "Product or variant SKU from search_catalog."}
_QTY = {"type": "integer", "minimum": 1, "maximum": 10}
_NO_ARGS = {"type": "object", "properties": {}, "additionalProperties": False}

TOOL_SPECS: tuple[ToolSpec, ...] = (
    ToolSpec(
        "search_catalog",
        "Search the store. Ranked by relevance. Use several searches (or a "
        "category) to assemble bundles. Empty query + category lists that category.",
        {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Keywords or a need, e.g. 'noise cancelling travel'."},
                "category": {"type": "string", "enum": list(CATEGORIES_SLUGS)},
                "collection": {"type": "string", "enum": list(COLLECTIONS),
                               "description": "Optional curated collection."},
                "max_price_inr": {"type": "number", "description": "Optional budget cap per item, in rupees."},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        "show_products",
        "Display product cards in the chat and focus the store catalogue on them, in the order given. Use this whenever "
        "you recommend or compare products instead of listing them in text.",
        {
            "type": "object",
            "properties": {
                "skus": {"type": "array", "items": {"type": "string"}, "minItems": 1,
                         "maxItems": MAX_SHOWCASE},
                "heading": {"type": "string", "description": "Short title, e.g. 'Your desk setup'."},
                "budget_inr": {"type": "number", "description": "The shopper's total budget in rupees, if they gave one. The set is rejected if it exceeds it."},
                "reasons": {"type": "object", "additionalProperties": {"type": "string"},
                            "description": "Optional map of sku -> why it fits this shopper (max 10 words, in the shopper's language)."},
            },
            "required": ["skus", "heading"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        "show_product_details",
        "Open the full product page (variants, specs, delivery, COD, returns, "
        "warranty) for the shopper. Use when they ask about one product in detail.",
        {
            "type": "object",
            "properties": {"sku": _SKU},
            "required": ["sku"],
            "additionalProperties": False,
        },
    ),
    ToolSpec("view_cart", "Show the current cart and total.", _NO_ARGS),
    ToolSpec(
        "add_to_cart",
        "Add a product to the cart.",
        {
            "type": "object",
            "properties": {"sku": _SKU, "quantity": _QTY},
            "required": ["sku"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        "remove_from_cart",
        "Remove a product, or reduce its quantity if quantity is given.",
        {
            "type": "object",
            "properties": {"sku": _SKU, "quantity": _QTY},
            "required": ["sku"],
            "additionalProperties": False,
        },
    ),
    ToolSpec(
        "start_checkout",
        "Call when the user wants to check out or pay. The merchant signs the "
        "current cart and a secure approval screen opens for the user. It does "
        "not charge anything and you cannot approve it.",
        _NO_ARGS,
    ),
)

_HANDLERS: dict[str, Callable[[Session, dict[str, Any], Ctx], ToolOutcome]] = {
    "search_catalog": _search_catalog,
    "show_products": _show_products,
    "show_product_details": _show_product_details,
    "view_cart": _view_cart,
    "add_to_cart": _add_to_cart,
    "remove_from_cart": _remove_from_cart,
    "start_checkout": _start_checkout,
}


def execute_tool(
    name: str, args: dict[str, Any], session: Session, ctx: Ctx = None
) -> ToolOutcome:
    handler = _HANDLERS.get(name)
    if handler is None:
        return ToolOutcome(session, {"error": f"unknown tool {name!r}"}, True)
    try:
        return handler(session, args, ctx)
    except (CartError, ValueError, TypeError) as exc:
        return ToolOutcome(session, {"error": f"invalid arguments: {exc}"}, True)
