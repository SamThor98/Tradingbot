REVIEW_PASS
Branch: tb/w6-r-secdata
Reviewed: tb/w6-secdata `b6a8b81` (`git log f2f8484..HEAD --stat`)
Fix commit: `897190a3c7b65c4debdcf62b7f645c2d40935208`

## Files reviewed
Original WAVE 6 secdata slice:
- `schwab_skill/core/secdata/`
- `schwab_skill/webapp/routes/secdata.py`
- `schwab_skill/scripts/refresh_secdata.py`
- `schwab_skill/core/filing_intel/form4.py`
- `schwab_skill/config.py` (`SECDATA_*` getters)
- `schwab_skill/webapp/main.py`, `main_saas.py`
- dashboard panel/router/HTML
- `schwab_skill/docs/platform/data_api.md`
- `schwab_skill/tests/test_secdata_streams.py` and fixtures

Review fixes on this branch:
- `schwab_skill/core/secdata/client.py`
- `schwab_skill/core/secdata/clocks.py`
- `schwab_skill/core/secdata/fundamentals.py`
- `schwab_skill/core/secdata/identity.py`
- `schwab_skill/core/secdata/insiders.py`
- `schwab_skill/core/secdata/institutions.py`
- `schwab_skill/core/secdata/profile.py`
- `schwab_skill/core/secdata/service.py`
- `schwab_skill/docs/platform/data_api.md`
- `schwab_skill/scripts/refresh_secdata.py`
- `schwab_skill/tests/test_secdata_streams.py`
- `schwab_skill/webapp/routes/secdata.py`

## Audit results
1. Security and auth: every `/api/data/*` route sits on `APIRouter(..., dependencies=[Depends(require_api_key_if_set)])` and returns `ApiResponse(ok=True, data=...)`. Unauthenticated TestClient calls return 401. Tickers must match `^[A-Z][A-Z0-9.\-]{0,9}$`. Path-like values (`..`, encoded traversal) never become cache paths. Cache writes go through `safe_cache_path`. Form 4 archive names are reduced to a basename.
2. EDGAR compliance: default User-Agent is `Sam Thoresen samthoresen1@gmail.com`. `SECDATA_EDGAR_RPS` defaults to 6 and is capped at 10. Cache default is `%USERPROFILE%/.tradingbot/secdata`, outside the repo. Streams are free SEC endpoints. Tests use fixtures and do not open the network.
3. PIT and accuracy: Form 4 nested `<value>` tags parse; codes `P`/`S`/`A`/`M` are stored with shares, price, value, role, filing date, and acceptance datetime. Cluster buys require 2+ distinct insiders with `P` buys inside 30 days, filtered by acceptance. 13F QoQ holder/share changes exclude PUT/CALL rows; CUSIP mapping limits are documented, including filing-date PIT because the quarterly data sets omit acceptance datetime. XBRL quarterly revenue, margins, net income, dilution, and the 4-flag inflection score use filed/acceptance clocks. SIC comes from submissions.
4. Fail-closed: dashboard routes are cache-only (`allow_fetch=False`). A missing cache returns `status: "no_data_yet"` / `No data yet` and does not call EDGAR. Refresh remains the live-fetch path.

## Proven issues fixed on this branch
- Dashboard `/api/data/profile|insiders|fundamentals|institutions/{symbol}` fetched `company_tickers.json` on a cache miss. With EDGAR unreachable those routes returned `ok: false` instead of `No data yet`. Routes and payload builders now read cache only.
- Unreadable `as_of` values parsed as `None`, which disabled the PIT cutoff and returned the full history. Invalid `as_of` now returns `ok: false`.
- An `as_of` insider query wrote the filtered payload into the stream cache and removed ACME from `cluster_buys.json`. PIT queries no longer overwrite the latest cache or cluster index.
- `refresh_secdata.py` never updated cached submissions or companyfacts, because loaders returned the existing file. Refresh now force-reloads ticker index, submissions, facts, Form 4 XML, and 13F sets.
- Large EDGAR downloads treated HTTP 302 bodies as file bytes. Downloads now follow SEC HTTPS redirects on allowed hosts only.
- Empty ticker cache now reports `No data yet` instead of `CIK not found for this symbol`.

## Test commands and results
From `schwab_skill/` with `C:\TradingBot-laptop\venv\Scripts\python.exe` and Node:

- `python -m ruff check core/secdata webapp/routes/secdata.py scripts/refresh_secdata.py tests/test_secdata_streams.py` — passed
- `python -m mypy core/secdata webapp/routes/secdata.py scripts/refresh_secdata.py core/filing_intel/form4.py tests/test_secdata_streams.py` — Success: no issues found in 16 source files
- `python -m pytest -q tests/test_secdata_streams.py tests/test_filing_intel_sections.py tests/test_static_router.py --maxfail=0` — 32 passed
- `node --test tests/js/secData.test.mjs tests/js/router.test.mjs` — 7 passed

Protected hashes unchanged:
- `schwab_skill/signal_edge_ledger.json` sha256 `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`. `plugin_live` remains `regime_v2_only`.
- `schwab_skill/core/paper_book_rules_v1.json` sha256 `b49d708fcfa0076096cc5a83337f534ae8c97dc712962e9ded7bc17d2f80ce52`.
- `schwab_skill/phase1_progress_signal_gate.json` is absent in this checkout; it was not written.

This review did not touch orders, execution, Schwab trading calls, scanner ranking, gates, or promotion ledgers. Live `https://127.0.0.1:8182` was not started. Full `validate_all` was not run.

## Remaining notes
- 13F CUSIP mapping is still limited: `company_tickers.json` has no CUSIP; name matching can collide across share classes and ADRs. Cover-page CUSIP is used only when issuer filings are already cached under `issuer_filings/`.
- Cluster-buy universe lists only tickers already refreshed into the insider cache.
- SIC profile is the current submissions snapshot; `as_of` is recorded on that payload.
- SaaS mounts the same API-key router. Tenant JWT wrappers were not added in this slice.
- After merge, run `python scripts/refresh_secdata.py --resume` before expecting dashboard streams to leave `No data yet`.
