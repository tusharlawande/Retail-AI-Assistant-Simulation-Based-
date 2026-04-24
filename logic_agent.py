from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from data_loader import get_known_tags, get_known_vendors
from tools import TOOL_FUNCTIONS, normalize_order_id, normalize_product_id


PRODUCT_HINT_WORDS = {
    "dress",
    "dresses",
    "gown",
    "gowns",
    "shop",
    "shopping",
    "recommend",
    "recommendation",
    "find",
    "show",
}

RETURN_HINT_WORDS = {
    "return",
    "refund",
    "exchange",
    "fit",
    "doesn't fit",
    "does not fit",
    "order",
}

SALE_HARD_PATTERNS = (
    "must be on sale",
    "sale items only",
    "only sale items",
    "only show sale items",
    "clearance only",
)

SALE_SOFT_PATTERNS = (
    "prefer something on sale",
    "prefer it on sale",
    "prefer on sale",
    "prefer sale",
    "ideally on sale",
    "would love something on sale",
)


@dataclass
class ToolCallRecord:
    name: str
    arguments: dict[str, Any]
    result: dict[str, Any]


@dataclass
class AgentResponse:
    intent: str
    message: str
    tool_calls: list[ToolCallRecord] = field(default_factory=list)

    def tool_calls_as_dicts(self) -> list[dict[str, Any]]:
        return [asdict(call) for call in self.tool_calls]


