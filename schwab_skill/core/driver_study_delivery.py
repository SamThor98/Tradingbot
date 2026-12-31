"""Interactive delivery for driver-study and industry-study payloads.

Pure helpers. Deep-copy the service JSON, map it onto the UI contract,
and shrink rolling charts plus duplicated industry month books for the
default GET summary. The original full payload stays available for an
explicit ``view=full`` export. Unknown stays unknown. A stored zero
stays zero. Tenant and error envelopes gain no private artifacts.
"""

from __future__ import annotations

import copy
import json
import logging
import math
from typing import Any

LOG = logging.getLogger(__name__)

ROLLING_DISPLAY_CAP = 320
DOWNSAMPLE_METHOD = "endpoint_bucket_minmax_coefficient_and_interval_extremes"
IDENTITY_METHOD = "none"
DELIVERY_VIEW_SUMMARY = "summary"
DELIVERY_VIEW_FULL = "full"
RESTRICTED_STATUSES = frozenset({"unavailable", "invalid", "error", "failed"})

CHART_LABEL_SAMPLED = (
    "Interactive chart shows {display_count} of {full_count} rolling windows "
    "using {method}. Raw full export is available. Not all points are shown."
)
CHART_LABEL_COMPLETE = (
    "Interactive chart shows {display_count} of {full_count} rolling windows. Raw full export is available."
)


def payload_utf8_bytes(payload: Any) -> int:
    """Return decoded JSON size using the same default encoding as the smoke fixtures."""
    return len(json.dumps(payload, default=str).encode("utf-8"))


def full_driver_study_export(payload: Any) -> Any:
    """Deep copy of the untouched driver-study payload for explicit full export."""
    return copy.deepcopy(payload)


def full_industry_study_export(payload: Any) -> Any:
    """Deep copy of the untouched industry-study payload for explicit full export."""
    return copy.deepcopy(payload)


def deliver_driver_study_payload(payload: Any, *, view: str = DELIVERY_VIEW_SUMMARY) -> Any:
    """Default summary compact, or untouched full export when ``view=full``."""
    if str(view or DELIVERY_VIEW_SUMMARY).strip().lower() == DELIVERY_VIEW_FULL:
        return full_driver_study_export(payload)
    return compact_driver_study_payload(payload)


def deliver_industry_study_payload(payload: Any, *, view: str = DELIVERY_VIEW_SUMMARY) -> Any:
    """Default summary compact, or untouched full export when ``view=full``."""
    if str(view or DELIVERY_VIEW_SUMMARY).strip().lower() == DELIVERY_VIEW_FULL:
        return full_industry_study_export(payload)
    return compact_industry_study_payload(payload)


def compact_driver_study_payload(payload: Any) -> dict[str, Any]:
    """Map a driver-study payload to the interactive UI contract without mutating input."""
    if not isinstance(payload, dict):
        return _invalid_delivery("driver_studies", "payload_not_object")
    compact = copy.deepcopy(payload)
    if _is_restricted(compact):
        return _restrict_delivery(compact, kind="driver_studies")
    compact = _map_driver_ui_contract(compact)
    exposures = compact.get("exposures")
    sampled_any = False
    if isinstance(exposures, list):
        mapped_rows: list[Any] = []
        for row in exposures:
            if not isinstance(row, dict):
                mapped_rows.append(row)
                continue
            mapped_rows.append(_compact_exposure(row))
            display = mapped_rows[-1]
            if isinstance(display, dict) and display.get("rolling_display_count") != display.get("rolling_full_count"):
                sampled_any = True
        compact["exposures"] = mapped_rows
    compact["delivery"] = _delivery_block(
        view=DELIVERY_VIEW_SUMMARY,
        sampled=sampled_any,
        full_export_available=True,
    )
    LOG.debug("Compact driver-study delivery sampled=%s exposures=%s", sampled_any, len(compact.get("exposures") or []))
    compute = compact.get("compute")
    if isinstance(compute, dict) and sampled_any:
        compute["rolling_exported"] = "display_sampled"
        compute["rolling_full_export"] = "full"
    if sampled_any:
        caveats = compact.get("caveats")
        note = (
            "Interactive rolling charts are a deterministic display sample. Raw full export keeps every stored window."
        )
        if isinstance(caveats, list) and note not in caveats:
            caveats.append(note)
        elif caveats is None:
            compact["caveats"] = [note]
    return compact


