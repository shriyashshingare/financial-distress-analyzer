# Financial Distress Analyzer

Turns two trial balances into **the three financial statements** (with an indirect cash flow that ties to cash), a **ratio pack**, **Altman Z-scores**, a **Piotroski F-score** and a list of **red flags**. The output is an Excel analysis and a one-page credit memo, which makes it a quick first screen for lenders, turnaround advisers and distressed investors.

## Pipeline
1. **Map** the trial balance to statement lines with `mapping.yaml` (account-code ranges, editable per client). Unmapped accounts are reported, and the TB must balance.
2. **Build statements:** income statement (to EBITDA, EBIT and NI) and balance sheet (closing retained earnings = opening + NI). The balance-sheet balance is checked.
3. **Cash flow (indirect)** from the movement between the two balance sheets: working-capital changes, capex derived as ΔPP&E + D&A, debt and equity flows, dividends implied from retained earnings. It is checked against the change in cash.
4. **Ratios:** margins, ROA, current and quick ratios, D/E, net debt/EBITDA, interest coverage, DSO/DIO/DPO, the cash conversion cycle, asset turnover and growth.
5. **Distress models**
   - Altman **Z′** (private firms; zones >2.9 / 1.23–2.9 / <1.23)
   - Altman **Z″** (non-manufacturing / emerging; >2.6 / 1.1–2.6 / <1.1)
   - Altman **Z** (public manufacturing, when `--market-cap` is given; >2.99 / 1.81–2.99 / <1.81)
   - **Piotroski F-score**: all nine signals listed individually
6. **Red flags:** losses, cash burn, coverage under 1.5×, net debt/EBITDA over 4×, thin current ratio, revenue decline, a lengthening cash conversion cycle, short-term debt funding losses, distress zones and a weak F-score.

## Quick start
```bash
pip install -e ".[dev]"
financial-distress-analyzer examples/tb_fy2025.csv examples/tb_fy2026.csv \
  --shares 1000 1083 --company "Northwind Components" -o output/
```
```
Distress models: Z' (private) 1.53 (grey); Z'' (non-manufacturing) 2.04 (grey). Piotroski F-score: 2/9
- Net debt / EBITDA 10.1x: leverage above typical covenant levels
- Cash conversion cycle lengthened 82 → 96 days
- Short-term borrowing funding operating losses
```

## Tests
`pytest -q` runs 4 tests: statement build and balance checks, **cash flow tied to the change in cash**, rejection of an unbalanced TB, unmapped-account reporting, exact Z′/Z″/Z values, all 9 Piotroski signals, net debt/EBITDA, every red flag, and the workbook and memo.
