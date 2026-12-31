---
source: code read and hermetic probe at tag cio-swarm-base (ba99b7a), 2026-12-30
created: 2026-12-30
updated: 2026-12-30
tags: [research, dashboard, cio, operations, runbook]
---

# CIO Brain operator guide

> What each CIO Brain view shows, where the data comes from, and how to clear a closed evidence card.

The CIO Brain is the research layer of the local dashboard at `https://127.0.0.1:8182/`. It reads evidence and records your judgement. It never places an order and never changes a scan, score, gate, or ledger. This page describes code, not live data. For what has been verified live, see [[cio-brain-gaps]].

**Three rules explain most of what you will see:**

1. Missing data shows as Unknown, blank, or a closed card. It is never shown as zero.
2. Pinned evidence must match a reviewed SHA-256 hash and byte count. If it does not, the card closes.
3. Pinned evidence is fixed at `as_of` **2026-12-29**. A refresh does not move that date.

## How it fits together

```mermaid
flowchart LR
  subgraph SRC["Sources on disk"]
    OPS["Scan, portfolio, pending queue, health"]
    BARS["Cached bars, Sharadar, companyfacts"]
    PIN["Pinned evidence: data/eodhd/compact, data/sec, data/cio_evidence"]
    FI["Filing store (Fi* tables)"]
  end
  EDGAR["SEC EDGAR"] -->|"nightly job, off by default"| FI
  PIN --> CHECK{"Path, hash and byte checks"}
  CHECK -->|match| CARDS["Company history, macro, relationship, tail risk, screener"]
  CHECK -->|"missing or changed"| CLOSED["Closed card with a reason"]
  OPS --> BRIEF["CIO briefing"]
  OPS --> INBOX["Decision inbox"]
  FI --> INBOX
  FI --> FILINGS["Filings view"]
  BARS --> DESK["Research Desk"]
  FI --> DESK
  CARDS --> DESK
  INBOX --> REC["decision_records.json (notes only, no orders)"]
```

## The views

| View | Where | What it shows | Data source |
|---|---|---|---|
| CIO briefing | Today, `?screen=operations` | Seven questions: what changed, what matters to the book, what could hurt, what to investigate, pending decisions, what is stale or unverified, what is blocked | Scan summary, portfolio, pending trades, deep health, validation status, and prospective evidence |
| Decision inbox | Today, `&section=inbox` | Up to 24 rows: approvals, then holdings, then last-scan candidates | Saved scan, portfolio, queue, filing events, cached health, your saved decisions |
| Research Desk | `?screen=research` | Desk (brief, company, map, sectors), Book (portfolio, following, screener, earnings, financing), and Tools | Mostly cached bars and saved files |
| Company history | Research, Company | Up to 12 quarters of revenue, operating income and margin, net income, operating cash flow, capex | Pinned SEC companyfacts and submissions |
| Reconciled financials | Research, Company | See the note below | Sharadar and SEC companyfacts, kept separate |
| Macro | Research, Market Terrain | 10-year and 2-year yields, WTI oil, broad dollar; 1, 5 and 20-session changes | Pinned FRED receipts |
| Filing intel | Research, `&section=filings` | Floor screen, filing changes, cited Q&A | SEC EDGAR rows in the local database |

### Notes for each view

**CIO briefing.** `partial` means some feeds failed; the rest are still valid. The quote clock and the health-cache clock are separate, so read both. Opening the page calls `/api/health/deep`, which can probe a Schwab quote.

**Decision inbox.** You can acknowledge, defer, challenge, watch, or pass. `approve` is rejected here and `places_order` is always false. A note needs at least 3 characters. The newest 400 records are kept in `schwab_skill/.runtime/research_desk/decision_records.json`. A row is due for review when it has no decision, or when the scan or a verified filing time is newer than your decision. A filing with only a date does not count as newer.

**Research Desk.** Heatmap and theme data are cached for 45 seconds. An older copy is served, marked stale, while a refresh runs. List views never fetch bars; opening a company file can. Known blanks are listed under `source_gaps`. More detail: [[research-desk]].

**Company history.** It serves **AAPL, NVDA and CVX only**. It uses the first-filed 10-Q and 10-K values. Q4 is the annual figure minus three quarters, and is labelled derived. Conflicting values stay unknown. It is not certified point-in-time data, so do not backtest on it.

