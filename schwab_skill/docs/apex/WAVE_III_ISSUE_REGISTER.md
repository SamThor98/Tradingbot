# Project Apex — Wave III issue register

Date opened: 2026-12-28. Status values: OPEN, INVESTIGATING, IMPLEMENTING, TESTING, VERIFIED CLOSED, BLOCKED EXTERNAL, PENDING OPERATOR VERIFICATION.

Ledger quote (`signal_edge_ledger.json`, updated 2026-10-08): `plugin_live` is `regime_v2_only`. Phase-1 gate ranks only measured samples; `control_legacy` PF mean 1.089 / worst era 0.903. Empty books are not a profit factor.

Operator-owned uncommitted work preserved: agent monitor, three-minds paper panel, weekly last-scan preference.

| ID | Severity | Status | Summary |
|---|---|---|---|
| A1 | Critical | IMPLEMENTING | Private portfolio/book/journal GETs unauthenticated on local app |
| A2 | Critical | IMPLEMENTING | Unset WEB_API_KEY allows unsafe-local-user writes |
| A3 | High | IMPLEMENTING | XSS leftovers: toast innerHTML, journal textarea, safeText-as-HTML |
| A4 | Critical | IMPLEMENTING | Discord approve skips typed_ticker |
| A5 | High | IMPLEMENTING | TabAgent.approve bypasses sample gate |
| B1 | Critical | IMPLEMENTING | Backtest PIT membership file unused; start-date freeze; live watchlist seed |
| B2 | Critical | IMPLEMENTING | Paper-book / backtest gap-through and Dec 9 ablation labeling |
| B3 | High | IMPLEMENTING | Independent financial reference cases not re-run |
| C1 | High | IMPLEMENTING | /api/health/deep cold probe 1.4–4s |
| C2 | High | OPEN | Intel first compute ~10s; workspace is a loading card |
| C3 | High | OPEN | /api/backtest-hub p50 1.23s / p95 4.95s / 423 KB |
| C4 | High | OPEN | government-news and retest-status tens of seconds; System waits |
| C5 | Medium | OPEN | Application-wide performance validation |
| D1–D9 | High | OPEN | Visual system, dark theme, density, viewports, workspace reconstruction |
| E1 | High | IMPLEMENTING | mypy ratchet fails on two test files |
| E2 | Medium | OPEN | Scan completion classifications need live-scan verification |
| E3 | High | OPEN | Wave II regression coverage gaps |
| F1–F3 | High | OPEN | Operator work, locked rules, independent review |

---

## A1 — Authenticate private financial GETs

- **Original:** Portfolio and book GET requests remain unauthenticated on the local application.
- **Root cause:** Local FastAPI treated loopback as sufficient. Most GETs have no `Depends`. `require_api_key_if_set` is a no-op when `WEB_API_KEY` is unset. Neighboring routes (`/api/pending-trades`, cockpit blotter, journals, `/api/status`) share the same hole.
- **Files:** `webapp/main.py`, `webapp/routes/book.py`, `webapp/routes/trading_os.py`, `webapp/static/modules/api.js`
- **Plan:** Operator secret (`WEB_API_KEY` or generated local key file). Middleware fail-closes private `/api/*`. Session cookie + `X-API-Key`. Public: HTML, static, liveness, public-config, OAuth, login.
- **Acceptance:** Unauthenticated private reads return 401. Authorized frontend works. `Cache-Control: no-store`. No secrets in logs/URLs/bundles. Tests for both paths.
- **Regression tests:** `tests/test_wave3_local_auth.py`
- **Evidence:** pending
- **Limitations:** Operator must enter the local key after dashboard restart. Key is not written into `.env` without approval.

## A2 — Fail-closed trade writes

