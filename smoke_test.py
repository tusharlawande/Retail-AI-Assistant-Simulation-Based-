from __future__ import annotations

import unittest

from logic_agent import agent_engine
from tools import evaluate_return, get_order, get_product, search_products


class RetailAssistantSmokeTest(unittest.TestCase):
    def test_required_tools_exist(self):
        self.assertIn("results", search_products({"tags": ["modest"], "limit": 1}))
        self.assertIn("product_id", get_product("P0003"))
        self.assertIn("order_id", get_order("O0005"))
        self.assertIn("decision", evaluate_return("O0005"))

    def test_shopping_scenario(self):
        response = agent_engine.respond(
            "I need a modest evening gown under $300 in size 8. I prefer something on sale."
        )
        self.assertIn("P0069", response.message)
        self.assertEqual(response.tool_calls[0].name, "search_products")

    def test_invalid_order(self):
        response = agent_engine.respond("Can I return order 1043?")
        self.assertIn("O1043", response.message)
        self.assertEqual(response.tool_calls[0].name, "get_order")


if __name__ == "__main__":
    unittest.main()
