"""Floor-screen rules, tiers, score, and trade plan."""

from __future__ import annotations

from typing import Any

from config import get_filing_intel_fcf_floor_multiple, get_filing_intel_min_adv_usd, get_filing_intel_min_mcap_usd


def unit(value: float) -> float:
    return min(1.0, max(0.0, value))


def score_row(fund: dict[str, Any], chart: dict[str, Any], pct_above_floor: float | None, warning_count: int) -> float:
    net_cash_pct = fund.get("net_cash_pct_mcap") or 0.0
    fcf_yield = fund.get("fcf_yield_pct") or 0.0
    buyback = fund.get("buyback_pct_mcap") or 0.0
    debt_free = 1.0 if fund.get("debt_total") == 0 else 0.0
    weeks = float(chart.get("chart_floor_weeks") or 0)
    proximity = 0.0 if pct_above_floor is None else (1.0 - unit(pct_above_floor / 25.0))
    raw = (
        20 * unit(net_cash_pct / 20.0)
        + 15 * unit(fcf_yield / 10.0)
        + 10 * unit(buyback / 10.0)
        + 20 * debt_free
        + 20 * unit(weeks / 8.0)
        + 15 * proximity
        - 10 * warning_count
    )
    return min(100.0, max(0.0, raw))


def fundamental_floor(fund: dict[str, Any], skill_dir=None) -> tuple[float | None, str]:
    override = fund.get("override") or {}
    method = override.get("floor_method")
    multiple = float(override.get("multiple") or get_filing_intel_fcf_floor_multiple(skill_dir))
    shares = fund.get("shares_basic")
    diluted = fund.get("shares_diluted") or shares
    net_cash = fund.get("net_cash")
    attr_ps = fund.get("attributable_net_cash_ps")
    if attr_ps is None and fund.get("attributable_net_cash") is not None and shares:
        attr_ps = float(fund["attributable_net_cash"]) / float(shares)
    candidates: dict[str, float] = {}
    if net_cash is not None and shares:
        candidates["net_cash_ps"] = float(net_cash) / float(shares)
    if fund.get("tbv_per_share") is not None:
        candidates["tbv_ps"] = float(fund["tbv_per_share"])
    if fund.get("book_per_share") is not None:
        candidates["book_ps"] = float(fund["book_per_share"])
    if fund.get("ttm_fcf") is not None and net_cash is not None and diluted:
        candidates["fcf_floor_ps"] = (multiple * float(fund["ttm_fcf"]) + float(net_cash)) / float(diluted)
    if fund.get("ttm_ocf") is not None and net_cash is not None and diluted:
        candidates["ocf_floor_ps"] = (multiple * float(fund["ttm_ocf"]) + float(net_cash)) / float(diluted)
    eps = override.get("attributable_eps", fund.get("ttm_eps_diluted"))
    if eps is not None and attr_ps is not None:
        k = float(override.get("multiple") or 5) if method == "eps_floor" else 5.0
        candidates["eps_floor_ps"] = k * float(eps) + float(attr_ps)
    if method == "eps_floor" and "eps_floor_ps" in candidates:
        return candidates["eps_floor_ps"], f"override eps_floor K={override.get('multiple')} + attributable net cash"
    if method == "fcf_floor" and fund.get("ttm_fcf") is not None and net_cash is not None and diluted:
        value = (multiple * float(fund["ttm_fcf"]) + float(net_cash)) / float(diluted)
        return value, f"override fcf_floor M={multiple}"
    if method == "ocf_floor" and fund.get("ttm_ocf") is not None and net_cash is not None and diluted:
        value = (multiple * float(fund["ttm_ocf"]) + float(net_cash)) / float(diluted)
        return value, f"override ocf_floor M={multiple}"
    price = fund.get("price")
    below = {k: v for k, v in candidates.items() if price is None or v < price}
    pool = below or candidates
    if not pool:
        return None, "no floor candidate"
    key = max(pool, key=lambda name: pool[name])
    return pool[key], key


