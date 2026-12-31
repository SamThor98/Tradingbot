# Driver Studies coverage expansion — measured gap matrix

Date: 2026-12-30. Status: **STAGED ONLY**. Independent review required before any swap.

Sibling: `D:/TradingBot_cio_driver_coverage_expansion_20261230`.

Parent sealed combined-final `D:/TradingBot_cio_evidence_clock_combined_final_20261230` was read only. Its `RELEASE_REPORT.md` remains `6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281` / 4752. Manifest remains `ed1027597c4de88b8d6a800e3c4c49a8a7c6f845f5f5237e98a9ad2adc284b38` / 8039.

No live 8182/8183/8000. No repo, serving, `.env`, Schwab, provider, capture, orders, scanner, scoring, gates, plugin, scheduler, git, or spend. Repo `driverStudies.js` remains `b8d1a83ac4bcf5217406dc24289cb20bf5e5306ee8df18bb12dcf2f714243547` / 57997.

## Feature

Drivers now shows a measured missing-coverage matrix on the existing study card. Source coverage stays **partial 22/28**. The six missing allowlist ETFs are **USO, GLD, SLV, TLT, HYG, UUP**.

Authorized local stores searched, read-only:

- `D:/TradingBot/data/eodhd/compact/eod`
- `D:/TradingBot/data/eodhd/compact/eod_extra`
- `D:/TradingBot/data/eodhd/us_all/compact`
- `D:/TradingBot/data/eodhd/us_all/eod`
- `D:/TradingBot/price_cache`

None of the six ETF files is present. `filled_from_new_source` is **0**. No bars were invented. No substitute OLS was run. Coefficients, sample counts, and uncertainty stay **Unknown**.

## Per-driver gaps

| Driver | Why missing | Distinct stored series, not used | Minimum evidence |
|---|---|---|---|
| USO | ETF file absent from all five stores | FRED `DCOILWTICO` last obs **2026-12-22**, sha `1b4db0c0625f92c0de1962c032c6eb731e10eaf769d8448a936f136dbb9c77ff`. Local `WTI.parquet` sha `9f0e0d7e7f6b3f60041fc91f687bbc7727a60bcb05a27e7de2a393f86a1fdb10` is equity, not crude. Current study driver remains **XLE**. | Local USO daily split-adjusted close bars through cutoff **2026-12-29**, identified as the USO ETF, consecutive with the SPY session calendar, USD, no forward fill |
| GLD | ETF file absent; no gold spot stored | none | Same bar contract for GLD |
| SLV | ETF file absent; no silver spot stored | none | Same bar contract for SLV |
| TLT | ETF file absent | FRED `DGS10` last obs **2026-12-28**, sha `015e86dde480d11c47e969556da4707e626f0f81b47e75a96b80008bc17b6531`. `DGS2` is also a yield print | Same bar contract for TLT |
| HYG | ETF file absent | none. XLF is a financial-equity basket | Same bar contract for HYG |
| UUP | ETF file absent | FRED `DTWEXBGS` last obs **2026-12-24**, sha `ad8ee2432a4d5b1c81def1b571d2d7707114e5469ac6ec082214f98d9067fff1` | Same bar contract for UUP |

The unchanged 22 were not retested beyond confirming the live study still returns five measured names **CVX / XOM / CAT / GE / WMT** versus XLE, `uso_present` false, cutoff **2026-12-29**. No causal or alpha claim.

## Tests

`python test_driver_coverage_gaps.py`: PASS. Unit gap matrix, GET summary ASGI, source coverage still 22/28, POST 405, overlay JS contains `driverGapMatrix`.

`python -m ruff check driver_coverage_gaps.py test_driver_coverage_gaps.py`: PASS.

`node test_driver_coverage_ui.mjs`: PASS 4. Ephemeral loopback, not 8182/8183/8000. Drivers 390/1440 light/dark: heading **Missing driver coverage 22/28**, six gap ids, USO Unknown + DCOILWTICO, five measured tickers, no horizontal overflow. 1440 shows all six cards unclipped. 390 shows the full USO card; remaining cards continue below the fold.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| parent `RELEASE_REPORT.md` unchanged | `6317f51b517117de0ec614cafbc87c3b7f0c12f10cb1f0dc7bb0be596b2de281` | 4752 |
| `MERGE_PATCH.diff` | `0bb0d85a532923a63a1bacaefb15c0d583e4e38636bae40370661e5a67d90f3c` | 28549 |
| child `preview_app.py` | `edf1b9973f342276602f944c5c77c6289961c81a1b1b36195ea16bd24d04a95e` | 32633 |
| child `preview.css` | `357fd7ac58a54688643c80ec032fb70046b8d07e7356ce2a0ba87ebcc7b11ec5` | 26567 |
| child `driverStudies.js` | `8e95303b59d013d250e7984eb9156c3a825f3cfe263daff51dfb7c942b1c1e99` | 59739 |
| `driver_coverage_gaps.py` | `068a464ad313050f7bbd8cc5ab3e5a3c86a8f092ef7ba1d7088e4e7135e98c23` | 9371 |
| `researchSourceCoverage.js` unchanged | `b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad` | 22477 |
| `operatorBrief.js` unchanged | `6eb46b1da7b3b2d23604191f579162e18d47ac033889216eb59668b78202cee5` | 39782 |

## Ledger / gate (quoted from disk)

- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review of this sibling. No swap.
