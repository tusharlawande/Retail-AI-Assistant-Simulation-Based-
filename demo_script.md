# Retail AI Assistant Demo Script

Use this script for the required screen recording. The goal is to show your face, explain the code briefly, and then demonstrate the agent executing grounded tool-based flows.

## Recording Setup

Keep your face visible throughout the video.

Open these files before recording:

- `architecture.md`
- `logic_agent.py`
- `tools.py`
- `data_loader.py`

Use the CLI for the main demo:

```powershell
$env:RETAIL_ASSISTANT_TODAY='2026-04-24'
python agent.py
```

The date override keeps the support outputs stable for the recording.

## Suggested Recording Flow

### 1. Introduction
Suggested narration:

"This project is a Retail AI Assistant built for a simulation-based assignment. It supports two roles in one grounded agent: a personal shopper that recommends products from inventory, and a customer support assistant that reasons about returns using order data and policy rules."

### 2. Brief Code Walkthrough
Show these points on screen:

- `data_loader.py` parses the inventory, orders, and policy text into structured Python objects.
- `tools.py` implements the four required tools: `search_products`, `get_product`, `get_order`, and `evaluate_return`.
- `logic_agent.py` is the planner that decides which tools to call based on the user request.
- `agent.py` is the CLI entry point and prints the tool trace for each answer.

Suggested narration:

"I structured the project so that data loading, tool execution, and agent planning are separate. That keeps the reasoning grounded and reduces hallucination because all facts come from the tools instead of being guessed in free-form text."

## Required Demo Scenarios

### Shopping Scenario 1
Prompt:

`I need a modest evening gown under $300 in size 8. I prefer something on sale.`

What to point out:

- The agent calls `search_products` first.
- It filters for `modest`, `evening`, `size 8`, and budget under `$300`.
- It prioritizes sale items.
- It recommends `P0069`.
- It explains stock in size `8`, current price, sale status, and bestseller-based ranking.

Expected grounded result:

- Recommendation: `Lumiere Style 69 (P0069)`
- Price: `$111`
- Size `8` stock: `20`

### Shopping Scenario 2
Prompt:

`Show me bridal dresses from Aurelia Couture under $400 in size 8.`

What to point out:

- The agent calls `search_products`, then `get_product` for top matches.
- It filters by vendor, `bridal` tag, size, and budget.
- It ranks the result using bestseller score and constraints.

Expected grounded result:

- Top recommendation: `Aurelia Couture Style 3 (P0003)`
- Additional grounded option: `P0024`

### Support Scenario 1
Prompt:

`Order O0005 - I bought this dress last week. It does not fit. Can I return it?`

What to point out:

- The agent calls `get_order` and then `evaluate_return`.
- It does not trust the phrase "last week"; it trusts the actual order record.
- It cites the order date and elapsed days before making the decision.

Expected grounded result:

- Return denied
- Order date: `2026-01-31`
- As of `2026-04-24`, the order is `83` days old
- Outside the normal `14`-day return window

### Support Scenario 2
Prompt:

`Can I return order O0003?`

What to point out:

- The agent fetches the order and applies the return policy.
- It identifies the linked product as clearance.
- It refuses the return based on the policy rather than tone or guesswork.

Expected grounded result:

- Return denied
- Product is governed by the clearance final-sale rule

### Edge Case
Prompt:

`Can I return order 1043?`

What to point out:

- The agent normalizes the input to `O1043`
- It calls `get_order`
- It refuses cleanly because the order is not found

Expected grounded result:

- Refusal with a not-found message
- No guessed policy answer

## Optional Extra
Prompt:

`Tell me about product P0003`

Why it helps:

- It shows direct product retrieval with `get_product`
- It reinforces that the agent can refuse missing products and retrieve valid ones directly

## Closing Summary
Suggested narration:

"This assistant meets the assignment requirements by using the required structured tools, separating retrieval from reasoning, grounding answers in the provided CSV and policy data, and refusing missing orders or products instead of hallucinating. The shopping flow handles multi-constraint recommendation logic, and the support flow applies rule-based return reasoning."
