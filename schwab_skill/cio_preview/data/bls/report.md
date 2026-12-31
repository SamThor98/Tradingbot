# CPI-U SA pinned BLS receipt report

Isolated root: `C:\Users\stton\TradingBot_laptop_macro_inflation_20261230`

## Fetch

One official BLS public API POST to `https://api.bls.gov/publicAPI/v2/timeseries/data/` with series `CUSR0000SA0` and `CUSR0000SA0L1E`, startyear 2024, endyear 2026, no registration key, timeout 20s, no retries, no redirects, no proxies.

- Attempt started UTC: `2026-12-30T19:05:28.833198Z`
- Retrieval UTC: `2026-12-30T19:05:29.185434Z`
- HTTP status: 200
- BLS status: `REQUEST_SUCCEEDED`
- Network was not retried after the CRLF transport finding.

## Transport recovery

On-disk receipt files were mutated to CRLF after the original LF write. Existing files were preserved as transported variants. Recovered original LF bytes were written add-only in binary and independently rehashed.

Original recovered pins:

| File | Length | SHA-256 |
|---|---:|---|
| recovered raw | 6503 | `7374f5a7db1b6f3120fa54718b8f43a6cedd7f992c24ca6365264a9c3412a1fa` |
| recovered receipt | 1276 | `7a1f5067502c4ea4ce1a17ffd2fd3116f0c63d057dd2236e8f8223740f4dc151` |
| recovered attempt | 683 | `ac634eb3780bd6b11387ea1ce89492e65e8104b0a172afe7afebca682154c5e1` |

Transported variant pins:

| File | Length | SHA-256 |
|---|---:|---|
| transported raw | 6507 | `c18174666bc7657d5218fa52ff59f168e6e167c8cf44766ff3e7e7a9f6061682` |
| transported receipt | 1312 | `cb6a6430e1ffca378188ff41eb47b51036b16f13ba0fb1d402bac1e1b36f9023` |
| transported attempt | 703 | `07c30d7036118daa2aa840bb9c4a0af3d5cdcf86b51c4f4b6be1422e779d034c` |

Validator loads recovered exact bytes and checks hardcoded original hashes. It does not normalize CRLF on load. Transported variants are pinned separately and rejected as originals.

## Observations

Cutoff: 2026-12-29. Vintage: latest retrieved after cutoff; not PIT/as-known-at-cutoff.

The pinned payload does not state a base period, so levels are labeled **index**.

Matched periods: 35 (2024-01 through 2026-11). Valid paired months with finite positive index: 34. October 2025 is source-missing for both series (`-`, footnote X: data unavailable due to the 2025 lapse in appropriations). No fill. No M13. No annualization.

Latest paired month 2026-11:

- All items SA index: 337.196
- Core ex food/energy SA index: 340.732
- All items MoM: 100 × (337.196 / 337.476 − 1) = −0.0830%
- Core MoM: 100 × (340.732 / 339.900 − 1) = 0.2448%
- All items YoY: 100 × (337.196 / 325.063 − 1) = 3.7325%
- Core YoY: 100 × (340.732 / 331.043 − 1) = 2.9268%

2026-10 YoY is missing because lag-12 denominator period 2025-10 is missing. 2025-11 MoM is missing because prior calendar month 2025-10 is missing. Published and revision clocks are unknown; they are not present in the payload.

## Tests

`python tests\test_cpi_readonly.py`: 13 tests, OK. Tests are read-only.

## Scope

No second network request. No browser. No Git. HTML/CSS module uses only pinned recovered receipt data.
