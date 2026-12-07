"""Shopify-shaped catalogue, India policy fields, store config."""

from __future__ import annotations

from app.agent.session import new_session
from app.agent.tools import agent_view, execute_tool, product_view
from app.catalog import COD_LIMIT_MINOR, find_product, find_sellable, get_catalog
from app.cart import Cart
from app.store_config import load_store

CATALOG = get_catalog()


def test_every_product_has_shopify_core_fields():
    for p in CATALOG:
        view = product_view(p)
        for key in ("handle", "title", "vendor", "product_type", "variants", "tags", "policy"):
            assert key in view, (p.handle, key)
        assert view["variants"] and view["price_includes_tax"] is True


def test_variants_resolve_to_their_own_price_and_name():
    base = find_sellable("laptop-air14", CATALOG)
    big = find_sellable("laptop-air14-32", CATALOG)
    assert base and big and big.price_minor > base.price_minor
    assert "32 GB / 1 TB" in big.name
    assert find_product("laptop-air14-32", CATALOG).handle == "laptop-air14"
    cart = Cart().add(base).add(big)
    assert {l.sku for l in cart.lines} == {"laptop-air14", "laptop-air14-32"}


def test_india_policy_rules():
    laptop = find_product("laptop-air14", CATALOG)
    assert laptop.price_minor > COD_LIMIT_MINOR and laptop.policy.cod_available is False
    hub = find_product("usbc-hub-7in1", CATALOG)
    assert hub.policy.cod_available and hub.policy.returnable
    gift = find_product("gift-card-500", CATALOG)
    assert not gift.policy.returnable and not gift.policy.cod_available


def test_agent_view_is_compact_and_carries_policy_and_variants():
    view = agent_view(find_product("nc-headphones-x1", CATALOG))
    assert "COD yes" in view["policy"] and len(view["variants"]) == 2
    assert "hsn_code" not in view


def test_show_product_details_and_reasons():
    s = new_session()
    out = execute_tool("show_product_details", {"sku": "earbuds-lite-white"}, s)
    assert out.display["type"] == "detail" and out.display["product"]["handle"] == "earbuds-lite"
    shown = execute_tool("show_products", {"skus": ["mouse-glide"], "heading": "x",
                                           "reasons": {"mouse-glide": "Quiet clicks"}}, s)
    assert shown.display["reasons"] == {"mouse-glide": "Quiet clicks"}


def test_collection_filter():
    s = new_session()
    out = execute_tool("search_catalog", {"query": "", "collection": "deals"}, s)
    assert out.result["results"] and all("compare_at" in r for r in out.result["results"])


def test_store_config_public_hides_playbook():
    cfg = load_store()
    assert cfg.associate.name == "Lumi"
    assert "playbook" not in cfg.public() and "theme" in cfg.public()


def test_wrong_category_guess_falls_back_to_all_categories():
    s = new_session()
    out = execute_tool("search_catalog", {"query": "Glide Wireless Mouse", "category": "computing"}, s)
    assert out.result["results"][0]["sku"] == "mouse-glide" and "note" in out.result
