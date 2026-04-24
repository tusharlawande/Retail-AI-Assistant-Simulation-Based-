from __future__ import annotations

import os
import re
from datetime import date
from typing import Any, Callable

from data_loader import get_orders, get_policy, get_products


ToolFunction = Callable[..., dict[str, Any]]


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "search_products",
        "description": "Search the product inventory using structured filters such as tags, budget, size, sale status, or vendor.",
        "parameters": {
            "type": "object",
            "properties": {
                "filters": {
                    "type": "object",
                    "description": "Product search filters.",
                }
            },
            "required": ["filters"],
        },
    },
    {
        "name": "get_product",
        "description": "Fetch one product by product_id.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_id": {"type": "string"},
            },
            "required": ["product_id"],
        },
    },
    {
        "name": "get_order",
        "description": "Fetch one order by order_id.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string"},
            },
            "required": ["order_id"],
        },
    },
    {
        "name": "evaluate_return",
        "description": "Apply the return policy to a specific order and explain the decision.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "string"},
            },
            "required": ["order_id"],
        },
    },
]


def normalize_product_id(product_id: str) -> str:
    value = product_id.strip().upper()
    digits = re.sub(r"\D", "", value)
    if digits:
        return f"P{int(digits):04d}"
    return value


def normalize_order_id(order_id: str) -> str:
    value = order_id.strip().upper()
    digits = re.sub(r"\D", "", value)
    if digits:
        return f"O{int(digits):04d}"
    return value


def _today() -> date:
    override = os.getenv("RETAIL_ASSISTANT_TODAY", "").strip()
    if override:
        return date.fromisoformat(override)
    return date.today()


def _serialize_product(product: dict[str, Any], requested_size: int | None = None) -> dict[str, Any]:
    sale_savings = max(product["compare_at_price"] - product["price"], 0.0)
    payload = {
        "product_id": product["product_id"],
        "title": product["title"],
        "vendor": product["vendor"],
        "price": product["price"],
        "compare_at_price": product["compare_at_price"],
        "sale_savings": sale_savings,
        "tags": product["tags"],
        "sizes_available": product["sizes_available"],
        "stock_per_size": product["stock_per_size"],
        "is_sale": product["is_sale"],
        "is_clearance": product["is_clearance"],
        "bestseller_score": product["bestseller_score"],
    }
    if requested_size is not None:
        payload["requested_size"] = requested_size
        payload["stock_for_requested_size"] = product["stock_per_size"].get(requested_size, 0)
    return payload


def search_products(filters: dict[str, Any]) -> dict[str, Any]:
    normalized_filters = dict(filters or {})
    tags = [str(tag).strip().lower() for tag in normalized_filters.get("tags", []) if str(tag).strip()]
    title_terms = [str(term).strip().lower() for term in normalized_filters.get("title_terms", []) if str(term).strip()]
    vendor = normalized_filters.get("vendor")
    size = normalized_filters.get("size")
    max_price = normalized_filters.get("max_price")
    min_price = normalized_filters.get("min_price")
    is_sale = normalized_filters.get("is_sale")
    is_clearance = normalized_filters.get("is_clearance")
    prefer_sale = bool(normalized_filters.get("prefer_sale", False))
    limit = int(normalized_filters.get("limit", 5))

    if size is not None:
        size = int(size)
    if max_price is not None:
        max_price = float(max_price)
    if min_price is not None:
        min_price = float(min_price)
    if is_sale is not None:
        is_sale = str(is_sale).strip().lower() in {"true", "1", "yes"}
    if is_clearance is not None:
        is_clearance = str(is_clearance).strip().lower() in {"true", "1", "yes"}
    if vendor:
        vendor = str(vendor).strip().lower()

    matches: list[dict[str, Any]] = []

    for product in get_products().values():
        searchable_text = f"{product['title']} {' '.join(product['tags'])}".lower()

        if vendor and product["vendor"].lower() != vendor:
            continue
        if tags and not all(tag in product["tags"] for tag in tags):
            continue
        if title_terms and not all(term in searchable_text for term in title_terms):
            continue
        if min_price is not None and product["price"] < min_price:
            continue
        if max_price is not None and product["price"] > max_price:
            continue
        if size is not None:
            if size not in product["sizes_available"]:
                continue
            if product["stock_per_size"].get(size, 0) <= 0:
                continue
        if is_sale is not None and product["is_sale"] != is_sale:
            continue
        if is_clearance is not None and product["is_clearance"] != is_clearance:
            continue

        item = _serialize_product(product, requested_size=size)
        item["matched_tags"] = [tag for tag in tags if tag in product["tags"]]
        matches.append(item)

    matches.sort(
        key=lambda item: (
            0 if prefer_sale and item["is_sale"] else 1,
            -item["bestseller_score"],
            item["price"],
            item["product_id"],
        )
    )

    return {
        "filters_used": {
            "tags": tags,
            "title_terms": title_terms,
            "vendor": normalized_filters.get("vendor"),
            "size": size,
            "min_price": min_price,
            "max_price": max_price,
            "is_sale": is_sale,
            "is_clearance": is_clearance,
            "prefer_sale": prefer_sale,
            "limit": limit,
        },
        "count": len(matches),
        "results": matches[:limit],
    }


