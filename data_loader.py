from __future__ import annotations

import ast
import csv
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from config import INVENTORY_CSV, ORDERS_CSV, POLICY_TXT


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in {"true", "1", "yes"}


def _parse_tags(raw: str) -> list[str]:
    return [tag.strip().lower() for tag in raw.split(",") if tag.strip()]


def _parse_sizes(raw: str) -> list[int]:
    return [int(size.strip()) for size in raw.split("|") if size.strip()]


def _parse_stock(raw: str) -> dict[int, int]:
    parsed = ast.literal_eval(raw)
    return {int(size): int(stock) for size, stock in parsed.items()}


def load_products() -> dict[str, dict[str, Any]]:
    products: dict[str, dict[str, Any]] = {}
    path = Path(INVENTORY_CSV)
    if not path.exists():
        raise FileNotFoundError(f"Inventory CSV not found: {path}")

    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            product_id = row["product_id"].strip().upper()
            if not product_id:
                continue

            products[product_id] = {
                "product_id": product_id,
                "title": row["title"].strip(),
                "vendor": row["vendor"].strip(),
                "price": float(row["price"]),
                "compare_at_price": float(row["compare_at_price"]),
                "tags": _parse_tags(row["tags"]),
                "sizes_available": _parse_sizes(row["sizes_available"]),
                "stock_per_size": _parse_stock(row["stock_per_size"]),
                "is_sale": _parse_bool(row["is_sale"]),
                "is_clearance": _parse_bool(row["is_clearance"]),
                "bestseller_score": int(row["bestseller_score"]),
            }

    return products


def load_orders() -> dict[str, dict[str, Any]]:
    orders: dict[str, dict[str, Any]] = {}
    path = Path(ORDERS_CSV)
    if not path.exists():
        raise FileNotFoundError(f"Orders CSV not found: {path}")

    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            order_id = row["order_id"].strip().upper()
            if not order_id:
                continue

            orders[order_id] = {
                "order_id": order_id,
                "order_date": datetime.strptime(row["order_date"].strip(), "%Y-%m-%d").date(),
                "product_id": row["product_id"].strip().upper(),
                "size": int(row["size"]),
                "price_paid": float(row["price_paid"]),
                "customer_id": row["customer_id"].strip(),
            }

    return orders


def _collect_policy_sections(raw: str) -> dict[str, list[str]]:
    sections: dict[str, list[str]] = {}
    current_heading: str | None = None

    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.endswith(":"):
            current_heading = line[:-1].strip()
            sections[current_heading] = []
            continue
        if current_heading is not None:
            sections[current_heading].append(line)

    return sections


def _extract_first_number(text: str, default: int | None = None) -> int | None:
    match = re.search(r"(\d+)", text)
    if not match:
        return default
    return int(match.group(1))


def load_policy() -> dict[str, Any]:
    path = Path(POLICY_TXT)
    if not path.exists():
        raise FileNotFoundError(f"Policy file not found: {path}")

    raw = path.read_text(encoding="utf-8").strip()
    sections = _collect_policy_sections(raw)

    normal_text = " ".join(sections.get("Normal Items", []))
    sale_text = " ".join(sections.get("Sale Items", []))
    clearance_text = " ".join(sections.get("Clearance Items", []))
    exchange_text = " ".join(sections.get("Exchange Rules", []))

    vendor_exceptions: dict[str, dict[str, Any]] = {}
    for line in sections.get("Vendor Exceptions", []):
        if ":" not in line:
            continue
        vendor_name, rule_text = [part.strip() for part in line.split(":", 1)]
        lowered = rule_text.lower()
        vendor_rules: dict[str, Any] = {}
        window = _extract_first_number(rule_text)
        if window is not None:
            vendor_rules["return_window"] = window
        if "exchange" in lowered and "only" in lowered:
            vendor_rules["exchange_only"] = True
        if "no refund" in lowered or "no refunds" in lowered:
            vendor_rules["no_refund"] = True
        vendor_exceptions[vendor_name] = vendor_rules

    return {
        "normal_window": _extract_first_number(normal_text, default=14),
        "sale_window": _extract_first_number(sale_text, default=7),
        "sale_credit_only": "store credit" in sale_text.lower(),
        "clearance_final": "final sale" in clearance_text.lower(),
        "vendor_exceptions": vendor_exceptions,
        "exchange_allowed": "exchange" in exchange_text.lower(),
        "customer_pays_return_shipping": "customer pays return shipping" in exchange_text.lower(),
        "raw": raw,
    }


_PRODUCTS: dict[str, dict[str, Any]] | None = None
_ORDERS: dict[str, dict[str, Any]] | None = None
_POLICY: dict[str, Any] | None = None


def get_products() -> dict[str, dict[str, Any]]:
    global _PRODUCTS
    if _PRODUCTS is None:
        _PRODUCTS = load_products()
    return _PRODUCTS


def get_orders() -> dict[str, dict[str, Any]]:
    global _ORDERS
    if _ORDERS is None:
        _ORDERS = load_orders()
    return _ORDERS


def get_policy() -> dict[str, Any]:
    global _POLICY
    if _POLICY is None:
        _POLICY = load_policy()
    return _POLICY


def get_known_tags() -> list[str]:
    return sorted({tag for product in get_products().values() for tag in product["tags"]})


def get_known_vendors() -> list[str]:
    return sorted({product["vendor"] for product in get_products().values()})
