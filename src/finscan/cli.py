"""CLI: financial-distress-analyzer prev_tb.csv cur_tb.csv --shares 1000 1083 -o output/

Writes analysis.xlsx (statements, ratios, scores) and memo.md (credit summary).
"""
import argparse
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from .analysis import altman, build_period, cash_flow, load_mapping, piotroski, ratios, red_flags

ZONE = {"safe": "E3F4E8", "grey": "FFF4D6", "distress": "FDE2E1"}
PCT = {"Gross margin", "EBITDA margin", "Net margin", "ROA", "Revenue growth"}


def analyse(prev_tb, cur_tb, labels, shares, mapping=None, market_cap=None) -> dict:
    mp = mapping or load_mapping()
    p0 = build_period(prev_tb, labels[0], shares[0], mp)
    p1 = build_period(cur_tb, labels[1], shares[1], mp)
    cf = cash_flow(p1, p0)
    r0, r1 = ratios(p0), ratios(p1, p0)
    z0, z1 = altman(p0, None), altman(p1, market_cap)
    f, signals = piotroski(p1, p0, cf)
    return {"p0": p0, "p1": p1, "cf": cf, "r0": r0, "r1": r1, "z0": z0, "z1": z1, "f": f,
            "signals": signals, "flags": red_flags(p1, p0, r1, z1, f, cf)}


def to_excel(a: dict, out: Path, company: str) -> Path:
    wb = Workbook()
    p0, p1 = a["p0"], a["p1"]
    for title, k0, k1 in (("Income statement", p0.is_, p1.is_),
                          ("Balance sheet", p0.bs, p1.bs)):
        ws = wb.active if title == "Income statement" else wb.create_sheet(title)
        ws.title = title
        ws.append([company, p0.label, p1.label, "Change"])
        for k in k1:
            if k.startswith("_"):
                continue
            r = ws.max_row + 1
            ws.append([k, k0[k], k1[k], f"=C{r}-B{r}"])
            if k in ("Gross profit", "EBITDA", "EBIT", "Net income", "Total assets",
                     "Total liabilities", "Total equity", "Total liabilities & equity"):
                for c in ws[r]:
                    c.font = Font(bold=True)
    cf = wb.create_sheet("Cash flow")
    cf.append([company, p1.label])
    for k, v in a["cf"].items():
        cf.append([k, v])
        if k.startswith(("Cash from", "Net change")):
            cf[f"A{cf.max_row}"].font = cf[f"B{cf.max_row}"].font = Font(bold=True)
    rt = wb.create_sheet("Ratios")
    rt.append(["Ratio", p0.label, p1.label])
    for k, v in a["r1"].items():
        rt.append([k, a["r0"].get(k), v])
        if k in PCT:
            for c in rt[rt.max_row][1:]:
                c.number_format = "0.0%"
    sc = wb.create_sheet("Distress scores")
    sc.append(["Model", p0.label, "Zone", p1.label, "Zone"])
    for k, (v, zone) in a["z1"].items():
        prev = a["z0"].get(k, (None, ""))
        sc.append([k, prev[0], prev[1], v, zone])
        sc.cell(sc.max_row, 5).fill = PatternFill("solid", fgColor=ZONE[zone])
    sc.append([])
    sc.append([f"Piotroski F-score ({p1.label})", None, None, a["f"], "/ 9"])
    for name, ok in a["signals"].items():
        sc.append([f"  {name}", None, None, 1 if ok else 0])
    sc.append([])
    sc.append(["Red flags"])
    for fl in a["flags"]:
        sc.append([f"• {fl}"])
    for ws in wb.worksheets:
        for c in ws[1]:
            c.font = Font(bold=True)
        ws.column_dimensions["A"].width = 46
        for col in "BCDE":
            ws.column_dimensions[col].width = 14
        for row in ws.iter_rows(min_row=2):
            for c in row[1:]:
                if c.number_format == "General" and (isinstance(c.value, (int, float)) or (
                        isinstance(c.value, str) and c.value.startswith("="))):
                    c.number_format = "#,##0;(#,##0)" if ws.title not in (
                        "Ratios", "Distress scores") else "0.00"
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def memo(a: dict, company: str) -> str:
    p0, p1, r = a["p0"], a["p1"], a["r1"]
    z = "; ".join(f"{k} {v} ({zone})" for k, (v, zone) in a["z1"].items())
    return "\n".join([
        f"# Credit snapshot: {company} ({p1.label})", "",
        f"Revenue {p1.is_['Revenue']:,.0f} ({r.get('Revenue growth', 0):+.1%}), EBITDA "
        f"{p1.is_['EBITDA']:,.0f} (margin {r['EBITDA margin']:.1%}), net income "
        f"{p1.is_['Net income']:,.0f}. Operating cash flow {a['cf']['Cash from operations']:,.0f}"
        f"; capex {-a['cf']['Capital expenditure']:,.0f}; funded by "
        f"{a['cf']['Cash from financing']:,.0f} of financing.", "",
        f"**Distress models:** {z}. **Piotroski F-score:** {a['f']}/9 "
        f"(prior-year comparison with {p0.label}).", "", "## Red flags",
        *(f"- {x}" for x in a["flags"] or ["None"]), "",
        "_Screening output from mapped trial balances; validate the mapping and "
        "non-recurring items before drawing conclusions._", ""])


def main() -> None:
    ap = argparse.ArgumentParser(prog="financial-distress-analyzer")
    ap.add_argument("prev_tb", type=Path)
    ap.add_argument("cur_tb", type=Path)
    ap.add_argument("--labels", nargs=2, default=["FY2025", "FY2026"])
    ap.add_argument("--shares", nargs=2, type=float, required=True)
    ap.add_argument("--market-cap", type=float)
    ap.add_argument("--mapping", type=Path)
    ap.add_argument("--company", default="Company")
    ap.add_argument("-o", "--outdir", type=Path, default=Path("output"))
    a = ap.parse_args()
    res = analyse(pd.read_csv(a.prev_tb), pd.read_csv(a.cur_tb), a.labels, a.shares,
                  load_mapping(a.mapping.read_text()) if a.mapping else None, a.market_cap)
    to_excel(res, a.outdir / "analysis.xlsx", a.company)
    text = memo(res, a.company)
    (a.outdir / "memo.md").write_text(text)
    print(text)
    print(f"→ {a.outdir / 'analysis.xlsx'}")


if __name__ == "__main__":
    main()