def get_product(product_id: str) -> dict[str, Any]:
    normalized_id = normalize_product_id(product_id)
    product = get_products().get(normalized_id)
    if product is None:
        return {"error": f"Product {normalized_id} was not found in inventory."}
    return _serialize_product(product)


def get_order(order_id: str) -> dict[str, Any]:
    normalized_id = normalize_order_id(order_id)
    order = get_orders().get(normalized_id)
    if order is None:
        return {"error": f"Order {normalized_id} was not found."}

    product = get_products().get(order["product_id"])
    if product is None:
        return {"error": f"Order {normalized_id} references missing product {order['product_id']}."}

    return {
        "order_id": order["order_id"],
        "order_date": order["order_date"].isoformat(),
        "product_id": order["product_id"],
        "size": order["size"],
        "price_paid": order["price_paid"],
        "customer_id": order["customer_id"],
        "product": {
            "product_id": product["product_id"],
            "title": product["title"],
            "vendor": product["vendor"],
            "price": product["price"],
            "is_sale": product["is_sale"],
            "is_clearance": product["is_clearance"],
            "tags": product["tags"],
        },
    }


def evaluate_return(order_id: str) -> dict[str, Any]:
    normalized_id = normalize_order_id(order_id)
    order = get_orders().get(normalized_id)
    if order is None:
        return {"error": f"Order {normalized_id} was not found."}

    product = get_products().get(order["product_id"])
    if product is None:
        return {"error": f"Order {normalized_id} references missing product {order['product_id']}."}

    policy = get_policy()
    today = _today()
    days_since_order = (today - order["order_date"]).days
    vendor_rules = policy["vendor_exceptions"].get(product["vendor"], {})
    exchange_sizes = sorted(
        size for size, stock in product["stock_per_size"].items() if stock > 0 and size != order["size"]
    )

    applicable_window = policy["sale_window"] if product["is_sale"] else policy["normal_window"]
    window_source = "sale policy" if product["is_sale"] else "normal policy"
    if "return_window" in vendor_rules:
        applicable_window = int(vendor_rules["return_window"])
        window_source = f"{product['vendor']} vendor exception"

    policy_rules_applied: list[str] = []
    if product["is_clearance"] and policy["clearance_final"]:
        policy_rules_applied.append("Clearance items are final sale.")
        return {
            "order_id": normalized_id,
            "today": today.isoformat(),
            "order_date": order["order_date"].isoformat(),
            "days_since_order": days_since_order,
            "product_id": product["product_id"],
            "product_title": product["title"],
            "vendor": product["vendor"],
            "order_size": order["size"],
            "is_sale": product["is_sale"],
            "is_clearance": True,
            "applicable_window_days": 0,
            "window_source": "clearance policy",
            "return_allowed": False,
            "refund_type": None,
            "exchange_allowed": False,
            "exchange_options": [],
            "customer_pays_return_shipping": policy["customer_pays_return_shipping"],
            "policy_rules_applied": policy_rules_applied,
            "decision": "not_eligible",
            "reason": "This item is marked as clearance, and the policy says clearance items are final sale with no returns or exchanges.",
        }

    within_window = days_since_order <= applicable_window
    refund_type = "store_credit" if product["is_sale"] and policy["sale_credit_only"] else "full_refund"
    policy_rules_applied.append(
        f"Applicable return window: {applicable_window} days ({window_source})."
    )
    if product["is_sale"] and policy["sale_credit_only"]:
        policy_rules_applied.append("Sale items are store credit only.")

    if vendor_rules.get("exchange_only") or vendor_rules.get("no_refund"):
        policy_rules_applied.append(f"{product['vendor']} items are exchanges only, with no refunds.")
        exchange_allowed = bool(within_window and policy["exchange_allowed"] and exchange_sizes)
        if within_window:
            if exchange_allowed:
                reason = (
                    f"This is an {product['vendor']} item, so refunds are not allowed. "
                    f"It is still within the {applicable_window}-day window, and alternate sizes are in stock."
                )
                decision = "exchange_only"
            else:
                reason = (
                    f"This is an {product['vendor']} item, so refunds are not allowed. "
                    f"It is within the {applicable_window}-day window, but no alternate size is currently in stock for an exchange."
                )
                decision = "not_eligible"
        else:
            reason = (
                f"This is an {product['vendor']} item, and that vendor allows exchanges only within {applicable_window} days. "
                f"The order is {days_since_order} days old, so the exchange window has expired."
            )
            decision = "not_eligible"

        return {
            "order_id": normalized_id,
            "today": today.isoformat(),
            "order_date": order["order_date"].isoformat(),
            "days_since_order": days_since_order,
            "product_id": product["product_id"],
            "product_title": product["title"],
            "vendor": product["vendor"],
            "order_size": order["size"],
            "is_sale": product["is_sale"],
            "is_clearance": False,
            "applicable_window_days": applicable_window,
            "window_source": window_source,
            "return_allowed": False,
            "refund_type": None,
            "exchange_allowed": exchange_allowed,
            "exchange_options": exchange_sizes if exchange_allowed else exchange_sizes,
            "customer_pays_return_shipping": policy["customer_pays_return_shipping"],
            "policy_rules_applied": policy_rules_applied,
            "decision": decision,
            "reason": reason,
        }

    if within_window:
        reason = (
            f"The order is {days_since_order} days old, which is within the {applicable_window}-day return window."
        )
        decision = "return_allowed"
    else:
        reason = (
            f"The order is {days_since_order} days old, which is outside the {applicable_window}-day return window."
        )
        decision = "not_eligible"

    return {
        "order_id": normalized_id,
        "today": today.isoformat(),
        "order_date": order["order_date"].isoformat(),
        "days_since_order": days_since_order,
        "product_id": product["product_id"],
        "product_title": product["title"],
        "vendor": product["vendor"],
        "order_size": order["size"],
        "is_sale": product["is_sale"],
        "is_clearance": False,
        "applicable_window_days": applicable_window,
        "window_source": window_source,
        "return_allowed": within_window,
        "refund_type": refund_type,
        "exchange_allowed": bool(within_window and policy["exchange_allowed"] and exchange_sizes),
        "exchange_options": exchange_sizes,
        "customer_pays_return_shipping": policy["customer_pays_return_shipping"],
        "policy_rules_applied": policy_rules_applied,
        "decision": decision,
        "reason": reason,
    }


TOOL_FUNCTIONS: dict[str, ToolFunction] = {
    "search_products": search_products,
    "get_product": get_product,
    "get_order": get_order,
    "evaluate_return": evaluate_return,
}
