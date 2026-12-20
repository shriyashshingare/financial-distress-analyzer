# Case Study — Financial Distress Analyzer

**Upwork job type:** Financial analysis / credit analysis / financial statement automation / investment research
**Typical brief:** "Analyse this company's financials (trial balances or statements), calculate the key ratios and the Altman Z-score, and tell us how distressed it is."

## Problem
Credit and turnaround screens are rebuilt by hand in Excel for every company: mapping accounts, deriving the cash flow and computing scores. Small mapping errors go unnoticed because nothing checks that the statements balance and tie.

## Solution
A pipeline from trial balance to statements to scores, with **built-in integrity checks** (TB balances, BS balances, cash flow ties to cash), standard distress models and an automatically drafted credit memo.

## Engineering highlights
- **Accounting integrity first:** every stage fails loudly if the numbers don't reconcile, so analysts can trust the screen.
- **Model breadth with correct variants:** Z′ for private firms, Z″ for non-manufacturers and Z for listed manufacturers, each with its own zone cut-offs. The nine Piotroski signals are shown individually, not just the total.
- Comes from distressed-investing practice (a US distress screening dashboard) and restructuring work.

## Demo results
- Illustrative manufacturer: revenue down 8%, EBITDA margin 3.7%, operating cash burn of 1.7m funded by short-term debt and new equity. Z′ 1.53 (grey), F-score 2/9, net debt/EBITDA 10.1×, and 8 red flags surfaced.
- 4 automated tests.

## Stack
Python, pandas, PyYAML, openpyxl, GitHub Actions