**Reconciled financials.** No view in this build has that name. The nearest are company history above and the Company file, which shows Sharadar financials beside a separate SEC-based DCF. The two are never blended or reconciled to each other. See [[companyfacts-pricing]] and [[sharadar-bundle]].

**Macro.** Yield changes are in basis points; oil and dollar changes are in percent. The receipts were retrieved on 2026-12-30 (UTC) and hold the latest vintage, not what was known on each date. They do not stand in for TLT, USO, XLE or UUP.

**Filing intel.** Off until `FILING_INTEL_ENABLED=true`. Live EDGAR reads also need `EDGAR_USER_AGENT`. The bot loop runs it on weekdays at 18:15 CT, with a brief at 07:45 CT. Manual runs are refused from 15:00 to 16:45 CT on weekdays (`blocked_window`). Hosted tenant desks leave filing rows empty by design.

## When a card is closed

Read `status` first, then `reason`. The reason tells you what to fix.

| Status | Meaning |
|---|---|
| `ok` | Every check passed |
| `partial` | Usable, but some names or fields are missing |
| `unavailable` | The source was not found or is not allowed here |
| `invalid` | The request is wrong, for example an unsupported date |
| `rejected` | The source was found but failed a check |
| `BLOCKED_NOT_QUALIFIED` | Evidence was read but does not qualify. For benchmark qualification this is the best possible result |

| Reason | Fix |
|---|---|
| `evidence_dir_unverified`, `snapshot_dir_unverified`, `source_scope_unverified`, `compact_dir_unverified`, `canonical_root_unavailable` | The folder is missing or fails the path check. Restore it, or set its variable below and restart. Use a real folder, not a symlink or junction |
| Any `*_hash_mismatch` or `*_bytes_mismatch` | The file changed after review. Restore the reviewed file, or re-verify it |
| `unreviewed_trusted_source` | The pin manifest has no entry for that ticker. Add all six |
| `reviewed_adapter_hash_mismatch` | Pinned code changed. This needs a code review, not a data fix |
| `tenant_local_reads_forbidden` | Expected on hosted tenants. They never read operator files |
| Inbox returns 404 | The running dashboard is older than the code. Restart it |

A fresh clone has no `data/` folder, so every pinned card is closed. That is correct behaviour.

### `data_refreshed_reverify_required`

A pinned price file no longer matches its reviewed hash, usually because a data refresh rewrote it. **The data may be fine; nobody has reviewed the new version yet.** The relationship study and tail-risk cards set this state in `pin_state`.

The dashboard API currently drops `pin_state` when it rebuilds a closed card. On screen, look for `rejected` with a reason such as `spy_hash_mismatch`; it means the same thing.

## Re-verify the pins

The manifest covers one thing: the relationship study's price files for AAPL, NVDA, CVX, CAT, WMT and SPY.

| Evidence | Can the manifest re-pin it? |
|---|---|
| Relationship study prices | Yes |
| Relationship study `price_jump_flagged.txt` and `cik_map.csv` | No, pinned in code |
| Tail risk, all files | No. Its notice names the manifest, but the code never reads it |
| Company history, macro, benchmark qualification | No, pinned in code |

For a "No" row, restore the reviewed file. Otherwise a developer must update the pins in code, with review.

**1. Find out why the file changed.** Compare it with the reviewed copy. Rows up to 2026-12-29 should match. If old prices moved, find the cause (split, dividend adjustment, vendor correction) before you go on. If you cannot explain the change, restore the old file.

**2. Build a candidate.** Save this outside the repo and run it from the repo root. It does not approve anything.

```python
import hashlib
import json
from pathlib import Path

compact = Path("data/eodhd/compact")
out = Path("data/cio_evidence/reviewed_pins.candidate.json")
pins = {"sha256": {}, "bytes": {}}
for ticker in ("AAPL", "NVDA", "CVX", "CAT", "WMT", "SPY"):
    paths = [compact / d / f"{ticker}{ext}" for d in ("eod", "eod_extra") for ext in (".parquet", ".csv")]
    found = [p for p in paths if p.is_file()]
    if len(found) != 1:
        raise SystemExit(f"{ticker}: expected one price file, found {len(found)}")
    raw = found[0].read_bytes()
    pins["sha256"][ticker] = hashlib.sha256(raw).hexdigest()
    pins["bytes"][ticker] = len(raw)
    print(ticker, found[0], len(raw), pins["sha256"][ticker])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(pins, indent=2), encoding="utf-8")
```

