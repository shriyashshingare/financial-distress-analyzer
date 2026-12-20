"""Write two balanced trial balances for an illustrative company (USD thousands)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

FY25 = [  # (account, name, debit, credit)
    (1010, "Operating bank account", 2500, 0), (1110, "Trade receivables", 7000, 0),
    (1210, "Inventory: finished goods", 8000, 0), (1310, "Prepayments", 500, 0),
    (1510, "Plant & machinery (net)", 20000, 0), (2010, "Trade payables", 0, 5000),
    (2110, "Accrued expenses", 0, 1500), (2210, "Revolving credit facility", 0, 3000),
    (2510, "Term loan", 0, 14000), (3010, "Share capital", 0, 6000),
    (3110, "Retained earnings b/f", 0, 7550), (4010, "Product sales", 0, 50000),
    (5010, "Cost of goods sold", 36000, 0), (6010, "Selling, general & admin", 9000, 0),
    (6910, "Depreciation", 2000, 0), (7010, "Interest expense", 1800, 0),
    (7510, "Income tax", 250, 0),
]
FY26 = [
    (1010, "Operating bank account", 2800, 0), (1110, "Trade receivables", 8400, 0),
    (1210, "Inventory: finished goods", 9600, 0), (1310, "Prepayments", 600, 0),
    (1510, "Plant & machinery (net)", 19400, 0), (2010, "Trade payables", 0, 6800),
    (2110, "Accrued expenses", 0, 1700), (2210, "Revolving credit facility", 0, 5500),
    (2510, "Term loan", 0, 14500), (3010, "Share capital", 0, 6500),
    (3110, "Retained earnings b/f", 0, 8500), (4010, "Product sales", 0, 46000),
    (5010, "Cost of goods sold", 35400, 0), (6010, "Selling, general & admin", 8900, 0),
    (6910, "Depreciation", 2100, 0), (7010, "Interest expense", 2300, 0),
]


def make_all(folder: Path) -> tuple[Path, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    cols = ["account", "name", "debit", "credit"]
    a, b = folder / "tb_fy2025.csv", folder / "tb_fy2026.csv"
    pd.DataFrame(FY25, columns=cols).to_csv(a, index=False)
    pd.DataFrame(FY26, columns=cols).to_csv(b, index=False)
    return a, b
