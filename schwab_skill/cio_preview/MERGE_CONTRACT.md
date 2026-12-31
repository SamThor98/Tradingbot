# Additive merge contract: Chevron annual tagged cash evidence

New sibling only; not a full preview checkout. Merge these six runtime files and the exact payload into the latest independently approved host, never replace shared host files wholesale:

- `cvx_annual_cash_static.py`, `cvx_annual_cash_route.py`
- `cvxAnnualCashCanonical.js`, `researchCvxAnnualCash.js`, `researchCvxAnnualCash.css`
- `out/cvx_annual_cash.json`

Verified anchors from `D:/TradingBot_cio_final_registry_complete_20261230`, parent report SHA 2d4da6431dd7cd02c64b57bf617961b111afabf084656b9f507a89bf5c7ededa / 7820, manifest SHA f7a869afdb9f8f798d0b64e3ee218bc47a8b323ad17a1abc0dd05b952051a54d / 3842. Later parent updates use equivalent exact anchors, not old file replacement.

## `preview_app.py` additive anchors

1. After `from annual_cash_conversion_route import research_annual_cash_conversion`, import `research_cvx_annual_cash` from `cvx_annual_cash_route`.
2. Add `/api/research-desk/cvx-annual-cash` to `SAFE_GET_PATHS`, adjacent to annual-cash-conversion. Do not add tenant routes or dynamic filenames.
3. Add `/researchCvxAnnualCash.js`, `/researchCvxAnnualCash.css`, `/cvxAnnualCashCanonical.js` to the same exact static allowlist mapping and expected-root mapping as `/researchAnnualCashConversion.js`, each mapped to its own `PREVIEW_ROOT / filename` and `PREVIEW_ROOT` respectively. Add three corresponding `@app.get` decorators beside the existing annual-cash static decorators. No static JSON endpoint; only the GET handler may serve the pinned JSON.
4. After `preview_annual_cash_conversion`, add:

```python
@app.get("/api/research-desk/cvx-annual-cash", response_model=ApiResponse)
def preview_cvx_annual_cash(request: Request) -> ApiResponse:
    return research_cvx_annual_cash(request)
```

## `index.html` anchors

After `researchAnnualCashConversion.css` link add `<link rel="stylesheet" href="/researchCvxAnnualCash.css" />`. Immediately after `researchAnnualCashConversionHost` in Company History section (before closing `</section>`), add:

```html
<div id="researchCvxAnnualCashHost" aria-live="polite"><p class="muted">Open Company History to load Chevron original annual tagged cash evidence. Unknown stays Unknown.</p></div>
```

## `preview.js` anchors

After annual-cash import add:

```javascript
import { renderCvxAnnualCash } from "/researchCvxAnnualCash.js";
```

Add `/api/research-desk/cvx-annual-cash` to exact GET path set beside existing annual-cash path. Above `refreshCompanyHistoryDesk` add this generation-guarded refresh; CVX only and stable fixed cutoff. No payload self-trust, dynamic ticker scope, or raw error interpolation.

```javascript
let _cvxAnnualCashGen = 0;
async function refreshCvxAnnualCash() {
  const node = host("researchCvxAnnualCashHost");
  if (!node) return null;
  const generation = ++_cvxAnnualCashGen;
  let out;
  try {
    out = await apiGet("/api/research-desk/cvx-annual-cash?ticker=CVX&as_of=2026-12-29");
  } catch { out = null; }
  if (generation !== _cvxAnnualCashGen) return null;
  const result = renderCvxAnnualCash(node, out?.ok ? out.data : null);
  return result.ok ? result.data : null;
}
```

Inside `refreshCompanyHistoryDesk`, immediately after `void refreshAnnualCashConversion();` add `void refreshCvxAnnualCash();`.

No shared annual-cash data or source registry claims should be rewritten. If adding source coverage metadata later, derive from existing 12 receipt exact evidence; do not represent it as conventional FCF. Retain CVX operating-income/bridge Unknown. Run full parent route parity, actual merged host desktop/mobile, cross-nav/focus, and tamper before any isolated swap. No live preview bind by this sibling.