**3. Approve it.** Copy the candidate to `data/eodhd/compact/reviewed_pins.json`. Record who reviewed it, when, and why the data changed.

**4. Reload the relationship study** under Drivers. No restart is needed. The hash error should be gone; if another reason appears, use the table above.

Two traps:

- **The manifest replaces the built-in pins.** It does not merge with them, so include all six tickers.
- **A broken manifest is ignored without a warning.** The built-in pins apply and the mismatch stays. Windows PowerShell 5.1's `-Encoding utf8` adds a byte-order mark that causes exactly this. Use the script above.

To keep the manifest elsewhere, set `TRADINGBOT_COMPACT_PIN_MANIFEST` to its full path and restart. It then takes priority over `reviewed_pins.json`.

## Environment variables

Each variable moves one evidence folder. **None of them relaxes a hash check.** Defaults sit under `data/cio_evidence/`, which git ignores.

| Variable | Default folder | Feeds |
|---|---|---|
| `TRADINGBOT_CIO_MACRO_EVIDENCE_DIR` | `macro_evidence` | Macro |
| `TRADINGBOT_CIO_SCREENER_DIR` | `screener` | Cached screener |
| `TRADINGBOT_CIO_BENCHMARK_QUAL_DIR` | `benchmark_qual` | Benchmark qualification |
| `TRADINGBOT_CIO_INDUSTRY_TR_DIR` | `industry_tr` | Industry total-return evidence |
| `TRADINGBOT_CIO_EVIDENCE_ROOT` | `alpha_evidence` | Data repair readiness |
| `TRADINGBOT_CIO_SPY_BENCHMARK_DIR` | `spy_benchmark` | Data repair readiness |
| `TRADINGBOT_CIO_PRICE_REPAIR_DIR` | `price_repair` | Data repair readiness |
| `TRADINGBOT_CIO_COMPANY_EXPANSION_DIR` | `company_expansion` | Extra company histories, not served yet |
| `TRADINGBOT_CIO_COMPANY_SHARDS_DIR` | `company_shards` | Extra company histories, not served yet |
| `TRADINGBOT_CIO_COMPANY_SHARD_ADAPTER_DIR` | `company_shard_adapter` | Extra company histories, not served yet |

- Set them in `schwab_skill/.env` or the process environment. A non-empty process value wins.
- They are read once at startup, so restart after a change.
- Some loaders refuse paths containing words such as `secret`, `token`, `credential`, or `password`.
- The price cache has no variable. It is always `data/eodhd/compact`.

## Restart safely

**`--dashboard-reload` does not exist in this build.** It is a proposal in `schwab_skill/docs/apex/omega2/84_deployment_safety_architecture.md`. The launcher's `--reload` flag is a different thing: it restarts on every code edit, so do not use it for operations.

A restart ends any scan or local backtest in progress, applies database migrations, and starts the desk clock. Depending on your settings, that clock can start a scan or post to Discord.

1. **Check that nothing is running.** `/api/scan/status?view=summary` should not show a running scan, and `/api/backtest-runs` should list nothing `queued` or `running`. `active_scan.json` should also be absent from `schwab_skill/artifacts/ops_automation/`.
2. **Check for the watchdog.** `run_dashboard_forever.ps1` tests health every 15 seconds and can race a manual restart. Stop it first, or let it do the restart.
3. **Restart** from `schwab_skill/`:

   ```powershell
   python scripts/start_local_dashboard.py --no-pull --no-sync-env
   ```

   These flags skip the git pull and the environment sync. The command still stops the process on 8182 by force. Adding `--no-replace` leaves the old process, and the old code, running.
4. **Verify.** Open `/api/health` first. `started_at` should be new and `revision` should be the commit you expect. Then open the dashboard.

Never use port 8000 for the operator dashboard.

## Related Pages

- [[research-desk]] — Desk tabs, routes, and local files
- [[cio-brain-evidence]] — What was verified on disk
- [[cio-brain-gaps]] — What is still unverified or blocked
- [[companyfacts-pricing]] — How the SEC-based DCF works
- [[sharadar-bundle]] — Fundamentals used in the Company file
- [[local-dashboard-endpoints]] — Local API routes
- [[frontend-route-contract]] — Dashboard URLs and sections
- [[signal-edge-ledger]] — The signed promotion verdict; nothing here changes it

---

*Last compiled: 2026-12-30*
