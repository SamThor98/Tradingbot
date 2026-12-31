# Source clock label final — Sources age-policy wording only

Date: 2026-12-30. Status: **STAGED ONLY**. Independent review required before any swap.

Sibling: `D:/TradingBot_cio_source_clock_label_final_20261230`.

Parent sealed clock final `D:/TradingBot_cio_source_session_clock_final_20261230` was read only. Its `RELEASE_REPORT.md` remains `5f627e36e95368df241123b5c87efab65de2d2b5bcff58a0853203f4906dd3c0` / 3876. No live 8182/8183/8000. No repo, `.env`, broker, orders, scanner, scoring, exits, gates, ledger, plugin, git, provider, or spend changes. Backend calendar and coverage overlay bytes are unchanged.

## HOLD

Independent UI review found `researchSourceCoverage.js` labeled aggregate stale as “older than expected completed session,” which is false for SEC and earnings wall-date rows. Every source card also showed expected completed session, including wall-date rows.

## Fix

Only `researchSourceCoverage.js` runtime bytes changed.

- Aggregate stale hint is now **source-specific age policies**.
- Expected completed session detail renders only when `freshness_policy === "expected_completed_session"`.
- Wall-date and other rows keep last bar/filed, as-of, and status.

No data, status, count, or promotion changes.

## Evidence

Live source coverage remains **stale 5 / partial 9 / ok 2** of 16, expected session **2026-12-29**.

UI on ephemeral loopback, not 8182/8183/8000: Sources 390/1440 light/dark show the new stale hint with no overflow or KPI clip. Earnings and SEC cards omit expected session; compact daily-bar cards still show it.

Optional offline ASGI timing, backend unchanged: cold **825.951 ms**, warm **5.872 ms**.

## Pins

| File | SHA-256 | Bytes |
|---|---|---|
| parent `RELEASE_REPORT.md` unchanged | `5f627e36e95368df241123b5c87efab65de2d2b5bcff58a0853203f4906dd3c0` | 3876 |
| parent `researchSourceCoverage.js` | `1a6ae34e0e822949dd208f84115143f89a8ab30884f9c0f34e654e714847d57b` | 22417 |
| child `researchSourceCoverage.js` | `b533296c1730db1147dd0fbf3de440eab258d96a385141ff37eef548f5224aad` | 22477 |
| `preview.css` unchanged | `27d1fb3f22b90965351e2b032ace36e135d9a38fe1b534c73d52c8678d79008f` | 26137 |
| `nyse_session_clock.py` unchanged | `8b156144b29cfffd79fd8995d14869074fa6855e68bd23058a8945aff989bdc5` | 11331 |
| `research_source_coverage_session.py` unchanged | `6286cafd6c93934b2c8c2978d87070878b34e29138966879e88fe22596ea05e5` | 14636 |

## Ledger / gate (quoted from disk)

- `signal_edge_ledger.json` SHA `3865ace828089486656c147bdd78f29a16cda41f7534e2742843621aa2dcb3be`, `plugin_live: regime_v2_only`
- `phase1_progress_signal_gate.json` SHA `9790c9b4f2f7f4d6605dc61454b31ab7155fe6c8b1edbb138d7c12926716d31f`, `control_legacy` PF mean **1.089** / worst era **0.903**

## Next

Independent review of this sibling. No swap.
