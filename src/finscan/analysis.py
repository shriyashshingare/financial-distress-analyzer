"""Trial balance → statements → ratios → distress scores."""
from __future__ import annotations

from dataclasses import dataclass, field
from importlib import resources

import pandas as pd
import yaml


def load_mapping(text: str | None = None) -> dict:
    return yaml.safe_load(text or resources.files("finscan").joinpath("mapping.yaml").read_text())


@dataclass
class Period:
    label: str
    shares: float
    is_: dict[str, float] = field(default_factory=dict)
    bs: dict[str, float] = field(default_factory=dict)
    cf: dict[str, float] = field(default_factory=dict)
    unmapped: list[str] = field(default_factory=list)


def map_tb(tb: pd.DataFrame, mapping: dict) -> tuple[dict[str, float], list[str], float]:
    """Sum TB balances into lines. Returns (lines, unmapped accounts, TB imbalance)."""
    tb = tb.fillna({"debit": 0, "credit": 0})
    imbalance = round(float(tb["debit"].sum() - tb["credit"].sum()), 2)
    lines = {k: 0.0 for k in mapping["lines"]}
    unmapped = []
    for r in tb.to_dict("records"):
        code, bal = int(r["account"]), float(r["debit"]) - float(r["credit"])
        line = next((k for k, rngs in mapping["lines"].items()
                     if any(a <= code <= b for a, b in rngs)), None)
        if line is None:
            unmapped.append(f"{code} {r.get('name', '')}".strip())
            continue
        lines[line] += -bal if line in mapping["credit_normal"] else bal
    return {k: round(v, 2) for k, v in lines.items()}, unmapped, imbalance


def build_period(tb: pd.DataFrame, label: str, shares: float, mapping: dict) -> Period:
    m, unmapped, imbalance = map_tb(tb, mapping)
    if abs(imbalance) > 0.5:
        raise ValueError(f"{label}: trial balance does not balance (Dr - Cr = {imbalance:,.2f})")
    p = Period(label, shares, unmapped=unmapped)
    gp = m["revenue"] - m["cogs"]
    ebitda = gp - m["sga"]
    ebit = ebitda - m["depreciation"]
    ebt = ebit - m["interest"]
    ni = ebt - m["tax"]
    p.is_ = {"Revenue": m["revenue"], "COGS": -m["cogs"], "Gross profit": gp,
             "SG&A": -m["sga"], "EBITDA": ebitda, "Depreciation & amortisation":
             -m["depreciation"], "EBIT": ebit, "Interest expense": -m["interest"],
             "Pre-tax income": ebt, "Tax": -m["tax"], "Net income": ni}
    ca = m["cash"] + m["receivables"] + m["inventory"] + m["other_current"]
    cl = m["payables"] + m["accrued"] + m["short_term_debt"]
    re_close = m["retained_opening"] + ni
    p.bs = {"Cash": m["cash"], "Receivables": m["receivables"], "Inventory": m["inventory"],
            "Other current assets": m["other_current"], "Current assets": ca,
            "PP&E (net)": m["ppe_net"], "Total assets": ca + m["ppe_net"],
            "Payables": m["payables"], "Accrued liabilities": m["accrued"],
            "Short-term debt": m["short_term_debt"], "Current liabilities": cl,
            "Long-term debt": m["long_term_debt"], "Total liabilities": cl + m["long_term_debt"],
            "Share capital": m["share_capital"], "Retained earnings": re_close,
            "Total equity": m["share_capital"] + re_close}
    p.bs["Total liabilities & equity"] = p.bs["Total liabilities"] + p.bs["Total equity"]
    p.bs["_retained_opening"] = m["retained_opening"]
    if abs(p.bs["Total assets"] - p.bs["Total liabilities & equity"]) > 0.5:
        raise ValueError(f"{label}: balance sheet does not balance; check the mapping")
    return p


def cash_flow(cur: Period, prev: Period) -> dict[str, float]:
    """Indirect method from two balance sheets; ties to the change in cash."""
    d = lambda k: cur.bs[k] - prev.bs[k]  # noqa: E731
    cfo_items = {"Net income": cur.is_["Net income"],
                 "Depreciation & amortisation": -cur.is_["Depreciation & amortisation"],
                 "(Increase) in receivables": -d("Receivables"),
                 "(Increase) in inventory": -d("Inventory"),
                 "(Increase) in other current assets": -d("Other current assets"),
                 "Increase in payables": d("Payables"),
                 "Increase in accrued liabilities": d("Accrued liabilities")}
    cfo = sum(cfo_items.values())
    capex = -(d("PP&E (net)") - cur.is_["Depreciation & amortisation"])
    dividends = cur.bs["_retained_opening"] - prev.bs["Retained earnings"]
    cff_items = {"Net borrowing / (repayment), short-term": d("Short-term debt"),
                 "Net borrowing / (repayment), long-term": d("Long-term debt"),
                 "Equity issued": d("Share capital"), "Dividends": dividends}
    cff = sum(cff_items.values())
    cf = {**cfo_items, "Cash from operations": cfo, "Capital expenditure": capex,
          "Cash from investing": capex, **cff_items, "Cash from financing": cff,
          "Net change in cash": cfo + capex + cff}
    if abs(cf["Net change in cash"] - d("Cash")) > 0.5:
        raise ValueError("cash flow does not tie to the change in cash")
    return {k: round(v, 2) for k, v in cf.items()}