- **Original:** Unset `WEB_API_KEY` permits local trade writes as `unsafe-local-user`.
- **Root cause:** `require_trade_api_key` returns early on non-Render hosts when the key is missing (`main.py` ~1979–1984). Manual portfolio POSTs and order-intent preview had no auth Depends.
- **Plan:** Writes require a configured operator secret and a matching key or session. Missing configuration returns 503. No loopback exception.
- **Acceptance:** Direct API writes without credentials fail. Paper/shadow remain separate. Frontend warning is additive; server enforces.
- **Tests:** `tests/test_main_auth_guards.py`, `tests/test_wave3_local_auth.py`

## A3 — XSS elimination

- **Original:** Unsafe `innerHTML` remains outside the three-minds paper panel.
- **Root cause:** `safeText()` does not escape HTML. Toasts interpolate raw `message`. Journal thesis is placed in a textarea via `safeText`.
- **Plan:** Escape toast text; use `escapeHtml` in HTML contexts; audit remaining sinks.
- **Tests:** JS unit tests for toast/escape.

## A4 — Discord typed_ticker parity

- **Original:** Discord Approve calls `place_order` with no ticker re-type.
- **Root cause:** `TradeConfirmView.approve_btn` (`discord_confirm.py` ~765) never collects `typed_ticker`.
- **Plan:** Shared confirmation helper. Approve opens a modal. Empty/mismatched ticker cannot execute. No auto-fill.
- **Tests:** mocked Discord confirmation helper tests. No live orders.

## A5 — Sample gates on manual approve

- **Original:** `TabAgent.approve()` promotes even when the sample gate has not passed.
- **Root cause:** Docstring and implementation skip `compare_books` / `min_samples`.
- **Plan:** Manual approve uses the same eligibility comparison as `govern_agent`. Rejection writes an audit record.
- **Tests:** zero / below / at floor / eligible / duplicate.

## B1 — Point-in-time membership

- **Original:** Historical backtests lack a reliable PIT S&P membership file at the path `backtest.py` reads.
- **Root cause:** Loader only looks at `schwab_skill/data/sp1500_membership.csv` (absent). Repo already has `data/eodhd/compact/membership_sp1500.csv` (S&P 500/400/600 spells) and `schwab_skill/data/sp500_pit_ticker_start_end.csv` (MIT-licensed S&P 500). Membership, when present, is frozen at start_date and seeded from the live watchlist.
- **Plan:** Discover and validate existing files. Label universe type. Per-date membership. Do not fabricate rows. Disclose survivorship when delisted bars are missing.
- **External:** Complete delisted price history remains a data gap.

## B2 — Paper-book execution

- **Original:** Replay needs next-open fills, traded OHLC, gap-through stops. Dec 9 ablation is not edge.
- **Current:** Clean replay already uses next-open and gap-stop at the open. Filter ablation still uses same-close. Base `backtest.py` evaluates stops on the close and fills at the close, including gap-through days.
- **Plan:** Keep locked rules. Correct fill modeling. Label ablation surfaces. Do not overwrite historical ablation JSON.

## B3 — Independent reference calculations

- **Plan:** Hand-computed fixtures for Sharpe, Sortino, drawdown, PF, weights, options multipliers. Production functions are not used to generate expected values. Missing PF stays missing.

## C1–C5 — Performance

See Wave III mandate. Cold and warm measured separately. Do not treat cache hits as first-probe success.

## D1–D9 — Visual

Dark theme, compact density, viewport matrix, Research/Intel/Backtest/System reconstruction. Preserve operator panels.

## E1 — Typecheck ratchet

- **Root cause:** `tests/test_backtest_data_refresh.py` loader unions and untyped locals; `time.tzset` is Unix-only.
- **Plan:** Accurate annotations and a Windows-safe timezone helper. Do not raise the ratchet.

## E2 — Scan completion

Mocked tests exist for boot surfaces. Live scan remains PENDING OPERATOR VERIFICATION unless a natural scan occurs.

## E3 / F — Regression and review

Wave II honesty fixes stay. Independent review after implementation. Plugin LIVE stays `regime_v2_only`.
