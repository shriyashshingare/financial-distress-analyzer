import pandas as pd
import pytest
from openpyxl import load_workbook

from finscan.analysis import altman, build_period, cash_flow, load_mapping, map_tb
from finscan.cli import analyse, memo, to_excel
from finscan.samples import FY25, FY26

COLS = ["account", "name", "debit", "credit"]
TB25, TB26 = pd.DataFrame(FY25, columns=COLS), pd.DataFrame(FY26, columns=COLS)
MP = load_mapping()


def test_statements_balance_and_tie():
    p0 = build_period(TB25, "FY25", 1000, MP)
    assert p0.is_["EBIT"] == 3000 and p0.is_["Net income"] == 950
    assert p0.bs["Total assets"] == p0.bs["Total liabilities & equity"] == 38000
    p1 = build_period(TB26, "FY26", 1083, MP)
    cf = cash_flow(p1, p0)
    assert cf["Cash from operations"] == -1700 and cf["Capital expenditure"] == -1500
    assert cf["Cash from financing"] == 3500 and cf["Net change in cash"] == 300


def test_unbalanced_tb_and_unmapped_accounts():
    bad = TB25.copy()
    bad.loc[0, "debit"] += 10
    with pytest.raises(ValueError, match="does not balance"):
        build_period(bad, "x", 1, MP)
    extra = pd.concat([TB25, pd.DataFrame([(9999, "Suspense", 0, 0)], columns=COLS)])
    assert map_tb(extra, MP)[1] == ["9999 Suspense"]


def test_scores():
    a = analyse(TB25, TB26, ["FY25", "FY26"], [1000, 1083])
    assert a["z1"]["Z'' (non-manufacturing)"] == (2.04, "grey")
    assert a["z1"]["Z' (private)"] == (1.53, "grey")
    assert a["f"] == 2
    assert {k for k, v in a["signals"].items() if v} == {"CFO > net income (accrual quality)",
                                                        "Leverage fell"}
    assert a["r1"]["Net debt / EBITDA"] == 10.1176
    p1 = build_period(TB26, "FY26", 1083, MP)
    assert altman(p1, market_cap=2000)["Z (public manufacturing)"][1] == "distress"


def test_flags_and_outputs(tmp_path):
    a = analyse(TB25, TB26, ["FY25", "FY26"], [1000, 1083])
    text = " | ".join(a["flags"])
    for s in ["Net loss of 2,700", "Negative operating cash flow", "10.1x", "Revenue down 8.0%",
              "82 → 96 days", "Short-term borrowing", "F-score 2/9"]:
        assert s in text, s
    wb = load_workbook(to_excel(a, tmp_path / "a.xlsx", "Co"))
    assert wb.sheetnames == ["Income statement", "Balance sheet", "Cash flow", "Ratios",
                             "Distress scores"]
    assert "Credit snapshot" in memo(a, "Co")
