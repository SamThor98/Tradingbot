# Company financing data sibling

Operator-only measured financing from pinned local SEC companyfacts and
report93 submissions for `AAPL`, `NVDA`, and `CVX`. Cutoff `2026-12-29`.

This is research-only context. It is not qualification, promotion, PIT, or
trading advice. UI is a separate worker.

## Route

```text
GET /api/research-desk/company-financing?ticker=AAPL
GET /api/research-desk/company-financing?ticker=NVDA&as_of=2026-12-29
```

Direct ASGI only. No live 8182/8183 bind.

## Measurement rules

- Cash: original `CashAndCashEquivalentsAtCarryingValue` instant only.
- Debt: `LongTermDebt` only when it equals current + noncurrent on the same
  original filing. Additional `CommercialPaper` or `ShortTermBorrowings` are
  added only as direct same-filing observations. Overlap stays unknown.
- Equity: original `StockholdersEquity`, else including noncontrolling interest.
- Debt/equity only when equity is positive.
- Net debt is signed debt minus cash when both are measured.
- Operating cash flow, capex, and FCF only when the original duration is a
  comparable quarter on the same accession. YTD and annual amounts stay null.
- Later restatements and filings after the cutoff do not replace original prints.

CVX recent quarters lack carrying-value cash and a proven total-debt identity,
so those fields stay unknown.