def compact_industry_study_payload(payload: Any) -> dict[str, Any]:
    """Map an industry-study payload to the interactive UI contract without mutating input."""
    if not isinstance(payload, dict):
        return _invalid_delivery("industry_study", "payload_not_object")
    compact = copy.deepcopy(payload)
    if _is_restricted(compact):
        return _restrict_delivery(compact, kind="industry_study")
    compact = _map_industry_ui_contract(compact)
    nested = compact.get("industry")
    if isinstance(nested, dict) and nested is not compact:
        _map_industry_ui_contract(nested)
    _canonicalize_industry_ui_result(compact)
    _empty_all_industry_month_books(compact)
    compact["delivery"] = _delivery_block(
        view=DELIVERY_VIEW_SUMMARY,
        sampled=False,
        full_export_available=True,
        holdings_omitted=True,
    )
    caveats = compact.get("caveats")
    note = (
        "Interactive industry payload keeps exact metrics and the equity curve. "
        "Duplicated monthly books are omitted here. Raw full export keeps the monthly book and weights."
    )
    if isinstance(caveats, list) and note not in caveats:
        caveats.append(note)
    nested_caveats = nested.get("caveats") if isinstance(nested, dict) else None
    if isinstance(nested_caveats, list) and note not in nested_caveats:
        nested_caveats.append(note)
    return compact


def downsample_rolling_windows(
    rows: Any,
    *,
    cap: int = ROLLING_DISPLAY_CAP,
) -> dict[str, Any]:
    """Deterministic rolling display sample. Does not mutate ``rows``."""
    source = [copy.deepcopy(row) for row in rows] if isinstance(rows, list) else []
    indexed = [(idx, row) for idx, row in enumerate(source) if isinstance(row, dict)]
    indexed.sort(key=lambda item: _rolling_sort_key(item[1], item[0]))
    ordered = [row for _, row in indexed]
    full_count = len(ordered)
    limit = cap if isinstance(cap, int) and cap > 0 else ROLLING_DISPLAY_CAP
    if full_count <= limit:
        display = ordered
        method = IDENTITY_METHOD
    else:
        display = _sample_rolling(ordered, limit)
        method = DOWNSAMPLE_METHOD
    display_count = len(display)
    sampled = display_count != full_count
    label = (CHART_LABEL_SAMPLED if sampled else CHART_LABEL_COMPLETE).format(
        display_count=display_count,
        full_count=full_count,
        method=method,
    )
    return {
        "rolling": display,
        "full_count": full_count,
        "display_count": display_count,
        "downsample_method": method,
        "chart_label": label,
        "sampled": sampled,
    }


def _compact_exposure(row: dict[str, Any]) -> dict[str, Any]:
    mapped = _map_exposure_ui_contract(row)
    sample = downsample_rolling_windows(mapped.get("rolling"))
    mapped["rolling"] = sample["rolling"]
    mapped["rolling_full_count"] = sample["full_count"]
    mapped["rolling_display_count"] = sample["display_count"]
    mapped["rolling_downsample_method"] = sample["downsample_method"]
    mapped["full_count"] = sample["full_count"]
    mapped["display_count"] = sample["display_count"]
    mapped["downsample_method"] = sample["downsample_method"]
    mapped["rolling_chart_label"] = sample["chart_label"]
    mapped["chart_label"] = sample["chart_label"]
    mapped["rolling_n"] = sample["full_count"]
    mapped["rolling_complete"] = not sample["sampled"]
    mapped["rolling_full_export_available"] = True
    return mapped


