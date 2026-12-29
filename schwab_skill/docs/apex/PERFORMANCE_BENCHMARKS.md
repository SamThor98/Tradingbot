# Project Apex — performance benchmarks

Date: 2026-12-28. Host: local Windows dashboard at `https://127.0.0.1:8182/`. TLS: local self-signed. Tool: `curl.exe -k` and browser Performance resource timing. Cache: mixed; first boot vs warm noted where observed.

These are measured samples, not guarantees.

## Before wave 1

| Call | Result |
|---|---|
| `GET /api/health` | 200, 1.8 ms, `x-response-time: 1.8ms` |
| `GET /` | 200, 19.9 ms, 213,433 bytes |
| `GET /api/public-config` isolated | 200, 1.090 s |
| `GET /api/health/deep` isolated | 200, 4.424 s |
| `GET /api/status` isolated | 200, 11.513 s under earlier contention; later 1.079 s |
| `GET /api/job-heartbeat` | timeout at 20.012 s during contention; 3.632 s isolated |
| `GET /api/pending-trades?status=pending&sort=newest` | 200, 1.196 s during contention |
| Browser Today boot | DOMContentLoaded 5859 ms; 156 resources; `/api/public-config` 5637 ms; `/api/job-heartbeat` 9268 ms |

Python `build_job_heartbeat` on the live skill dir: 0.600 s before the single-pass change. Scheduler logs include multi-megabyte tails (`main_scheduler_2026-12-25.log` 6,972,919 bytes).

## Warm baseline after restart (1 warmup + 5 samples)

Measured by the latency worker with `curl.exe -k`. p95 on five samples equals the sample max.

| Endpoint | HTTP | size | p50 (s) | p95 (s) |
|---|---|---:|---:|---:|
| `GET /` | 200 | 213433 | 0.017 | 0.019 |
| `GET /api/health` | 200 | 127 | 0.014 | 0.015 |
| `GET /api/public-config` | 200 | 680 | 0.014 | 0.015 |
| `GET /api/health/deep` | 200 | ~2006 | 0.657 | 0.896 |
| `GET /api/status` | 200 | 11542 | 0.024 | 0.024 |
| `GET /api/scan/status` | 200 | 20228 | 0.020 | 0.025 |
| `GET /api/pending-trades` | 200 | 10547 | 0.019 | 0.020 |
| `GET /api/portfolio` | 200 | 5558 | 0.667 | 0.749 |
| `GET /api/scan-catalog` | 200 | 18355 | 0.014 | 0.015 |
| `GET /api/decision-dashboard` | 200 | 9756 | 0.282 | 0.308 |
| `GET /api/position-intel` | 200 | 3504 | 0.015 | 0.016 |
| `GET /api/backtest-hub` | 200 | 423007 | 1.230 | 4.949 |

`GET /api/pending` and `GET /api/account` returned 404. Nearby live route is `/api/pending-trades`. `/api/position-intel` warmup was 9.983 s, then cache hits ~15 ms. HTML requests Google Fonts and unpkg `lightweight-charts`.

## After wave 1

| Call | Result |
|---|---|
| Heartbeat Python rebuild | 0.566 s |
| `GET /api/job-heartbeat` after restart | 2.739 s |
| `GET /api/status` after restart | 0.249 s |
| `GET /api/public-config` after restart | 0.064 s |
| Warm `/api/status` in server logs | ~10 ms |
| Browser `/api/status` on Today reload | 120 ms |
| Browser `/api/health/deep` on one reload | 20,622 ms |
| Browser `/api/government-news` on one reload | 25,071 ms |

## Targets vs evidence

Cached navigation p95 < 100 ms: **not met**. Tab switches still wait on panel fetches.

Initial usable page ~1–1.5 s: **not met**. Today still waits on health/deep.

`/api/status` warm reads: **improved**, now often near the 100 ms cached-read target after restart.

Correctness was not traded for speed. Blocked-scan labeling is independent of latency.
