from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - optional dependency
    load_dotenv = None


BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
ORDERS_CSV = DATA_DIR / "orders.csv"
INVENTORY_CSV = DATA_DIR / "product_inventory.csv"
POLICY_TXT = DATA_DIR / "policy.txt"

ENV_PATH = BASE_DIR / ".env"
if load_dotenv is not None and ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH)

RETAIL_ASSISTANT_TODAY = os.getenv("RETAIL_ASSISTANT_TODAY", "")
