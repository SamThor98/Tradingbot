# Operator Brief integration contract

Status: **UNMOUNTED**. Do not edit report152 `index.html`, `preview.js`, or `preview.css`.

## Mount later

A later host may:

1. Serve `operatorBrief.js`, `operatorBriefContract.js`, and `operatorBrief.css`.
2. Insert `<div id="operatorBriefMount"></div>` without removing existing section ids.
3. Call `mountOperatorBrief(document.getElementById("operatorBriefMount"), { selectPreviewTab })`.

This wave does not perform that mount. Report152 has no `hashchange` listener, and `selectPreviewTab` is not a window export. The integrator must pass the host callback.

## GET paths

The Brief may request only these existing report152 paths:

- `/api/research-desk/alpha-disposition-evidence`
- `/api/research-desk/prospective-readiness-audit`
- `/api/research-desk/data-repair-readiness`
- `/api/research-desk/source-coverage`
- `/api/research-desk/benchmark-qualification-evidence?as_of=2026-12-29`
- `/api/research-desk/cached-screener?as_of=2026-12-29`
- `/api/research-desk/company-operating-history?ticker=AAPL&as_of=2026-12-29`
- `/api/research-desk/driver-studies?frequency=daily&view=summary`

No new API. No write. No order path.

## Deep links

Existing report152 destinations only. Clicks dispatch the validated host callback `selectPreviewTab(tab)`, then focus the actual section after render:

- Screener `screener` → `#researchCachedScreenerSection`
- Company `company-history` → `#researchCompanyOperatingHistorySection`
- Drivers `drivers` → `#researchDriverStudiesSection`
- Alpha Evidence `foundations` → `#researchAlphaDispositionHost`
- Data Sources `sources` → `#researchSourceCoverageSection`

Unsupported section ids are rejected and do not call the host callback.

## Fail-closed display

- Missing numbers print `Unknown`, except a stored `0`.
- Unknown booleans print `Unknown`, not `false`.
- `UNMEASURED` is not a pass.
- Schema, as-of, ticker, engine, auth, or safeguard mismatch stays mismatch.
- Denied, closed, or unavailable payloads stay unavailable.
- A stale generation cannot replace a newer Brief.
- Route clocks stay on their true dates: screener/company/benchmark `2026-12-29`; drivers/repair/source coverage `2026-12-30`.
- Counts must be safe nonnegative integers. Screener accepted + rejected must equal current unique tickers.
- Source rows must be non-null, uniquely identified, and match derived status counts.
- Alpha category counts must match unique `items[].disposition` with `promotion: false`.
- True PIT, backtest, or qualification flags are rejected. Null booleans print `Unknown`.
- JSON body parse shares the same request deadline as the fetch.
- Prospective `MEASURED` with zero receipt-verified snapshots or zero events is rejected.
