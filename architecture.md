# Retail AI Assistant Architecture

## Overview
This project implements one grounded retail agent that handles two business roles in a single system:

1. Personal Shopper: recommends products that satisfy customer constraints.
2. Customer Support Assistant: evaluates return and exchange requests from order and policy data.

The system is intentionally built around the supplied files only:

- `data/product_inventory.csv`
- `data/orders.csv`
- `data/policy.txt`

There is no external store integration and no dependency on a remote commerce API. That design choice keeps the project aligned with the assignment and makes every answer traceable back to local data.

## Why The Agent Is Structured This Way
The assignment asks for a single intelligent agent that can recommend products, reason about returns, choose tools dynamically, and avoid hallucination. To meet those goals, the implementation is separated into three layers with clear responsibilities.

### 1. Data Layer
`data_loader.py` is responsible for reading and normalizing the CSV and text inputs once, then exposing them through in-memory lookups.

This layer handles:

- parsing tags into lowercase lists
- converting sizes and stock maps into integers
- converting order dates into `date` objects
- extracting policy rules from `policy.txt` into a structured policy dictionary

This structure matters because it removes ambiguity before the agent begins reasoning. The planner and tools never work with raw CSV strings; they work with typed, normalized records.

### 2. Tool Layer
`tools.py` exposes the exact four structured tools required by the assignment:

- `search_products(filters)`
- `get_product(product_id)`
- `get_order(order_id)`
- `evaluate_return(order_id)`

These tools are the system's source of truth.

The recommendation tool supports the business logic the assignment cares about:

- filter by tag-based style constraints
- filter by vendor
- filter by price
- verify size availability
- verify positive stock for the requested size
- prioritize sale items when the user prefers sale
- rank valid results using `bestseller_score`

The support tools separate retrieval from reasoning:

- `get_order` retrieves the order and linked product facts
- `evaluate_return` applies the return policy in Python using deterministic rules

This makes the support flow especially reliable because the final answer is based on order date, sale status, clearance status, vendor exceptions, and exchange stock, not on guesswork.

### 3. Agent Layer
`logic_agent.py` acts as the planner. Its job is not to contain store facts, but to decide which tool sequence is needed for the user's request and then compose a final grounded response.

The agent supports three main paths:

- Shopping path: parse constraints, call `search_products`, then call `get_product` for the top matches before writing the recommendation.
- Support path: extract the order ID, call `get_order`, and if the request is about a return or fit issue, call `evaluate_return`.
- Product lookup path: extract the product ID and call `get_product`.

This structure was chosen because it keeps the responsibilities clean:

- data loading handles normalization
- tools handle retrieval and rule execution
- the agent handles intent detection and response composition

That separation also makes the system easier to explain during the demo and easier to test in isolation.

## How Hallucination Is Minimized
Hallucination prevention is built into the architecture, not added as an afterthought.

### Tool-Grounded Facts
The assistant does not invent prices, stock counts, dates, vendors, or return decisions. Those facts only come from tool outputs. For example:

- product recommendations use inventory returned by `search_products` and `get_product`
- support answers use records returned by `get_order`
- eligibility decisions come from `evaluate_return`

### Explicit Refusal Paths
If an order ID is missing, `get_order` returns an error and the agent relays that result directly. If a product does not exist, `get_product` does the same. This satisfies the assignment requirement to refuse instead of guessing.

### Deterministic Policy Reasoning
Return logic is implemented in code rather than open-ended text generation. `evaluate_return` applies the parsed policy in a fixed order:

1. clearance items are rejected as final sale
2. vendor exceptions are applied
3. sale-item rules are applied
4. normal return windows are used as the fallback

Because the logic is deterministic, the same order always produces the same eligibility decision under the same evaluation date.

### Date Grounding
Support responses explicitly mention the real order date and the number of elapsed days. This is important because user phrasing may be vague or incorrect, such as saying "last week" when the CSV shows an older purchase. The assistant stays faithful to the data rather than the user's assumption.

## How Tools Are Selected
Tool selection is explicit and local.

For shopping requests, the agent first extracts structured constraints from the prompt, such as tags, size, vendor, max price, and sale preference. It then calls `search_products(filters)`. If results exist, it calls `get_product(product_id)` for the top matches so the final recommendation is justified using exact item details.

For support requests, the agent first extracts the order ID and calls `get_order(order_id)`. If the order does not exist, the flow stops immediately with a refusal. If the query is a return or exchange question, the agent then calls `evaluate_return(order_id)` and explains the decision using the policy result.

For direct product lookups, the agent extracts the product ID and calls `get_product(product_id)`.

This design keeps reasoning separate from data access. The planner decides which tool should run next, while the tools provide the facts used in the final answer.

## Deliverables Alignment
The assignment requires working code, a CLI, and an architecture document. The CLI entry point is `agent.py`, which also prints a visible tool trace so the evaluator can see that the assistant is using the structured tools rather than returning hardcoded answers.

An optional localhost server is also included in `server.py`, but the assignment is fully satisfied by the CLI flow.