class RetailAssistantAgent:
    def __init__(self) -> None:
        self.history: list[dict[str, Any]] = []
        self.last_response: AgentResponse | None = None
        self.known_tags = get_known_tags()
        self.known_vendors = get_known_vendors()

    def respond(self, query: str) -> AgentResponse:
        tool_calls: list[ToolCallRecord] = []
        normalized_query = query.strip()
        lowered = normalized_query.lower()
        intent = self._classify_intent(normalized_query)

        if intent == "support":
            response = self._handle_support(normalized_query, lowered, tool_calls)
        elif intent == "product_lookup":
            response = self._handle_product_lookup(normalized_query, tool_calls)
        elif intent == "shopping":
            response = self._handle_shopping(normalized_query, lowered, tool_calls)
        else:
            response = AgentResponse(
                intent="fallback",
                message=(
                    "I can help with grounded product recommendations, product lookups, and return decisions. "
                    "Try a shopping request or share an order ID like O0005."
                ),
                tool_calls=tool_calls,
            )

        self.last_response = response
        self.history.append({"query": query, "intent": response.intent, "message": response.message})
        return response

    def handle_query(self, query: str) -> str:
        return self.respond(query).message

    def _handle_shopping(
        self,
        query: str,
        lowered: str,
        tool_calls: list[ToolCallRecord],
    ) -> AgentResponse:
        filters = self._extract_search_filters(lowered)
        search_result = self._invoke_tool("search_products", tool_calls, filters=filters)
        matches = search_result.get("results", [])

        if not matches:
            constraints = self._summarize_constraints(filters)
            message = (
                "I could not find an exact inventory match for those constraints. "
                f"I checked {constraints}. If you want, I can help relax one of them."
            )
            return AgentResponse(intent="shopping", message=message, tool_calls=tool_calls)

        top_ids = [item["product_id"] for item in matches[:3]]
        detailed_matches = [
            self._invoke_tool("get_product", tool_calls, product_id=product_id)
            for product_id in top_ids
        ]

        top_match = detailed_matches[0]
        response_lines = [
            f"My top recommendation is {top_match['title']} ({top_match['product_id']}).",
            self._build_primary_recommendation_reason(top_match, filters, search_result["count"]),
        ]

        if len(detailed_matches) > 1:
            response_lines.append("Other grounded options:")
            for option in detailed_matches[1:3]:
                response_lines.append(self._format_option_line(option, filters))

        return AgentResponse(
            intent="shopping",
            message="\n".join(response_lines),
            tool_calls=tool_calls,
        )

    def _handle_support(
        self,
        query: str,
        lowered: str,
        tool_calls: list[ToolCallRecord],
    ) -> AgentResponse:
        order_id = self._extract_order_id(query)
        if not order_id:
            return AgentResponse(
                intent="support",
                message="I can check that, but I need a valid order ID like O0005 before I can use the order tools.",
                tool_calls=tool_calls,
            )

        order_result = self._invoke_tool("get_order", tool_calls, order_id=order_id)
        if "error" in order_result:
            return AgentResponse(
                intent="support",
                message=f"I could not verify that request because {order_result['error']}",
                tool_calls=tool_calls,
            )

        wants_return_decision = any(word in lowered for word in RETURN_HINT_WORDS)
        if not wants_return_decision:
            product = order_result["product"]
            message = (
                f"Order {order_result['order_id']} was placed on {order_result['order_date']} for "
                f"{product['title']} ({product['product_id']}) in size {order_result['size']}. "
                f"The customer paid ${order_result['price_paid']:.2f}."
            )
            return AgentResponse(intent="support", message=message, tool_calls=tool_calls)

        decision = self._invoke_tool("evaluate_return", tool_calls, order_id=order_id)
        if "error" in decision:
            return AgentResponse(
                intent="support",
                message=f"I could not complete the return check because {decision['error']}",
                tool_calls=tool_calls,
            )

        return AgentResponse(
            intent="support",
            message=self._format_return_response(decision),
            tool_calls=tool_calls,
        )

    def _handle_product_lookup(
        self,
        query: str,
        tool_calls: list[ToolCallRecord],
    ) -> AgentResponse:
        product_id = self._extract_product_id(query)
        if not product_id:
            return AgentResponse(
                intent="product_lookup",
                message="I need a product ID like P0001 to look up a specific item.",
                tool_calls=tool_calls,
            )

        product = self._invoke_tool("get_product", tool_calls, product_id=product_id)
        if "error" in product:
            return AgentResponse(
                intent="product_lookup",
                message=f"I could not look up that item because {product['error']}",
                tool_calls=tool_calls,
            )

        tags = ", ".join(product["tags"])
        message = (
            f"{product['title']} ({product['product_id']}) is from {product['vendor']} and costs ${product['price']:.2f}. "
            f"Tags: {tags}. Sizes available: {', '.join(str(size) for size in product['sizes_available'])}. "
            f"Sale status: {'on sale' if product['is_sale'] else 'regular price'}."
        )
        return AgentResponse(intent="product_lookup", message=message, tool_calls=tool_calls)

    def _classify_intent(self, query: str) -> str:
        lowered = query.lower()
        if self._extract_order_id(query) or any(word in lowered for word in RETURN_HINT_WORDS):
            return "support"
        if self._extract_product_id(query):
            return "product_lookup"
        if any(word in lowered for word in PRODUCT_HINT_WORDS):
            return "shopping"
        if any(tag in lowered for tag in self.known_tags):
            return "shopping"
        if any(vendor.lower() in lowered for vendor in self.known_vendors):
            return "shopping"
        return "fallback"

    def _extract_search_filters(self, lowered: str) -> dict[str, Any]:
        filters: dict[str, Any] = {"limit": 5}

        tags = [tag for tag in self.known_tags if re.search(rf"\b{re.escape(tag)}\b", lowered)]
        if tags:
            filters["tags"] = tags

        vendor = next((vendor for vendor in self.known_vendors if vendor.lower() in lowered), None)
        if vendor:
            filters["vendor"] = vendor

        size_match = re.search(r"\bsize\s*(\d{1,2})\b", lowered)
        if size_match:
            filters["size"] = int(size_match.group(1))

        max_price_patterns = (
            r"(?:under|below|less than|up to|max(?:imum)?(?: price)? of?)\s*\$?(\d+(?:\.\d+)?)",
            r"\$(\d+(?:\.\d+)?)",
        )
        for pattern in max_price_patterns:
            match = re.search(pattern, lowered)
            if match:
                filters["max_price"] = float(match.group(1))
                break

        if "clearance" in lowered:
            filters["is_clearance"] = True

        hard_sale = "sale" in lowered and any(pattern in lowered for pattern in SALE_HARD_PATTERNS)
        soft_sale = "sale" in lowered and (
            any(pattern in lowered for pattern in SALE_SOFT_PATTERNS)
            or "prefer" in lowered
            or "ideally" in lowered
        )

        if hard_sale:
            filters["is_sale"] = True
        elif soft_sale:
            filters["prefer_sale"] = True

        return filters

    def _extract_order_id(self, text: str) -> str | None:
        direct_match = re.search(r"\bO\s*0*(\d{1,4})\b", text, flags=re.IGNORECASE)
        if direct_match:
            return normalize_order_id(direct_match.group(0))

        contextual_match = re.search(r"\border\s*#?\s*([A-Z]?\d{1,4})\b", text, flags=re.IGNORECASE)
        if contextual_match:
            return normalize_order_id(contextual_match.group(1))

        return None

    def _extract_product_id(self, text: str) -> str | None:
        direct_match = re.search(r"\bP\s*0*(\d{1,4})\b", text, flags=re.IGNORECASE)
        if direct_match:
            return normalize_product_id(direct_match.group(0))

        contextual_match = re.search(r"\bproduct\s*#?\s*([A-Z]?\d{1,4})\b", text, flags=re.IGNORECASE)
        if contextual_match:
            return normalize_product_id(contextual_match.group(1))

        return None

    def _build_primary_recommendation_reason(
        self,
        product: dict[str, Any],
        filters: dict[str, Any],
        result_count: int,
    ) -> str:
        reasons: list[str] = []
        if filters.get("tags"):
            reasons.append(f"it matches the requested tags: {', '.join(filters['tags'])}")
        if filters.get("size") is not None:
            stock = product["stock_per_size"].get(filters["size"], 0)
            reasons.append(f"size {filters['size']} is in stock with {stock} units available")
        if filters.get("max_price") is not None:
            reasons.append(f"its price is ${product['price']:.2f}, within the ${filters['max_price']:.0f} budget")
        if filters.get("vendor"):
            reasons.append(f"it is from {product['vendor']}")
        if product["is_sale"]:
            reasons.append(
                f"it is on sale at ${product['price']:.2f} instead of ${product['compare_at_price']:.2f}"
            )
        else:
            reasons.append("it is not on sale, but it still met the hard constraints")
        reasons.append(f"its bestseller score is {product['bestseller_score']}")

        reason_text = "; ".join(reasons)
        return (
            f"I found {result_count} exact match{'es' if result_count != 1 else ''}. "
            f"I ranked this one first because {reason_text}."
        )

    def _format_option_line(self, product: dict[str, Any], filters: dict[str, Any]) -> str:
        size = filters.get("size")
        stock_text = ""
        if size is not None:
            stock_text = f", stock in size {size}: {product['stock_per_size'].get(size, 0)}"
        sale_text = "on sale" if product["is_sale"] else "regular price"
        return (
            f"- {product['title']} ({product['product_id']}): ${product['price']:.2f}, {sale_text}, "
            f"bestseller score {product['bestseller_score']}{stock_text}"
        )

    def _format_return_response(self, decision: dict[str, Any]) -> str:
        intro = "Yes, this order can be returned." if decision["return_allowed"] else "No, this order cannot be returned."
        if decision["window_source"] == "clearance policy":
            policy_line = (
                f"The item is {decision['product_title']} ({decision['product_id']}) from {decision['vendor']}. "
                "It is governed by the clearance final-sale rule."
            )
        else:
            policy_line = (
                f"The item is {decision['product_title']} ({decision['product_id']}) from {decision['vendor']}. "
                f"Applied policy window: {decision['applicable_window_days']} days ({decision['window_source']})."
            )
        lines = [
            intro,
            (
                f"Order {decision['order_id']} was placed on {decision['order_date']}. "
                f"As of {decision['today']}, it is {decision['days_since_order']} days old."
            ),
            policy_line,
            decision["reason"],
        ]

        if decision["return_allowed"] and decision["refund_type"]:
            refund_label = decision["refund_type"].replace("_", " ")
            lines.append(f"Approved outcome: {refund_label}.")

        if decision["decision"] == "exchange_only":
            if decision["exchange_options"]:
                sizes = ", ".join(str(size) for size in decision["exchange_options"])
                lines.append(f"Refunds are not allowed for this item, but exchange sizes currently in stock are: {sizes}.")
            else:
                lines.append("Refunds are not allowed for this item, and there are no alternate sizes in stock right now.")

        if not decision["return_allowed"] and decision["exchange_allowed"] and decision["exchange_options"]:
            sizes = ", ".join(str(size) for size in decision["exchange_options"])
            lines.append(f"An exchange is still possible in these sizes: {sizes}.")

        if decision["customer_pays_return_shipping"]:
            lines.append("The policy also says the customer pays return shipping unless the item is defective.")

        return "\n".join(lines)

    def _summarize_constraints(self, filters: dict[str, Any]) -> str:
        parts: list[str] = []
        if filters.get("tags"):
            parts.append(f"tags {filters['tags']}")
        if filters.get("vendor"):
            parts.append(f"vendor {filters['vendor']}")
        if filters.get("size") is not None:
            parts.append(f"size {filters['size']}")
        if filters.get("max_price") is not None:
            parts.append(f"max price ${filters['max_price']:.0f}")
        if filters.get("is_sale"):
            parts.append("sale only")
        if filters.get("is_clearance"):
            parts.append("clearance only")
        if not parts:
            return "the available inventory"
        return ", ".join(parts)

    def _invoke_tool(
        self,
        name: str,
        tool_calls: list[ToolCallRecord],
        **arguments: Any,
    ) -> dict[str, Any]:
        result = TOOL_FUNCTIONS[name](**arguments)
        tool_calls.append(ToolCallRecord(name=name, arguments=arguments, result=result))
        return result

    def last_trace_json(self) -> str:
        if self.last_response is None:
            return "[]"
        return json.dumps(self.last_response.tool_calls_as_dicts(), indent=2)


agent_engine = RetailAssistantAgent()
