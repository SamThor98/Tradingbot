---
source: Brain/Strategies/Forensic Accounting.md (retired 2026-12-21; content merged here, see git history)
created: 2026-04-13
updated: 2026-12-21
tags: [strategy, fundamentals, risk]
---

# Forensic Accounting

> Financial health checks flagging accounting irregularities or distress before entry.

## Checks

| Metric | Env Var | Default | Flag |
|--------|---------|---------|------|
| Sloan Ratio | `FORENSIC_SLOAN_MAX` | 0.10 | Accrual risk above threshold |
| Beneish M-Score | `FORENSIC_BENEISH_MAX` | -1.78 | Manipulation above threshold |
| Altman Z-Score | `FORENSIC_ALTMAN_MIN` | 1.80 | Distress below threshold |

## Filter Modes

| Mode | Behavior |
|------|----------|
| `off` | Disabled |
| `shadow` | Diagnostics only (default) |
| `soft` | Add forensic flags as quality reasons but do not hard block |
| `hard` | Block entries with forensic flags |

Forensic flags only drop names through `_quality_mode_should_filter()` in `signal_scanner.py`, which returns early when `QUALITY_GATES_MODE` is `off` or `shadow`. See [[quality-gates]].

## Configuration

| Env Var | Default | Description |
|---------|---------|-------------|
| `FORENSIC_ENABLED` | true | Enable forensic enrichment |
| `FORENSIC_FILTER_MODE` | shadow | Filter mode |
| `FORENSIC_CACHE_HOURS` | 24.0 | Cache TTL for forensic snapshots |

Research dossier and decision-card notes may overlay Sloan / Beneish / Altman from Sharadar ART when coverage is enough (`data_lineage` includes `sharadar_art`). The live scanner path in `forensic_accounting.py` and `FORENSIC_FILTER_MODE` stay on yfinance. See [[sharadar-bundle]].

## Related Pages

- [[signal-scanner]] — forensic flags in quality gates
- [[quality-gates]] — forensic results feed weak reasons
- [[feature-flags]] — `FORENSIC_ENABLED`, `FORENSIC_FILTER_MODE`
- [[sharadar-bundle]] — research overlay from ART; scanner path unchanged

---

*Last compiled: 2026-12-21*