def _rule(rule: str, status: str, value: Any, threshold: Any, reason: str) -> dict[str, Any]:
    return {"rule": rule, "status": status, "value": value, "threshold": threshold, "reason": reason}


def _fmt_usd(value: float) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.0f}"


def fcf_rule(fund: dict[str, Any]) -> dict[str, Any]:
    override = fund.get("override") or {}
    ttm = fund.get("ttm_fcf")
    cycle = fund.get("through_cycle_fcf")
    years = int(fund.get("through_cycle_fcf_years") or 0)
    shown = {"ttm_fcf": ttm, "through_cycle_fcf": cycle, "through_cycle_fcf_years": years or None}
    if override.get("cyclical"):
        if cycle is None:
            return _rule("fcf_positive", "na", shown, 0, "through-cycle FCF unknown")
        label = f"FCF rule: cyclical exception, {years}y avg FCF {_fmt_usd(float(cycle))}"
        if float(cycle) > 0:
            return _rule("fcf_positive", "pass", shown, 0, label)
        return _rule("fcf_positive", "fail", shown, 0, label.replace("exception", "exception not met"))
    if ttm is None:
        return _rule("fcf_positive", "na", shown, 0, "TTM FCF unknown")
    if float(ttm) > 0:
        return _rule("fcf_positive", "pass", shown, 0, "TTM FCF positive")
    return _rule("fcf_positive", "fail", shown, 0, "TTM FCF not positive")


