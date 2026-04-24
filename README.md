# Retail AI Assistant

Grounded retail assistant for the provided simulation dataset. The agent supports:

- Product recommendations for a personal shopper flow
- Return / exchange reasoning for a customer support flow
- Structured tool calling with visible tool traces
- Refusals for invalid order IDs and invalid product IDs

## Required Tools Implemented

- `search_products(filters)`
- `get_product(product_id)`
- `get_order(order_id)`
- `evaluate_return(order_id)`

## Quick Start

The CLI is fully self-contained and uses only the local CSV and policy files.

```powershell
$env:RETAIL_ASSISTANT_TODAY='2026-04-24'
python agent.py
```

Type `exit` to quit.

## Suggested Demo Prompts

Shopping:

- `I need a modest evening gown under $300 in size 8. I prefer something on sale.`
- `Show me bridal dresses from Aurelia Couture under $400 in size 8.`

Support:

- `Order O0005 - I bought this dress last week. It does not fit. Can I return it?`
- `Can I return order O0003?`

Edge case:

- `Can I return order 1043?`

Recording checklist:

- Keep your face visible
- Show the tool trace for each prompt
- Walk through `architecture.md` and `logic_agent.py`

## Files

- [agent.py](agent.py)
- [logic_agent.py](logic_agent.py)
- [tools.py](tools.py)
- [data_loader.py](data_loader.py)
- [architecture.md](architecture.md)
- [demo_script.md](demo_script.md)

## Quick Verification

```powershell
python smoke_test.py
```

## Optional Web Demo

If you want the browser demo too, run:

```powershell
.\run_web_ui.bat
```
