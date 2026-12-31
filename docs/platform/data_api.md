# Platform data API

Free public market-data streams for the research platform. Every payload carries `status`, `as_of`, `source`, and `retrieved_at`. Missing cache returns `status: "no_data_yet"` and `message: "no data yet"`. Numbers are never invented.

Dashboard GET routes read the local cache only. They do not fetch FINRA, SEC, or FRED.

Cache directory: `TRADINGBOT_PLATFORM_DATA_DIR` (default `~/.tradingbot/platform_data`). `PLATFORM_DATA_ALLOW_FETCH` gates the refresh script, not dashboard reads.

Refresh: `python scripts/refresh_platform_mktdata.py --as-of YYYY-MM-DD --tickers AAPL,MSFT`

## Short interest

Source: FINRA twice-monthly equity short interest files  
`https://cdn.finra.org/equity/otcmarket/biweekly/shrtYYYYMMDD.csv`

| Route | Purpose |
| --- | --- |
| `GET /api/data/short-interest/{symbol}?as_of=` | Latest settlement on or before `as_of` |
| `GET /api/data/short-interest-movers?as_of=&limit=` | Biggest share declines and increases vs the prior period |

Symbol payload (`data`):

- `symbol`, `settlement_date`, `prior_settlement_date`
- `row.short_interest`, `row.previous_short_interest`, `row.average_daily_volume`
- `row.days_to_cover` and `row.days_to_cover_source` (`finra_file`, `finra_adv`, or `local_bar_cache`)
- `row.change_shares`, `row.change_percent`

Movers payload: `increases[]`, `declines[]`, `universe_size`, `settlement_date`.

Point-in-time rule: a settlement date after `as_of` is withheld.

## Earnings calendar

Source: SEC EDGAR submissions, 8-K Item 2.02. User-Agent `Sam Thoresen samthoresen1@gmail.com`, 6 requests/second.

| Route | Purpose |
| --- | --- |
| `GET /api/data/earnings/{symbol}?as_of=` | Confirmed Item 2.02 history plus the next date |
| `GET /api/data/earnings-upcoming?as_of=` | Upcoming list for cached / covered names |

- `history[]`: `{date, status: "confirmed", accession, accepted_at}`
- `next_earnings_date`, `next_earnings_status` (`confirmed` or `estimated`)
- `next_earnings_label`: the date, or `"YYYY-MM-DD est."` until a later Item 2.02 confirms it
- Covered CIO names also merge confirmed dates from the existing research-desk calendar

The next date is last year's Item 2.02 day plus 364 days, rolled off weekends. It stays labeled `est.` until confirmed.

## Macro supplement

Extends the existing macro view. Does not replace `/api/research-desk/macro-canonical` (BEA GDP, PCE, G.17, ECI, JOLTS) or the pinned FRED receipts DGS10, DGS2, DCOILWTICO, DTWEXBGS.

`GET /api/data/macro?as_of=`

Series (public FRED CSV, no key required):

| Id | Slot |
| --- | --- |
| `T10Y2Y` | yield curve (10y-2y) |
| `BAMLH0A0HYM2` | high-yield credit spread |
| `INDPRO` | industrial production (ISM PMI/`NAPM` is discontinued on FRED) |
| `ICSA` | initial claims |
| `DTWEXBGS` | dollar index |

Each series row: `id`, `label`, `level`, `observation_date`, `status`, `source_url`. Observations after `as_of` are withheld. Vintage is `latest_vintage_non_pit`.

## Sector / industry relative strength

`GET /api/data/sector-strength?as_of=`

Computed from the local daily bar cache. Groups are 2-digit SIC. SIC comes from Filing Intelligence when present, otherwise the local fallback map. This is separate from the SPDR ETF heatmap at `/api/sectors`.

Each group:

- `sic2`, `label`, `members`, `member_count`
- `return_1m` / `return_3m` / `return_6m` (21 / 63 / 126 sessions)
- `rs_1m` / `rs_3m` / `rs_6m` versus SPY
- `rank_1m` / `rank_3m` / `rank_6m`

Fails closed when SPY bars or group history are missing.

## Tenant mode

SaaS tenant routes return `status: "unavailable"`, `reason: "tenant_local_reads_forbidden"` and do not read the operator cache.
