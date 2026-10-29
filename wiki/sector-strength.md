---
source: Brain/Strategies/Sector Strength.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-29
tags: [strategy, sector]
---

# Sector Strength

> Relative sector performance filter preferring stocks in sectors outperforming SPY.

## Rationale

Stocks in strong sectors have institutional tailwinds. Trading with the sector trend improves the probability that a technical setup follows through.

## How It Works

1. `get_sector_heatmap()` in `sector_strength.py` computes relative performance of sector ETFs vs SPY (Schwab, yfinance fallback); ticker sector is resolved via yfinance
2. Scanner checks if stock's sector is "winning"
3. Scanner Stage A applies `SCAN_SECTOR_GATE_MODE`: `shadow` (default) keeps the name, applies a score penalty, and counts `stage_a_sector_would_filter`; `hard` rejects unresolved or underperforming sectors
4. At order time, `execution.py` blocks a BUY outside a winning sector when `SECTOR_FILTER_ENABLED=true` (default), and blocks the trade if the sector check itself errors

## Configuration

| Env Var | Default | Description |
|---------|---------|-------------|
| `SCAN_SECTOR_GATE_MODE` | `shadow` | Stage A sector gate (`hard` / `shadow`) |
| `SECTOR_FILTER_ENABLED` | `true` | Pre-order winning-sector check in `execution.py` |
| `MAX_SECTOR_ACCOUNT_FRACTION` | `0` (disabled) | Max account fraction in one sector ETF bucket |

## Sector Map Overrides

Yahoo sector names are translated to Select Sector SPDRs in `SECTOR_TO_ETF`. That table matches `main`: yfinance's singular `Consumer Defensive` label stays unresolved while the mode is `off`. `consumer staples` and `consumer defensives` still map to XLP.

Ticker-level sponsor membership is `schwab_skill/data/sector_map_overrides.json`. It is a point-in-time classification as of 2026-10-27 (Select Sector SPDRs, plus iShares IJH and IJR), not a historical sector map. `SECTOR_MAP_OVERRIDE_MODE` follows [[plugin-modes]]:

- `off` (default) — the scan keeps the yfinance ETF, including unresolved `Consumer Defensive`
- `shadow` — the scan still keeps the yfinance ETF and records `sector_map_override_disagree` (holdings mismatch, or `Consumer Defensive` → XLP)
- `live` — listed tickers use the sponsor ETF (UBER → XLI, CACI → XLI, SONO → XLY). Unlisted `Consumer Defensive` names use XLP

The override is applied at read time and is not written into `.sector_map_cache.json` as the resolved ETF, so turning the mode back to `off` restores the yfinance mapping. An audit of tracked watchlist names is `schwab_skill/data/sector_map_override_audit.md`. The operator's local `.sector_map_cache.json` is not in this repo and still needs the same check.

## Sector Exposure Guard

`MAX_SECTOR_ACCOUNT_FRACTION` in [[guardrails]] caps portfolio allocation to a single sector ETF bucket, preventing concentration risk. Set to 0 to disable. Uses yfinance-backed sector mapping (cached).

## Dashboard

`GET /api/sectors` returns the sector heatmap data, rendered as a sector breakdown with relative strength indicators. `GET /api/theme-stage2` shows Stage 2 for each of those ETFs without changing the check.

## Related Pages

- [[signal-scanner]] — sector gate in Stage A
- [[guardrails]] — sector fraction cap
- [[scanner-tunables]] — `SECTOR_FILTER_ENABLED`
- [[theme-baskets]] — theme ticker map, separate from the sector ETF filter
- [[plugin-modes]] — `SECTOR_MAP_OVERRIDE_MODE`
- [[plugin-modes-config]] — env var default for the override mode

---

*Last compiled: 2026-12-29*