def ratios(p: Period, prev: Period | None = None) -> dict[str, float | None]:
    i, b = p.is_, p.bs
    rev, ta = i["Revenue"], b["Total assets"]
    div = lambda a, c: round(a / c, 4) if c else None  # noqa: E731
    debt = b["Short-term debt"] + b["Long-term debt"]
    out = {
        "Gross margin": div(i["Gross profit"], rev),
        "EBITDA margin": div(i["EBITDA"], rev),
        "Net margin": div(i["Net income"], rev),
        "ROA": div(i["Net income"], ta),
        "Current ratio": div(b["Current assets"], b["Current liabilities"]),
        "Quick ratio": div(b["Current assets"] - b["Inventory"], b["Current liabilities"]),
        "Debt / equity": div(debt, b["Total equity"]),
        "Net debt / EBITDA": div(debt - b["Cash"], i["EBITDA"]) if i["EBITDA"] > 0 else None,
        "Interest coverage (EBIT / interest)": div(i["EBIT"], -i["Interest expense"]),
        "DSO (days)": div(b["Receivables"] * 365, rev),
        "DIO (days)": div(b["Inventory"] * 365, -i["COGS"]),
        "DPO (days)": div(b["Payables"] * 365, -i["COGS"]),
        "Asset turnover": div(rev, ta),
    }
    if all(out[k] is not None for k in ("DSO (days)", "DIO (days)", "DPO (days)")):
        out["Cash conversion cycle (days)"] = round(out["DSO (days)"] + out["DIO (days)"]
                                                    - out["DPO (days)"], 1)
    if prev:
        out["Revenue growth"] = div(rev - prev.is_["Revenue"], prev.is_["Revenue"])
    return out


def altman(p: Period, market_cap: float | None = None) -> dict:
    b, i = p.bs, p.is_
    ta, tl = b["Total assets"], b["Total liabilities"]
    x1 = (b["Current assets"] - b["Current liabilities"]) / ta
    x2 = b["Retained earnings"] / ta
    x3 = i["EBIT"] / ta
    x5 = i["Revenue"] / ta
    book = b["Total equity"] / tl
    out = {}
    zp = 0.717 * x1 + 0.847 * x2 + 3.107 * x3 + 0.420 * book + 0.998 * x5
    out["Z' (private)"] = (round(zp, 2), "safe" if zp > 2.9 else "grey" if zp >= 1.23
                           else "distress")
    zpp = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * book
    out["Z'' (non-manufacturing)"] = (round(zpp, 2), "safe" if zpp > 2.6 else "grey"
                                      if zpp >= 1.1 else "distress")
    if market_cap:
        z = 1.2 * x1 + 1.4 * x2 + 3.3 * x3 + 0.6 * (market_cap / tl) + 1.0 * x5
        out["Z (public manufacturing)"] = (round(z, 2), "safe" if z > 2.99 else "grey"
                                           if z >= 1.81 else "distress")
    return out


def piotroski(cur: Period, prev: Period, cf: dict) -> tuple[int, dict[str, bool]]:
    c, p = cur, prev
    roa = lambda x: x.is_["Net income"] / x.bs["Total assets"]  # noqa: E731
    lev = lambda x: x.bs["Long-term debt"] / x.bs["Total assets"]  # noqa: E731
    cr = lambda x: x.bs["Current assets"] / x.bs["Current liabilities"]  # noqa: E731
    gm = lambda x: x.is_["Gross profit"] / x.is_["Revenue"]  # noqa: E731
    at = lambda x: x.is_["Revenue"] / x.bs["Total assets"]  # noqa: E731
    cfo = cf["Cash from operations"]
    s = {"ROA > 0": roa(c) > 0, "CFO > 0": cfo > 0, "ROA improved": roa(c) > roa(p),
         "CFO > net income (accrual quality)": cfo > c.is_["Net income"],
         "Leverage fell": lev(c) < lev(p), "Current ratio improved": cr(c) > cr(p),
         "No dilution": c.shares <= p.shares, "Gross margin improved": gm(c) > gm(p),
         "Asset turnover improved": at(c) > at(p)}
    return sum(s.values()), s


def red_flags(cur: Period, prev: Period, r: dict, z: dict, f: int, cf: dict) -> list[str]:
    flags = []
    if cur.is_["Net income"] < 0:
        flags.append(f"Net loss of {-cur.is_['Net income']:,.0f}")
    if cf["Cash from operations"] < 0:
        flags.append("Negative operating cash flow: business is consuming cash")
    if (ic := r["Interest coverage (EBIT / interest)"]) is not None and ic < 1.5:
        flags.append(f"Interest coverage {ic:.2f}x: EBIT does not comfortably cover interest")
    nde = r["Net debt / EBITDA"]
    if nde is None or nde > 4:
        flags.append("Net debt / EBITDA " + (f"{nde:.1f}x" if nde else "n/m (EBITDA ≤ 0)")
                     + ": leverage above typical covenant levels")
    if r["Current ratio"] and r["Current ratio"] < 1.2:
        flags.append(f"Current ratio {r['Current ratio']:.2f}: thin short-term liquidity")
    if (g := r.get("Revenue growth")) is not None and g < -0.05:
        flags.append(f"Revenue down {abs(g):.1%}")
    ccc_prev = ratios(prev).get("Cash conversion cycle (days)")
    ccc = r.get("Cash conversion cycle (days)")
    if ccc and ccc_prev and ccc - ccc_prev > 10:
        flags.append(f"Cash conversion cycle lengthened {ccc_prev:.0f} → {ccc:.0f} days")
    if (cur.bs["Short-term debt"] - prev.bs["Short-term debt"]) > 0 and cf[
            "Cash from operations"] < 0:
        flags.append("Short-term borrowing funding operating losses")
    if any(zone == "distress" for _, zone in z.values()):
        flags.append("Altman score in distress zone")
    if f <= 3:
        flags.append(f"Piotroski F-score {f}/9: weak fundamentals")
    return flags