def _sample_rolling(ordered: list[dict[str, Any]], cap: int) -> list[dict[str, Any]]:
    n = len(ordered)
    keep: set[int] = {0, n - 1}
    interior = list(range(1, n - 1))
    if not interior:
        return [ordered[i] for i in sorted(keep)]
    max_buckets = max(1, (cap - 2) // 4)
    bucket_count = min(len(interior), max_buckets)
    for bucket in _split_buckets(interior, bucket_count):
        keep.update(_bucket_extreme_indices(ordered, bucket))
    selected = sorted(keep)
    if len(selected) > cap:
        selected = _trim_selected(selected, cap)
    return [ordered[i] for i in selected]


def _split_buckets(indices: list[int], bucket_count: int) -> list[list[int]]:
    if bucket_count <= 0 or not indices:
        return []
    buckets: list[list[int]] = []
    total = len(indices)
    for bucket_i in range(bucket_count):
        start = (bucket_i * total) // bucket_count
        end = ((bucket_i + 1) * total) // bucket_count
        if start < end:
            buckets.append(indices[start:end])
    return buckets


def _bucket_extreme_indices(ordered: list[dict[str, Any]], bucket: list[int]) -> set[int]:
    picks: set[int] = set()
    coef_idx = _extreme_index(ordered, bucket, _coefficient, want_min=True)
    if coef_idx is not None:
        picks.add(coef_idx)
    coef_idx = _extreme_index(ordered, bucket, _coefficient, want_min=False)
    if coef_idx is not None:
        picks.add(coef_idx)
    low_idx = _extreme_index(ordered, bucket, _ci_low, want_min=True)
    if low_idx is not None:
        picks.add(low_idx)
    high_idx = _extreme_index(ordered, bucket, _ci_high, want_min=False)
    if high_idx is not None:
        picks.add(high_idx)
    if not picks and bucket:
        picks.add(bucket[0])
        picks.add(bucket[-1])
    return picks


def _extreme_index(
    ordered: list[dict[str, Any]],
    bucket: list[int],
    reader: Any,
    *,
    want_min: bool,
) -> int | None:
    best_idx: int | None = None
    best_val: float | None = None
    for idx in bucket:
        value = reader(ordered[idx])
        if value is None:
            continue
        if best_val is None or best_idx is None:
            best_idx = idx
            best_val = value
            continue
        if want_min and (value < best_val or (value == best_val and idx < best_idx)):
            best_idx = idx
            best_val = value
        elif not want_min and (value > best_val or (value == best_val and idx < best_idx)):
            best_idx = idx
            best_val = value
    return best_idx


def _trim_selected(selected: list[int], cap: int) -> list[int]:
    if len(selected) <= cap:
        return selected
    ends = {selected[0], selected[-1]}
    interior = [idx for idx in selected if idx not in ends]
    budget = max(0, cap - len(ends))
    if budget >= len(interior):
        kept = interior
    elif budget == 0:
        kept = []
    else:
        step = len(interior) / budget
        kept = [interior[min(len(interior) - 1, int(i * step))] for i in range(budget)]
        kept = sorted(set(kept))
        cursor = 0
        while len(kept) < budget and cursor < len(interior):
            if interior[cursor] not in kept:
                kept.append(interior[cursor])
            cursor += 1
        kept = sorted(kept)[:budget]
    return sorted(ends.union(kept))


def _map_driver_ui_contract(payload: dict[str, Any]) -> dict[str, Any]:
    exposures = payload.get("exposures")
    if isinstance(exposures, list):
        payload["exposures"] = [_map_exposure_ui_contract(row) if isinstance(row, dict) else row for row in exposures]
    return payload


def _map_exposure_ui_contract(row: dict[str, Any]) -> dict[str, Any]:
    mapped = row
    _alias(mapped, "coefficient", "exposure_per_1pct")
    _alias(mapped, "exposure_per_1pct", "coefficient")
    _alias(mapped, "ci_low", "ci95_low")
    _alias(mapped, "ci_high", "ci95_high")
    _alias(mapped, "ci95_low", "ci_low")
    _alias(mapped, "ci95_high", "ci_high")
    _alias(mapped, "partial_r2", "residual_variance_explained")
    _alias(mapped, "residual_variance_explained", "partial_r2")
    holdout = mapped.get("holdout")
    if isinstance(holdout, dict):
        _alias(holdout, "rmse", "rmse_lagged_driver")
        _alias(holdout, "baseline_rmse", "rmse_baseline")
        _alias(holdout, "n", "n_test")
        _alias(holdout, "start", "test_start")
        _alias(holdout, "end", "test_end")
    rolling = mapped.get("rolling")
    if isinstance(rolling, list):
        mapped["rolling"] = [_map_rolling_ui_contract(point) if isinstance(point, dict) else point for point in rolling]
    return mapped


def _map_rolling_ui_contract(point: dict[str, Any]) -> dict[str, Any]:
    mapped = point
    _alias(mapped, "coefficient", "exposure_per_1pct")
    _alias(mapped, "exposure_per_1pct", "coefficient")
    _alias(mapped, "ci_low", "ci95_low")
    _alias(mapped, "ci_high", "ci95_high")
    _alias(mapped, "ci95_low", "ci_low")
    _alias(mapped, "ci95_high", "ci_high")
    return mapped


def _map_industry_ui_contract(payload: dict[str, Any]) -> dict[str, Any]:
    result = payload.get("result")
    summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
    if not isinstance(result, dict):
        result = {}
        payload["result"] = result
    if not isinstance(result.get("summary"), dict) and summary:
        result["summary"] = copy.deepcopy(summary)
    metrics: Any = result.get("metrics") if isinstance(result.get("metrics"), dict) else {}
    source_summary: Any = result.get("summary") if isinstance(result.get("summary"), dict) else summary
    if source_summary:
        _alias(metrics, "n", "n_months", source_summary)
        _alias(metrics, "n_months", "n_months", source_summary)
        _alias(metrics, "ending_equity_net", "ending_equity_net", source_summary)
        _alias(metrics, "cagr_net", "cagr_net", source_summary)
        _alias(metrics, "max_drawdown_net", "max_drawdown_net", source_summary)
        if "unit" not in metrics:
            metrics["unit"] = "equity"
        result["metrics"] = metrics
        _alias(result, "ending_equity_net", "ending_equity_net", source_summary)
        _alias(result, "cagr_net", "cagr_net", source_summary)
        _alias(result, "max_drawdown_net", "max_drawdown_net", source_summary)
        _alias(result, "n", "n_months", source_summary)
        _alias(result, "n_months", "n_months", source_summary)
    if not isinstance(result.get("series"), list):
        months = result.get("months") if isinstance(result.get("months"), list) else payload.get("months")
        if isinstance(months, list):
            series = []
            for row in months:
                if not isinstance(row, dict):
                    continue
                series.append(
                    {
                        "date": row.get("holding_date") or row.get("date"),
                        "value": row.get("equity_net") if "equity_net" in row else row.get("value"),
                        "equity_net": row.get("equity_net") if "equity_net" in row else row.get("value"),
                        "net_return": row.get("net_return"),
                    }
                )
            result["series"] = series
    return payload


_INDUSTRY_RESULT_KEYS = (
    "metrics",
    "series",
    "summary",
    "ending_equity_net",
    "cagr_net",
    "max_drawdown_net",
    "n",
    "n_months",
    "unit",
    "promotion",
    "profitability_claim",
)
_INDUSTRY_SERIES_KEYS = ("date", "value", "equity_net", "net_return")


def _canonical_industry_result(source: dict[str, Any] | None) -> dict[str, Any]:
    """One UI result: metrics, summary, headline, and the equity curve only."""
    raw = source if isinstance(source, dict) else {}
    canonical: dict[str, Any] = {}
    for key in _INDUSTRY_RESULT_KEYS:
        if key in raw:
            canonical[key] = copy.deepcopy(raw[key])
    series = canonical.get("series")
    if isinstance(series, list):
        canonical["series"] = [_slim_industry_series_row(row) for row in series]
    canonical["months"] = []
    canonical["holdings_omitted"] = True
    canonical["full_monthly_book_export_available"] = True
    return canonical


def _slim_industry_series_row(row: Any) -> Any:
    if not isinstance(row, dict):
        return row
    slim = {key: copy.deepcopy(row[key]) for key in _INDUSTRY_SERIES_KEYS if key in row}
    if "date" not in slim and "holding_date" in row:
        slim["date"] = copy.deepcopy(row["holding_date"])
    if "value" not in slim and "equity_net" in slim:
        slim["value"] = copy.deepcopy(slim["equity_net"])
    return slim


def _canonicalize_industry_ui_result(payload: dict[str, Any]) -> None:
    """Keep one canonical industry result for the interactive UI."""
    nested = payload.get("industry") if isinstance(payload.get("industry"), dict) else None
    nested_result = (
        nested.get("result") if isinstance(nested, dict) and isinstance(nested.get("result"), dict) else None
    )
    top_result = payload.get("result") if isinstance(payload.get("result"), dict) else None
    source = top_result or nested_result or {}
    if not source.get("series"):
        months = None
        if isinstance(top_result, dict) and isinstance(top_result.get("months"), list):
            months = top_result["months"]
        elif isinstance(payload.get("months"), list):
            months = payload["months"]
        elif isinstance(nested_result, dict) and isinstance(nested_result.get("months"), list):
            months = nested_result["months"]
        elif isinstance(nested, dict) and isinstance(nested.get("months"), list):
            months = nested["months"]
        if isinstance(months, list):
            mapped = _map_industry_ui_contract(
                {"result": copy.deepcopy(source), "months": months, "summary": payload.get("summary")}
            )
            source = mapped.get("result") if isinstance(mapped.get("result"), dict) else source
    canonical = _canonical_industry_result(source if isinstance(source, dict) else {})
    headline = {key: copy.deepcopy(canonical[key]) for key in canonical if key != "series"}
    if isinstance(nested, dict) and nested is not payload:
        nested["result"] = canonical
        payload["result"] = headline
        if isinstance(payload.get("summary"), dict) and not isinstance(nested.get("summary"), dict):
            nested["summary"] = copy.deepcopy(payload["summary"])
        if isinstance(payload.get("spec"), dict) and not isinstance(nested.get("spec"), dict):
            nested["spec"] = copy.deepcopy(payload["spec"])
        if isinstance(payload.get("caveats"), list) and not nested.get("caveats"):
            nested["caveats"] = copy.deepcopy(payload["caveats"])
    else:
        payload["result"] = canonical


def _empty_month_book(container: dict[str, Any] | None) -> None:
    if not isinstance(container, dict):
        return
    if "months" in container or isinstance(container.get("result"), dict):
        container["months"] = []
        container["holdings_omitted"] = True
        container["full_monthly_book_export_available"] = True
    result = container.get("result")
    if isinstance(result, dict):
        result["months"] = []
        result["holdings_omitted"] = True
        result["full_monthly_book_export_available"] = True


def _empty_all_industry_month_books(payload: dict[str, Any]) -> None:
    """Drop every duplicated monthly book. Display uses the equity series."""
    _empty_month_book(payload)
    nested = payload.get("industry")
    if isinstance(nested, dict) and nested is not payload:
        _empty_month_book(nested)


def _restrict_delivery(payload: dict[str, Any], *, kind: str) -> dict[str, Any]:
    payload["delivery"] = _delivery_block(
        view=DELIVERY_VIEW_SUMMARY,
        sampled=False,
        full_export_available=False,
    )
    payload.setdefault("kind", kind)
    _strip_private_fields(payload)
    return payload


def _strip_private_fields(node: Any) -> None:
    if isinstance(node, dict):
        for key in list(node):
            lowered = str(key).lower()
            if lowered in {"compact_dir", "account", "accounts", "credentials", "token", "tokens"}:
                node.pop(key, None)
                continue
            _strip_private_fields(node[key])
    elif isinstance(node, list):
        for item in node:
            _strip_private_fields(item)


def _is_restricted(payload: dict[str, Any]) -> bool:
    if payload.get("authorized") is False:
        return True
    status = str(payload.get("status") or "").strip().lower()
    if status in RESTRICTED_STATUSES and not payload.get("exposures") and payload.get("result") in (None, {}, []):
        return True
    if status in {"unavailable", "invalid"}:
        return True
    return False


def _invalid_delivery(kind: str, reason: str) -> dict[str, Any]:
    return {
        "ok": False,
        "status": "invalid",
        "reason": reason,
        "kind": kind,
        "exposures": [],
        "promotion": False,
        "profitability_claim": False,
        "private_artifacts": [],
        "delivery": _delivery_block(
            view=DELIVERY_VIEW_SUMMARY,
            sampled=False,
            full_export_available=False,
        ),
    }


def _delivery_block(
    *,
    view: str,
    sampled: bool,
    full_export_available: bool,
    holdings_omitted: bool = False,
) -> dict[str, Any]:
    block = {
        "view": view,
        "interactive": view == DELIVERY_VIEW_SUMMARY,
        "full_export_available": full_export_available,
        "rolling_display_cap": ROLLING_DISPLAY_CAP,
        "rolling_sampled": sampled,
        "downsample_method": DOWNSAMPLE_METHOD if sampled else IDENTITY_METHOD,
    }
    if holdings_omitted:
        block["holdings_omitted"] = True
        block["full_monthly_book_export_available"] = True
        LOG.debug("Compact industry delivery omitted duplicate holdings rows")
    return block


def _alias(target: dict[str, Any], dest: str, source: str, fallback: dict[str, Any] | None = None) -> None:
    if dest in target:
        return
    if source in target:
        target[dest] = copy.deepcopy(target[source])
        return
    if isinstance(fallback, dict) and source in fallback:
        target[dest] = copy.deepcopy(fallback[source])


def _rolling_sort_key(row: dict[str, Any], original_index: int) -> tuple[str, str, int]:
    end = str(row.get("end") or row.get("date") or "")
    start = str(row.get("start") or "")
    return (end, start, original_index)


def _coefficient(row: dict[str, Any]) -> float | None:
    if "coefficient" in row:
        return _finite_or_none(row.get("coefficient"))
    if "exposure_per_1pct" in row:
        return _finite_or_none(row.get("exposure_per_1pct"))
    return None


def _ci_low(row: dict[str, Any]) -> float | None:
    if "ci_low" in row:
        return _finite_or_none(row.get("ci_low"))
    if "ci95_low" in row:
        return _finite_or_none(row.get("ci95_low"))
    return None


def _ci_high(row: dict[str, Any]) -> float | None:
    if "ci_high" in row:
        return _finite_or_none(row.get("ci_high"))
    if "ci95_high" in row:
        return _finite_or_none(row.get("ci95_high"))
    return None


def _finite_or_none(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number