def screen_ticker(
    *,
    ticker: str,
    fund: dict[str, Any],
    chart: dict[str, Any],
    earnings: dict[str, Any],
    dilution_events: list[dict[str, Any]],
    shelf: list[dict[str, Any]],
    regime: dict[str, Any],
    skill_dir=None,
) -> dict[str, Any]:
    rules = []
    mcap = fund.get("market_cap")
    adv = fund.get("adv50_usd")
    min_mcap = get_filing_intel_min_mcap_usd(skill_dir)
    min_adv = get_filing_intel_min_adv_usd(skill_dir)
    if mcap is None or adv is None:
        rules.append(
            _rule(
                "universe", "na", {"mcap": mcap, "adv": adv}, {"mcap": min_mcap, "adv": min_adv}, "missing mcap or ADV"
            )
        )
    elif mcap >= min_mcap and adv >= min_adv:
        rules.append(_rule("universe", "pass", {"mcap": mcap, "adv": adv}, {"mcap": min_mcap, "adv": min_adv}, "ok"))
    else:
        rules.append(
            _rule(
                "universe",
                "fail",
                {"mcap": mcap, "adv": adv},
                {"mcap": min_mcap, "adv": min_adv},
                "below universe minimum",
            )
        )

    net_cash = fund.get("net_cash")
    if net_cash is None:
        rules.append(_rule("net_cash", "na", None, 0, "net cash unknown"))
    elif net_cash > 0:
        rules.append(_rule("net_cash", "pass", net_cash, 0, "net cash positive"))
    else:
        rules.append(_rule("net_cash", "fail", net_cash, 0, "net_debt"))

    debt = fund.get("debt_total")
    if debt is None:
        rules.append(_rule("debt_free", "na", None, 0, "debt_unknown"))
    elif debt == 0:
        rules.append(_rule("debt_free", "pass", 0, 0, "confirmed zero debt"))
    elif net_cash is not None and net_cash > 0:
        rules.append(_rule("debt_free", "warn", debt, 0, "debt outstanding but net cash positive"))
    else:
        rules.append(_rule("debt_free", "warn", debt, 0, "debt outstanding"))

    rules.append(fcf_rule(fund))

    opinc = fund.get("ttm_operating_income")
    if opinc is None:
        rules.append(_rule("profitable", "na", None, 0, "operating income unknown"))
    elif opinc > 0:
        rules.append(_rule("profitable", "pass", opinc, 0, "TTM operating income positive"))
    else:
        rules.append(_rule("profitable", "warn", opinc, 0, "TTM operating income not positive"))

    rev = fund.get("revenue_yoy_pct")
    if rev is None:
        rules.append(_rule("revenue_trend", "na", None, -5, "revenue YoY unknown"))
    elif rev < -15:
        rules.append(_rule("revenue_trend", "fail", rev, -15, "revenue YoY below -15%"))
    elif rev <= -5:
        rules.append(_rule("revenue_trend", "warn", rev, -5, "revenue YoY weak"))
    else:
        rules.append(_rule("revenue_trend", "pass", rev, -5, "revenue trend ok"))

    if shelf:
        rules.append(_rule("no_shelf", "fail", len(shelf), 0, "active shelf in lookback"))
    else:
        rules.append(_rule("no_shelf", "pass", 0, 0, "no shelf in lookback"))

    offerings = [e for e in dilution_events if e.get("severity", 0) >= 4]
    if offerings:
        rules.append(_rule("no_offering", "fail", len(offerings), 0, "offering or ATM in 365 days"))
    else:
        rules.append(_rule("no_offering", "pass", 0, 0, "no offering"))

    yoy = fund.get("shares_yoy_pct")
    if yoy is None:
        rules.append(_rule("share_count", "na", None, 2, "share YoY unknown"))
    elif yoy > 5:
        rules.append(_rule("share_count", "fail", yoy, 5, "share count up more than 5%"))
    elif yoy > 2:
        rules.append(_rule("share_count", "warn", yoy, 2, "share count up more than 2%"))
    else:
        rules.append(_rule("share_count", "pass", yoy, 2, "share count stable"))

    dd = fund.get("drawdown_52w_pct")
    if dd is None:
        rules.append(_rule("beaten_down", "na", None, -15, "drawdown unknown"))
    elif dd <= -15:
        rules.append(_rule("beaten_down", "pass", dd, -15, "drawdown at least 15%"))
    else:
        rules.append(_rule("beaten_down", "warn", dd, -15, "drawdown less than 15%"))

    floor, basis = fundamental_floor(fund, skill_dir)
    price = fund.get("price")
    if floor is None or price is None:
        rules.append(_rule("fundamental_floor", "na", floor, 0.25, "floor or price missing"))
    elif price > 0 and (price - floor) / price > 0.25:
        rules.append(_rule("fundamental_floor", "warn", floor, 0.25, "floor more than 25% below price"))
    else:
        rules.append(_rule("fundamental_floor", "pass", floor, 0.25, basis))

    if chart.get("chart_floor_proved"):
        rules.append(_rule("chart_floor", "pass", chart.get("chart_floor_weeks"), 5, "chart floor proved"))
    else:
        rules.append(
            _rule(
                "chart_floor",
                "fail",
                chart.get("chart_floor_weeks"),
                5,
                chart.get("reason") or "chart_floor_not_proved",
            )
        )

    severe_dilution = [e for e in dilution_events if int(e.get("severity") or 0) >= 4]
    if severe_dilution:
        rules.append(_rule("dilution_event", "fail", len(severe_dilution), 0, "severity >= 4 dilution event"))
    else:
        rules.append(_rule("dilution_event", "pass", 0, 0, "no severe dilution event"))

    rules.append(_rule("structural", "pass", None, 4, "no structural bearish severity >= 4 stored"))

    hard_floor = floor
    hard_type = "fundamental"
    if chart.get("chart_floor_proved") and chart.get("chart_floor_low") is not None:
        if hard_floor is None or float(chart["chart_floor_low"]) > hard_floor:
            hard_floor = float(chart["chart_floor_low"])
            hard_type = "chart"
        else:
            hard_type = "fundamental"
    pct_above = None
    if hard_floor and price and hard_floor > 0:
        pct_above = 100.0 * (price / hard_floor - 1.0)

    confirmed_fail = any(r["status"] == "fail" and r["rule"] != "chart_floor" for r in rules)
    missing_required = any(r["status"] == "na" and r["rule"] in {"net_cash", "fcf_positive", "universe"} for r in rules)
    chart_fail = any(r["rule"] == "chart_floor" and r["status"] == "fail" for r in rules)
    if confirmed_fail:
        tier = "fail"
    elif missing_required:
        tier = "insufficient_data"
    elif chart_fail or chart.get("extended"):
        tier = "base_watch"
    else:
        tier = "ready"

    warnings = sum(1 for r in rules if r["status"] == "warn")
    score = score_row(fund, chart, pct_above, warnings)

    starter_low = chart.get("chart_floor_low") if chart.get("chart_floor_proved") else hard_floor
    if chart.get("chart_floor_proved") and chart.get("chart_floor_high") is not None and price is not None:
        starter_high = min(price, float(chart["chart_floor_high"]) * 1.03)
    elif starter_low:
        starter_high = float(starter_low) * 1.05
    else:
        starter_high = None
    stop = starter_high * 0.88 if starter_high else None
    add_trigger = chart.get("shelf_high_price")
    add_basis = "shelf_high" if add_trigger else None

    regime_open = bool(regime.get("open"))
    if not regime_open:
        action = "watch_only_regime"
    elif tier == "fail":
        action = "avoid"
    elif tier in {"base_watch", "insufficient_data"}:
        action = "wait_for_base"
    elif tier == "ready" and starter_low and starter_high and price and starter_low <= price <= 1.03 * starter_high:
        action = "stage_half"
    else:
        action = "wait_for_base"

    trim = bool(earnings.get("pre_earnings_trim"))
    return {
        "ticker": ticker,
        "tier": tier,
        "score": score,
        "rules_json": rules,
        "fundamental_floor": floor,
        "fundamental_floor_basis": basis,
        "chart_floor_low": chart.get("chart_floor_low"),
        "chart_floor_high": chart.get("chart_floor_high"),
        "chart_floor_weeks": chart.get("chart_floor_weeks"),
        "chart_floor_proved": bool(chart.get("chart_floor_proved")),
        "hard_floor": hard_floor,
        "hard_floor_type": hard_type,
        "pct_above_floor": pct_above,
        "drawdown_52w_pct": dd,
        "starter_low": starter_low,
        "starter_high": starter_high,
        "stop_price": stop,
        "add_trigger": add_trigger,
        "add_basis": add_basis,
        "position_cap_pct": 20.0,
        "next_earnings_date": earnings.get("next_earnings_date"),
        "next_earnings_estimated": earnings.get("next_earnings_estimated", True),
        "earnings_gap_avg_abs_pct": earnings.get("avg_abs_gap"),
        "earnings_gap_worst_pct": earnings.get("worst_gap"),
        "pre_earnings_trim": trim,
        "pre_earnings_trim_date": earnings.get("pre_earnings_trim_date"),
        "why_beaten_down": None,
        "temporary_vs_structural": "unclear",
        "regime_open": regime_open,
        "action": action,
        "is_new_entrant": False,
        "plan_line": "1/2 position in starter zone, +1/4 on breakout or retest of the add level.",
    }


def regime_from_iwm(bars) -> dict[str, Any]:
    if bars is None or len(bars) < 200:
        return {"open": False, "iwm_close": None, "iwm_sma200": None, "pct": None, "reason": "iwm_stale_or_short"}
    close = float(bars["close"].iloc[-1])
    sma = float(bars["close"].iloc[-200:].mean())
    pct = 100.0 * (close / sma - 1.0) if sma else None
    return {
        "open": close >= sma,
        "iwm_close": close,
        "iwm_sma200": sma,
        "pct": pct,
        "as_of": str(bars.index[-1].date()),
        "reason": "open" if close >= sma else "iwm_below_sma200",
    }
