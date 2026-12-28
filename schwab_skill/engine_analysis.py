"""
MiroFish-inspired market simulation engine.

Uses multi-agent swarm to run "what-if" scenarios for Stage 2 breakouts.
Spawns agent personas (Institutional Trend-Follower, Mean-Reversion Bot, Retail FOMO Trader)
and returns a Crowd Conviction Score (-100 to +100).

Seed data from Schwab market_data (OHLCV) and yfinance (news).
Uses auth patterns from auth.py / schwab_auth.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

from config import get_schwab_only_data

LOG = logging.getLogger(__name__)
SKILL_DIR = Path(__file__).resolve().parent
SIMULATIONS_DIR = SKILL_DIR / "mirofish_sims"
# Bump when persona evidence packets change so the conviction cache cannot
# replay a shared-prompt opinion as a split-prompt opinion.
MIROFISH_PROMPT_VERSION = "split-v1"
_PUBLIC_MIROFISH_DROP = frozenset({"seed"})


def _load_env() -> dict:
    """Load .env following auth.py pattern."""
    path = SKILL_DIR / ".env"
    if not path.exists():
        return {}
    vals = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            k, _, v = line.partition("=")
            vals[k.strip()] = v.strip().strip("\"'")
    return vals


def _normalize_ohlcv_df(df):
    """Normalize column names (yfinance uses Capitals, Schwab uses lowercase)."""
    m = {"Close": "close", "Open": "open", "High": "high", "Low": "low", "Volume": "volume"}
    return df.rename(columns={k: v for k, v in m.items() if k in df.columns})


def _get_seed_from_df(df, ticker: str, skill_dir: Path | None = None) -> str:
    """
    Build seed material from OHLCV DataFrame (Schwab: open,high,low,close,volume; yfinance: Open,Close,...).
    Includes concrete numeric Stage2/VCP-derived features when available.
    """
    sections = _seed_sections(df, ticker, skill_dir)
    institutional = sections["institutional_trend"]
    if institutional.startswith("No sufficient") or "limited features" in institutional:
        return institutional
    return (
        institutional
        + sections["mean_reversion"]
        + "Stage2 context: price above key SMAs + VCP consolidation assumed for this scan.\n"
        + "Key framing: continuation means trend holds next 1-2 weeks; "
        + "bull trap means failed breakout / reversal next 1-2 weeks."
    )


def _seed_sections(df, ticker: str, skill_dir: Path | None = None) -> dict[str, str]:
    """Evidence packets. Each persona reads only its own packet."""
    from config import get_vcp_days

    df = _normalize_ohlcv_df(df)
    if df.empty or len(df) < 5:
        text = f"No sufficient price data for {ticker}."
        return {"institutional_trend": text, "mean_reversion": text}

    # Keep computations safe even if some columns are missing.
    close_s = df["close"].astype(float) if "close" in df.columns else None
    high_s = df["high"].astype(float) if "high" in df.columns else None
    vol_s = df["volume"].astype(float) if "volume" in df.columns else None

    last = df.iloc[-30:] if len(df) >= 30 else df
    if close_s is None or vol_s is None:
        end_px = float(last["close"].iloc[-1]) if "close" in last.columns else 0.0
        text = f"Ticker: {ticker}\nLatest close: ${end_px:.2f}\nStage 2 breakout detected (limited features available)."
        return {"institutional_trend": text, "mean_reversion": text}

    close_30 = last["close"].astype(float)
    vol_30 = last["volume"].astype(float)
    start_px = float(close_30.iloc[0])
    end_px = float(close_30.iloc[-1])
    ret_pct = 100.0 * (end_px - start_px) / start_px if start_px else 0.0
    avg_vol_30 = float(vol_30.mean()) if len(vol_30) else 0.0
    last_vol = float(vol_30.iloc[-1]) if len(vol_30) else 0.0
    vol_ratio = last_vol / avg_vol_30 if avg_vol_30 else 1.0
    high_30 = float(close_30.max()) if len(close_30) else end_px
    low_30 = float(close_30.min()) if len(close_30) else end_px

    # SMA / avg volume features (use precomputed columns when present; else rolling fallback).
    sma_50 = float(df["sma_50"].iloc[-1]) if "sma_50" in df.columns and len(df["sma_50"].dropna()) else None
    sma_200 = float(df["sma_200"].iloc[-1]) if "sma_200" in df.columns and len(df["sma_200"].dropna()) else None
    avg_vol_50 = (
        float(df["avg_vol_50"].iloc[-1]) if "avg_vol_50" in df.columns and len(df["avg_vol_50"].dropna()) else None
    )

    if sma_50 is None and "close" in df.columns:
        sma_50 = float(df["close"].astype(float).rolling(50, min_periods=1).mean().iloc[-1])
    if sma_200 is None and "close" in df.columns:
        sma_200 = float(df["close"].astype(float).rolling(200, min_periods=1).mean().iloc[-1])
    if avg_vol_50 is None and "volume" in df.columns:
        avg_vol_50 = float(df["volume"].astype(float).rolling(50, min_periods=1).mean().iloc[-1])

    sma50_pct_above = (end_px / sma_50 - 1.0) * 100.0 if sma_50 is not None and sma_50 > 0 else 0.0
    sma200_pct_above = (end_px / sma_200 - 1.0) * 100.0 if sma_200 is not None and sma_200 > 0 else 0.0

    # VCP dry-up metrics.
    vcp_days = int(get_vcp_days(skill_dir))
    vcp_days_eff = max(1, min(vcp_days, len(df)))
    last_vcp = df.iloc[-vcp_days_eff:].copy()
    if "avg_vol_50" not in last_vcp.columns:
        last_vcp["avg_vol_50"] = last_vcp["volume"].astype(float).rolling(50, min_periods=1).mean()
    vcp_count_below_avg = int((last_vcp["volume"].astype(float) < last_vcp["avg_vol_50"].astype(float)).sum())
    vcp_ratios: list[float] = []
    for _, row in last_vcp.iterrows():
        avg_v = row.get("avg_vol_50")
        try:
            avg_v = float(avg_v) if avg_v is not None else 0.0
        except (TypeError, ValueError):
            avg_v = 0.0
        if avg_v and avg_v > 0:
            vcp_ratios.append(float(row["volume"]) / avg_v)
    vcp_avg_volume_ratio = float(sum(vcp_ratios) / len(vcp_ratios)) if vcp_ratios else 1.0

    # 52-week proximity: use high over last 252 trading days.
    lookback_52w = min(252, len(df))
    if high_s is not None and len(df) >= 2:
        high_52w = float(df["high"].astype(float).iloc[-lookback_52w:].max())
    else:
        high_52w = 0.0
    pct_from_high_52w = (end_px / high_52w) * 100.0 if high_52w > 0 else 0.0
    dist_from_high_52w = high_52w - end_px if high_52w > 0 else 0.0

    institutional = (
        f"Ticker: {ticker}\n"
        f"Latest close: ${end_px:.2f} | Last 30d return: {ret_pct:+.2f}%\n"
        f"30d close range: ${low_30:.2f} - ${high_30:.2f}\n"
        f"Volume: last day {last_vol:,.0f} vs 30d avg {avg_vol_30:,.0f} (ratio {vol_ratio:.2f}x)\n"
        f"SMA alignment: close vs SMA50: {sma50_pct_above:+.2f}% | close vs SMA200: {sma200_pct_above:+.2f}%\n"
        f"VCP dry-up: vcp_days={vcp_days} | count(volume < avg_vol_50)={vcp_count_below_avg}/{vcp_days_eff} | "
        f"avg(volume/avg_vol_50)={vcp_avg_volume_ratio:.3f}\n"
    )
    mean_reversion = (
        f"Ticker: {ticker}\n"
        f"Close vs SMA50: {sma50_pct_above:+.2f}%\n"
        f"52-week proximity: close is {pct_from_high_52w:.2f}% of 52w high (${high_52w:.2f}); "
        f"distance=${dist_from_high_52w:.2f}\n"
    )
    return {"institutional_trend": institutional, "mean_reversion": mean_reversion}


def _get_news_seed(ticker: str, skill_dir: Path | None = None) -> str:
    """Fetch recent news headlines via yfinance as additional seed."""
    if get_schwab_only_data(skill_dir):
        return "News enrichment disabled (SCHWAB_ONLY_DATA: fundamentals/news APIs unavailable)."
    try:
        import yfinance as yf

        from _io_utils import yfinance_call

        with yfinance_call():
            t = yf.Ticker(ticker)
            news: list[dict[str, Any]] = getattr(t, "get_news", lambda **_kw: [])(count=5)
        if not news:
            return "No recent news available."
        lines = []
        for n in news[:5]:
            title = (n.get("title") or n.get("headline") or "").strip()
            if title:
                lines.append(f"- {title[:120]}")
        return "Recent news:\n" + "\n".join(lines) if lines else "No recent news available."
    except Exception as e:
        LOG.debug("News fetch failed for %s: %s", ticker, e)
        return "News fetch unavailable."


# Process-wide circuit breaker for the LLM endpoint. When the endpoint is
# unreachable (e.g. blocked egress or a misconfigured LLM_BASE_URL), the OpenAI
# SDK otherwise retries on every shortlisted ticker, adding a timeout per call
# and — in local mode where the scan runs in-process — starving the web server
# so dashboard polls time out. After a few consecutive failures we stop calling
# the LLM for the rest of the scan and fall back to the heuristic score.
_LLM_CIRCUIT: dict[str, float] = {"consecutive_failures": 0.0, "open_until": 0.0}


class LLMCircuitOpenError(Exception):
    """The shared LLM circuit is open. Scan callers never see this.

    The overnight lab asks ``_call_llm(..., raise_on_error=True)`` so it can
    wait out the cooldown. The default path still returns an empty string.
    """

    def __init__(self, retry_after: float) -> None:
        self.retry_after = max(0.0, float(retry_after))
        super().__init__(f"LLM circuit is open for {self.retry_after:.0f}s")


def llm_circuit_remaining() -> float:
    """Seconds until the shared LLM circuit allows another call. Zero when closed."""
    return max(0.0, _LLM_CIRCUIT["open_until"] - time.monotonic())


def _llm_targets_xai(base_url: str, model: str) -> bool:
    """True when the resolved base URL or model id targets xAI."""
    return "x.ai" in base_url.lower() or str(model).lower().startswith("grok")


def _response_format_rejected(exc: Exception) -> bool:
    """True when the host refused ``response_format`` itself, not the request."""
    text = f"{exc.__class__.__name__} {exc}".lower()
    return "response_format" in text or "response format" in text or "json_object" in text


def _message_text(message: Any, *, include_reasoning: bool) -> str:
    """Visible reply. Reasoning is used only when the lab asks and content is empty."""
    content = message.get("content") if isinstance(message, dict) else getattr(message, "content", None)
    text = str(content or "").strip()
    if text or not include_reasoning:
        return text
    for attr in ("reasoning_content", "reasoning"):
        extra = message.get(attr) if isinstance(message, dict) else getattr(message, attr, None)
        if extra:
            return str(extra).strip()
    dumped = getattr(message, "model_dump", None)
    if callable(dumped):
        try:
            payload = dumped()
        except Exception:
            payload = None
        if isinstance(payload, dict):
            for key in ("reasoning_content", "reasoning"):
                if payload.get(key):
                    return str(payload[key]).strip()
    return ""


def _call_llm(
    prompt: str,
    system: str,
    env: dict,
    max_tokens: int = 200,
    *,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    raise_on_error: bool = False,
    timeout: float | None = None,
    response_format: dict[str, Any] | None = None,
    include_reasoning: bool = False,
) -> str:
    """Call an OpenAI-compatible chat endpoint.

    Daytime scan and tab-agent callers omit ``api_key``, ``base_url``,
    ``model``, and ``raise_on_error``. That path uses
    ``resolve_daytime_llm_endpoint`` and does not read ``LLM_MODEL_NAME``
    or ``LLM_BASE_URL``. The default is xAI Grok. ``DAYTIME_LLM_MODEL`` and
    ``DAYTIME_LLM_BASE_URL`` override it. A failed call returns ``""`` so the
    scanner keeps the non-AI score.

    The overnight lab passes ``raise_on_error=True`` and sometimes an explicit
    key, base URL, or model. That path still reads ``LLM_MODEL_NAME`` and
    ``LLM_BASE_URL`` and still defaults to ``gpt-4o-mini`` on the OpenAI host.
    A Grok model or an ``x.ai`` host prefers ``XAI_API_KEY`` and falls back to
    ``MIROFISH_API_KEY`` only. An OpenAI key is never sent to xAI.

    ``timeout``, ``response_format``, and ``include_reasoning`` are lab-only.
    Daytime callers omit them, so scan routing, the 12s default timeout, and
    the content-only reply stay as they are.
    """
    daytime = api_key is None and base_url is None and model is None and not raise_on_error
    if daytime:
        from core.llm_endpoint import resolve_daytime_llm_endpoint

        endpoint = resolve_daytime_llm_endpoint(env)
        resolved_base = endpoint.base_url
        resolved_model = endpoint.model
        api_key = endpoint.api_key
    else:
        if base_url is None:
            resolved_base = (env.get("LLM_BASE_URL") or os.environ.get("LLM_BASE_URL") or "").strip()
        else:
            resolved_base = str(base_url).strip()
        if model is None:
            resolved_model = env.get("LLM_MODEL_NAME") or os.environ.get("LLM_MODEL_NAME") or "gpt-4o-mini"
        else:
            resolved_model = str(model).strip() or "gpt-4o-mini"
        if api_key is None:
            if _llm_targets_xai(resolved_base, str(resolved_model)):
                api_key = (
                    env.get("XAI_API_KEY")
                    or os.environ.get("XAI_API_KEY", "")
                    or env.get("MIROFISH_API_KEY")
                    or os.environ.get("MIROFISH_API_KEY", "")
                )
            else:
                api_key = (
                    env.get("MIROFISH_API_KEY")
                    or os.environ.get("MIROFISH_API_KEY", "")
                    or os.environ.get("OPENAI_API_KEY", "")
                    or os.environ.get("OPENAI_KEY", "")
                )
    if not api_key:
        if _llm_targets_xai(resolved_base, str(resolved_model)):
            LOG.warning("XAI_API_KEY / MIROFISH_API_KEY not set, using fallback score")
        else:
            LOG.warning("MIROFISH_API_KEY / OPENAI_API_KEY / OPENAI_KEY not set, using fallback score")
        return ""

    now = time.monotonic()
    if _LLM_CIRCUIT["open_until"] > now:
        if raise_on_error:
            raise LLMCircuitOpenError(_LLM_CIRCUIT["open_until"] - now)
        return ""

    def _env_float(key: str, default: float) -> float:
        try:
            return float(os.environ.get(key, "") or default)
        except (TypeError, ValueError):
            return default

    if timeout is None:
        timeout_s = _env_float("LLM_TIMEOUT_SECONDS", 12.0)
    else:
        timeout_s = max(1.0, float(timeout))
    cb_threshold = int(_env_float("LLM_CIRCUIT_FAILS", 3.0))
    cb_cooldown = _env_float("LLM_CIRCUIT_COOLDOWN_SECONDS", 300.0)
    try:
        from openai import OpenAI

        # Single attempt with a bounded timeout (no SDK retries) so a slow or
        # unreachable endpoint cannot multiply scan latency.
        client = OpenAI(
            api_key=api_key,
            base_url=resolved_base if resolved_base else None,
            timeout=timeout_s,
            max_retries=0,
        )

        def _create(fmt: dict[str, Any] | None) -> Any:
            kwargs: dict[str, Any] = {
                "model": resolved_model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": max(1, int(max_tokens)),
            }
            if fmt:
                kwargs["response_format"] = fmt
            return client.chat.completions.create(**kwargs)

        try:
            resp = _create(response_format)
        except Exception as format_exc:
            if not response_format or not _response_format_rejected(format_exc):
                raise
            LOG.info("LLM response_format rejected, retrying without it: %s", format_exc)
            resp = _create(None)
        _LLM_CIRCUIT["consecutive_failures"] = 0.0
        message = resp.choices[0].message
        return _message_text(message, include_reasoning=include_reasoning)
    except Exception as e:
        _LLM_CIRCUIT["consecutive_failures"] += 1.0
        if _LLM_CIRCUIT["consecutive_failures"] >= cb_threshold:
            _LLM_CIRCUIT["open_until"] = now + cb_cooldown
            LOG.warning(
                "LLM circuit opened after %d consecutive failures; pausing LLM calls for %.0fs",
                int(_LLM_CIRCUIT["consecutive_failures"]),
                cb_cooldown,
            )
        LOG.warning("LLM call failed: %s", e)
        if raise_on_error:
            raise
        return ""


def _estimate_news_sentiment_proxy(news_seed_text: str) -> float:
    """
    Simple keyword-based sentiment proxy in [-1, 1].
    Used only for weighting the retail persona; schema stays stable.
    """
    if not news_seed_text:
        return 0.0
    t = news_seed_text.lower()
    pos = [
        "upgrade",
        "beats",
        "beat",
        "surge",
        "strong",
        "record",
        "outperform",
        "growth",
        "positive",
        "raises",
        "revenue",
        "demand",
        "advance",
        "uplift",
    ]
    neg = [
        "downgrade",
        "miss",
        "lawsuit",
        "negative",
        "weak",
        "plunge",
        "disappoint",
        "cut",
        "decline",
        "investigation",
    ]
    pos_count = sum(1 for w in pos if w in t)
    neg_count = sum(1 for w in neg if w in t)
    total = pos_count + neg_count
    if total <= 0:
        return 0.0
    return max(-1.0, min(1.0, (pos_count - neg_count) / total))


def compute_seed_fingerprint(seed_df, ticker: str, skill_dir: Path | None = None) -> str:
    """
    Seed fingerprint used to validate cache correctness.
    Derived from last-row timestamp, SMA relations, and VCP dry-up summary.
    """
    from config import get_vcp_days

    df = _normalize_ohlcv_df(seed_df)
    vcp_days = int(get_vcp_days(skill_dir))
    if df.empty:
        payload: dict[str, str | int | float | None] = {
            "ticker": ticker.upper(),
            "last_close_date": None,
            "vcp_days": vcp_days,
            "ratios": None,
        }
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()

    vcp_days_eff = max(1, min(vcp_days, len(df)))
    last_close_date = None
    try:
        if hasattr(df.index, "to_pydatetime") and len(df.index) > 0:
            last_close_date = df.index[-1].isoformat()
    except Exception:
        last_close_date = None

    close = float(df["close"].astype(float).iloc[-1]) if "close" in df.columns else 0.0

    # Rolling fallbacks if indicators not precomputed.
    if "sma_50" in df.columns and len(df["sma_50"].dropna()) > 0:
        sma_50 = float(df["sma_50"].iloc[-1])
    else:
        sma_50 = (
            float(df["close"].astype(float).rolling(50, min_periods=1).mean().iloc[-1])
            if "close" in df.columns
            else 0.0
        )

    if "sma_200" in df.columns and len(df["sma_200"].dropna()) > 0:
        sma_200 = float(df["sma_200"].iloc[-1])
    else:
        sma_200 = (
            float(df["close"].astype(float).rolling(200, min_periods=1).mean().iloc[-1])
            if "close" in df.columns
            else 0.0
        )

    close_sma_50_ratio = (close / sma_50) if sma_50 and sma_50 > 0 else None
    close_sma_200_ratio = (close / sma_200) if sma_200 and sma_200 > 0 else None

    # VCP dry-up metrics.
    if "avg_vol_50" in df.columns and len(df["avg_vol_50"].dropna()) > 0:
        avg_vol_series = df["avg_vol_50"].astype(float)
    else:
        avg_vol_series = (
            df["volume"].astype(float).rolling(50, min_periods=1).mean() if "volume" in df.columns else None
        )

    if avg_vol_series is not None and "volume" in df.columns:
        last_vcp = df.iloc[-vcp_days_eff:].copy()
        last_vcp["avg_vol_50"] = avg_vol_series.iloc[-vcp_days_eff:].values
        vcp_count_below_avg = int((last_vcp["volume"].astype(float) < last_vcp["avg_vol_50"].astype(float)).sum())
        vcp_ratios = []
        for _, row in last_vcp.iterrows():
            avg_v = float(row.get("avg_vol_50") or 0.0)
            if avg_v > 0:
                vcp_ratios.append(float(row["volume"]) / avg_v)
        vcp_avg_volume_ratio = float(sum(vcp_ratios) / len(vcp_ratios)) if vcp_ratios else 1.0
    else:
        vcp_count_below_avg = 0
        vcp_avg_volume_ratio = 1.0

    payload = {
        "ticker": ticker.upper(),
        "last_close_date": last_close_date,
        "close": round(close, 6),
        "close_sma_50_ratio": round(close_sma_50_ratio, 6) if close_sma_50_ratio is not None else None,
        "close_sma_200_ratio": round(close_sma_200_ratio, 6) if close_sma_200_ratio is not None else None,
        "vcp_count_below_avg": int(vcp_count_below_avg),
        "vcp_avg_volume_ratio": round(float(vcp_avg_volume_ratio), 6),
        "vcp_days": int(vcp_days),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _parse_agent_response(text: str) -> dict[str, Any]:
    """
    Parse agent output as strict JSON (one blob per agent).
    If parsing fails, fall back to legacy 'CONVICTION: N' parsing.
    Always returns a valid numeric `conviction_score` in [-100, 100].
    """

    def _clamp_int(v: Any, lo: int, hi: int, default: int = 0) -> int:
        try:
            return max(lo, min(hi, int(round(float(v)))))
        except Exception:
            return default

    def _clamp_float(v: Any, lo: float, hi: float, default: float = 0.0) -> float:
        try:
            f = float(v)
            if f != f:  # NaN
                return default
            return max(lo, min(hi, f))
        except Exception:
            return default

    horizon_default = "1-2 weeks"
    txt = (text or "").strip()
    if not txt:
        return {
            "conviction_score": 0,
            "bull_trap_probability": 0.5,
            "continuation_probability": 0.5,
            "key_drivers": [],
            "vcp_alignment": 0.0,
            "sma_alignment": 0.0,
            "horizon": horizon_default,
            "reason": "",
        }

    # 1) Strict JSON attempt.
    try:
        parsed = json.loads(txt)
        if isinstance(parsed, dict):
            if "fade_score" in parsed or "exhaustion_probability" in parsed:
                exhaustion = _clamp_float(parsed.get("exhaustion_probability", 0.5), 0.0, 1.0, default=0.5)
                fade_raw = parsed.get("fade_score")
                if fade_raw is None:
                    conviction_score = _clamp_int((1.0 - 2.0 * exhaustion) * 100.0, -100, 100, default=0)
                else:
                    conviction_score = _clamp_int(-float(fade_raw), -100, 100, default=0)
                extension_alignment = _clamp_float(parsed.get("extension_alignment", 0.0), -1.0, 1.0, default=0.0)
                key_drivers = parsed.get("key_drivers") or []
                if isinstance(key_drivers, list):
                    key_drivers = [str(s).strip() for s in key_drivers if str(s).strip()]
                else:
                    key_drivers = []
                key_drivers = key_drivers[:5]
                if len(key_drivers) < 2:
                    key_drivers = (key_drivers + ["extension", "52-week proximity"])[:5]
                horizon = str(parsed.get("horizon") or horizon_default).strip() or horizon_default
                reason = str(parsed.get("reason") or "").strip()[:200]
                if not reason:
                    reason = " | ".join(key_drivers)[:200]
                return {
                    "conviction_score": conviction_score,
                    "bull_trap_probability": round(exhaustion, 6),
                    "continuation_probability": round(_clamp_float(1.0 - exhaustion, 0.0, 1.0, default=0.5), 6),
                    "key_drivers": key_drivers,
                    "vcp_alignment": 0.0,
                    "sma_alignment": _clamp_float(-extension_alignment, -1.0, 1.0, default=0.0),
                    "horizon": horizon,
                    "reason": reason,
                }

            conviction_score = _clamp_int(parsed.get("conviction_score", 0), -100, 100, default=0)

            continuation_probability = parsed.get("continuation_probability", None)
            bull_trap_probability = parsed.get("bull_trap_probability", None)
            if continuation_probability is None:
                continuation_probability = 0.5
            if bull_trap_probability is None:
                bull_trap_probability = 0.5

            continuation_probability = _clamp_float(continuation_probability, 0.0, 1.0, default=0.5)
            bull_trap_probability = _clamp_float(bull_trap_probability, 0.0, 1.0, default=0.5)

            # If conviction_score is missing/invalid, derive from scenario probabilities.
            if parsed.get("conviction_score", None) is None:
                base = float(continuation_probability) - float(bull_trap_probability)
                conviction_score = _clamp_int(base * 100.0, -100, 100, default=0)

            key_drivers = parsed.get("key_drivers") or []
            if isinstance(key_drivers, list):
                key_drivers = [str(s).strip() for s in key_drivers if str(s).strip()]
            else:
                key_drivers = []
            key_drivers = key_drivers[:5]
            if len(key_drivers) < 2:
                key_drivers = (key_drivers + ["mixed tape", "VCP/SMA context"])[:5]

            vcp_alignment = _clamp_float(parsed.get("vcp_alignment", 0.0), -1.0, 1.0, default=0.0)
            sma_alignment = _clamp_float(parsed.get("sma_alignment", 0.0), -1.0, 1.0, default=0.0)
            horizon = str(parsed.get("horizon") or horizon_default).strip() or horizon_default

            reason = str(parsed.get("reason") or "").strip()[:200]
            if not reason:
                reason = " | ".join(key_drivers)[:200]

            return {
                "conviction_score": conviction_score,
                "bull_trap_probability": bull_trap_probability,
                "continuation_probability": continuation_probability,
                "key_drivers": key_drivers,
                "vcp_alignment": vcp_alignment,
                "sma_alignment": sma_alignment,
                "horizon": horizon,
                "reason": reason,
            }
    except Exception:
        pass

    # 2) Robust JSON extraction (still one blob).
    try:
        match = re.search(r"\{.*\}", txt, flags=re.DOTALL)
        if match:
            parsed = json.loads(match.group(0))
            if isinstance(parsed, dict):
                return _parse_agent_response(json.dumps(parsed))
    except Exception:
        pass

    # 3) Legacy fallback: 'CONVICTION: N' parsing.
    score = 0
    for line in (text or "").split("\n"):
        line_u = line.strip().upper()
        if "CONVICTION:" in line_u:
            try:
                parts = line_u.split("CONVICTION:", 1)
                num_part = parts[1].strip().split()[0].replace(",", "")
                score = max(-100, min(100, int(float(num_part))))
            except (ValueError, IndexError):
                pass

    diff = float(score) / 100.0  # [-1,1]
    continuation_probability = _clamp_float(0.5 + diff / 2.0, 0.0, 1.0, default=0.5)
    bull_trap_probability = _clamp_float(0.5 - diff / 2.0, 0.0, 1.0, default=0.5)

    return {
        "conviction_score": int(score),
        "bull_trap_probability": bull_trap_probability,
        "continuation_probability": continuation_probability,
        "key_drivers": ["legacy conviction parse", "VCP/SMA context (fallback)"],
        "vcp_alignment": 0.0,
        "sma_alignment": 0.0,
        "horizon": horizon_default,
        "reason": "",
    }


def _sections_from_legacy_seed(seed: str) -> dict[str, str]:
    """Split an older combined seed when the caller did not return packets."""
    price, _, news = (seed or "").partition("\n\n")
    lines = price.splitlines()
    institutional = [line for line in lines if "52-week" not in line.lower() and "52w" not in line.lower()]
    extension = [line for line in lines if ("SMA" in line or "52-week" in line.lower() or "52w" in line.lower())]
    return {
        "institutional_trend": "\n".join(institutional) or price or "No price seed.",
        "mean_reversion": "\n".join(extension) or price or "No extension seed.",
        "retail_fomo": news or "No recent news available.",
    }


def _persona_user_prompt(name: str, sections: dict[str, str]) -> str:
    """User prompt for one persona. The packet is the only evidence."""
    body = str(sections.get(name) or "").strip() or "No evidence."
    if name == "mean_reversion":
        return (
            "Extension facts only. Score fade risk.\n\n"
            f"{body}\n\n"
            "Return EXACTLY one JSON object with fade_score, exhaustion_probability, "
            "extension_alignment, key_drivers, and horizon. No other text."
        )
    if name == "retail_fomo":
        return (
            "Headlines only.\n\n"
            f"{body}\n\n"
            "Return EXACTLY one JSON object using your continuation schema. No other text."
        )
    return (
        "Trend, volume, and VCP facts only. No headlines and no 52-week extension.\n\n"
        f"{body}\n\n"
        "Evaluate Scenario A (continuation next 1-2 weeks) and Scenario B (bull trap next 1-2 weeks). "
        "Return EXACTLY one JSON object using your schema. No other text."
    )


def _persona_systems(skill_dir: Path) -> tuple[dict[str, str], dict[str, str], list[dict[str, str]]]:
    """Built-in personas unless the Today tab agent is explicitly enabled."""
    try:
        from core.today_tab_agent import resolve_for_scan

        return resolve_for_scan(skill_dir)
    except Exception as exc:
        LOG.debug("Today tab agent unavailable, using built-in personas: %s", exc)
        return dict(AGENT_SYSTEMS), {}, []


def _shadow_persona_votes(sections: dict[str, str], systems: dict[str, str], env: dict) -> list[dict[str, Any]]:
    """Shadow prompts are scored for the registry and are not live votes."""
    if not systems:
        return []
    votes: list[dict[str, Any]] = []
    for name, system in systems.items():
        try:
            parsed = _parse_agent_response(_call_llm(_persona_user_prompt(name, sections), system, env))
        except Exception as exc:
            LOG.debug("Shadow persona %s failed: %s", name, exc)
            continue
        votes.append(
            {"name": name, "role": "shadow", "continuation_probability": parsed.get("continuation_probability")}
        )
    return votes


# Agent system prompts (personas)
AGENT_SYSTEMS = {
    "institutional_trend": (
        "You are an Institutional Trend-Follower. You buy Stage 2 breakouts on high volume. "
        "You favor stocks with strong momentum, above all key SMAs, and volume confirmation. "
        "Return EXACTLY one strict JSON object (no markdown, no extra text). "
        "JSON must match schema: "
        '{"conviction_score": int, "bull_trap_probability": number, "continuation_probability": number, '
        '"key_drivers": [string, ...], "vcp_alignment": number, "sma_alignment": number, "horizon": "1-2 weeks"}. '
        "Scenario A is continuation next 1-2 weeks; Scenario B is bull trap/reversal next 1-2 weeks."
    ),
    "mean_reversion": (
        "You are a Mean-Reversion Bot. You look for extension above the 50-day average and proximity to the 52-week high. "
        "You are skeptical of breakouts that may be exhaustion moves. "
        "Return EXACTLY one strict JSON object (no markdown, no extra text). "
        "JSON must match schema: "
        '{"fade_score": int, "exhaustion_probability": number, "extension_alignment": number, '
        '"key_drivers": [string, ...], "horizon": "1-2 weeks"}. '
        "fade_score is -100 to 100 where positive means the move is more likely to fade. "
        "exhaustion_probability is 0 to 1. extension_alignment is -1 to 1 where positive means extended above the average."
    ),
    "retail_fomo": (
        "You are a Retail FOMO Trader. You react to social sentiment and news. "
        "You chase momentum when news is positive, panic when it turns. "
        "Return EXACTLY one strict JSON object (no markdown, no extra text). "
        "JSON must match schema: "
        '{"conviction_score": int, "bull_trap_probability": number, "continuation_probability": number, '
        '"key_drivers": [string, ...], "vcp_alignment": number, "sma_alignment": number, "horizon": "1-2 weeks"}. '
        "Scenario A is continuation next 1-2 weeks; Scenario B is bull trap/reversal next 1-2 weeks."
    ),
}


class MarketSimulation:
    """
    MiroFish-inspired "what-if" simulation for Stage 2 breakouts.
    Spawns 3 agent personas and returns Crowd Conviction Score.
    """

    def __init__(
        self,
        ticker: str,
        seed_df=None,
        auth=None,
        skill_dir: Path | None = None,
        regime_is_bullish: bool | None = None,
    ):
        self.ticker = ticker.upper()
        self.seed_df = seed_df
        self.auth = auth
        self.skill_dir = Path(skill_dir or SKILL_DIR)
        self.regime_is_bullish = regime_is_bullish
        self._env = _load_env()

    def _fetch_seed_data(self) -> tuple[str, Any, dict[str, str]]:
        """Build seed material. Returns (combined seed, dataframe, per-persona packets)."""
        if self.seed_df is not None and not self.seed_df.empty:
            df = _normalize_ohlcv_df(self.seed_df)
        else:
            try:
                from market_data import get_daily_history

                auth = self.auth
                if auth is None:
                    from schwab_auth import DualSchwabAuth

                    auth = DualSchwabAuth(skill_dir=self.skill_dir)
                df = get_daily_history(self.ticker, days=30, auth=auth, skill_dir=self.skill_dir)
                if df.empty:
                    import yfinance as yf

                    from _io_utils import yfinance_call

                    with yfinance_call():
                        t = yf.Ticker(self.ticker)
                        df = _normalize_ohlcv_df(t.history(period="1mo", auto_adjust=True))
            except Exception as e:
                LOG.warning("Seed fetch failed for %s: %s", self.ticker, e)
                text = f"Data fetch failed: {e}"
                return text, None, {"institutional_trend": text, "mean_reversion": text, "retail_fomo": text}
        sections = _seed_sections(df, self.ticker, self.skill_dir)
        news_seed = _get_news_seed(self.ticker, self.skill_dir)
        sections["retail_fomo"] = news_seed
        price_seed = _get_seed_from_df(df, self.ticker, self.skill_dir)
        return f"{price_seed}\n\n{news_seed}", df, sections

    def run(self) -> dict[str, Any]:
        """
        Run simulation. Returns dict with:
        - conviction_score: int -100 to +100
        - summary: str e.g. "Strong Continuation" / "Bull Trap"
        - agent_votes: list of {name, score, reason}
        - seed_preview: str (truncated)
        """
        # Budget check MUST come before seed fetch. After the per-scan LLM
        # budget is exhausted we still get called for every Stage-B ticker;
        # fetching OHLCV/news for hundreds of skips was making SaaS scans
        # look "stuck" for 20+ minutes with the solo worker monopolized.
        if not _mirofish_llm_budget_allow():
            return {
                "simulation_id": f"sim_unavailable_{uuid.uuid4().hex[:12]}",
                "ticker": self.ticker,
                "conviction_score": None,
                "summary": "MiroFish skipped (per-scan LLM budget exhausted)",
                "agent_votes": [],
                "mirofish_disagreement": None,
                "agent_weighting": {
                    "version": 1,
                    "mode": "unavailable",
                    "weights": {
                        "institutional_trend": 0.0,
                        "mean_reversion": 0.0,
                        "retail_fomo": 0.0,
                    },
                    "regime_bucket": "unknown",
                    "applied": False,
                },
                "continuation_probability": None,
                "bull_trap_probability": None,
                "seed_fingerprint": "",
                "seed_preview": "",
                "unavailable_reason": "llm_budget_exhausted",
            }

        fetched = self._fetch_seed_data()
        seed = fetched[0]
        seed_df = fetched[1] if len(fetched) > 1 else None
        sections = (
            fetched[2]
            if len(fetched) > 2 and isinstance(fetched[2], dict)
            else _sections_from_legacy_seed(str(seed or ""))
        )
        seed_fingerprint = compute_seed_fingerprint(seed_df, self.ticker, self.skill_dir) if seed_df is not None else ""

        def _unavailable(reason: str, summary: str) -> dict[str, Any]:
            sim_id = f"sim_unavailable_{uuid.uuid4().hex[:12]}"
            LOG.info("MiroFish unavailable for %s: %s", self.ticker, reason)
            return {
                "simulation_id": sim_id,
                "ticker": self.ticker,
                "conviction_score": None,
                "summary": summary,
                "agent_votes": [],
                "mirofish_disagreement": None,
                "agent_weighting": {
                    "version": 1,
                    "mode": "unavailable",
                    "weights": {
                        "institutional_trend": 0.0,
                        "mean_reversion": 0.0,
                        "retail_fomo": 0.0,
                    },
                    "regime_bucket": "unknown",
                    "applied": False,
                },
                "continuation_probability": None,
                "bull_trap_probability": None,
                "seed_fingerprint": seed_fingerprint,
                "seed_preview": seed[:500] + "..." if len(seed) > 500 else seed,
                "unavailable_reason": reason,
            }

        _mirofish_llm_budget_consume()

        # Retail weight uses headlines only. The trend packet must not move it.
        news_proxy = _estimate_news_sentiment_proxy(str(sections.get("retail_fomo") or ""))

        agent_votes: list[dict[str, Any]] = []
        parsed_agents: list[dict[str, Any]] = []

        # Track how many agents returned a real LLM response. When the LLM is
        # unavailable (no API key, network failure, timeout, exception, etc.),
        # `_call_llm` returns "" and `_parse_agent_response("")` collapses to
        # a neutral conviction_score=0 with bull/cont = 0.5/0.5. Timed-out
        # agents must be excluded from the average — counting them as 0 lets
        # one remaining bearish vote dominate. Conviction is unavailable
        # unless at least 2 of the 3 core agents actually responded.
        llm_response_count = 0
        responded_names: set[str] = set()

        evidence_for = {
            "institutional_trend": "trend",
            "mean_reversion": "extension",
            "retail_fomo": "headlines",
        }
        live_systems, shadow_systems, prompt_bindings = _persona_systems(self.skill_dir)
        for name, system in live_systems.items():
            text = _call_llm(_persona_user_prompt(name, sections), system, self._env)
            responded = bool((text or "").strip())
            if responded:
                llm_response_count += 1
                responded_names.add(name)
            parsed = _parse_agent_response(text)
            parsed["name"] = name
            parsed["responded"] = responded
            parsed_agents.append(parsed)

        if llm_response_count == 0:
            # Downstream treats conviction_score=None as "no MiroFish opinion".
            return _unavailable("no_llm_response", "MiroFish unavailable (no LLM)")
        if llm_response_count < 2:
            return _unavailable(
                "insufficient_core_agents",
                "MiroFish unavailable (fewer than 2 core agents responded)",
            )

        # Convert each agent's probabilities+alignments into a bounded conviction_score.
        # Also populate backward-compatible `score` and `reason` fields.
        for a in parsed_agents:
            cont = float(a.get("continuation_probability", 0.5))
            bull = float(a.get("bull_trap_probability", 0.5))
            base_signal = max(-1.0, min(1.0, cont - bull))  # [-1,1]
            base_score = base_signal * 100.0  # [-100,100]

            vcp_alignment = max(-1.0, min(1.0, float(a.get("vcp_alignment", 0.0))))
            sma_alignment = max(-1.0, min(1.0, float(a.get("sma_alignment", 0.0))))
            persona_component = 100.0 * (0.5 * vcp_alignment + 0.5 * sma_alignment)  # [-100,100]

            agent_score = 0.7 * base_score + 0.3 * persona_component
            agent_score_int = int(round(max(-100.0, min(100.0, agent_score))))

            key_drivers = a.get("key_drivers") or []
            if not isinstance(key_drivers, list):
                key_drivers = [str(key_drivers)]
            key_drivers = [str(s) for s in key_drivers if str(s).strip()][:5]

            reason = (a.get("reason") or "").strip()
            if not reason and key_drivers:
                reason = " | ".join(key_drivers[:3])

            if not a.get("responded"):
                continue
            agent_votes.append(
                {
                    "name": a.get("name"),
                    "evidence": evidence_for.get(str(a.get("name") or ""), "trend"),
                    # Backward compatible fields (Discord embed / viewer).
                    "score": agent_score_int,
                    "reason": reason[:200] if reason else "",
                    # Strict JSON schema fields (for robustness/scoring).
                    "conviction_score": agent_score_int,
                    "bull_trap_probability": float(a.get("bull_trap_probability", 0.5)),
                    "continuation_probability": float(a.get("continuation_probability", 0.5)),
                    "key_drivers": key_drivers,
                    "vcp_alignment": vcp_alignment,
                    "sma_alignment": sma_alignment,
                    "horizon": a.get("horizon") or "1-2 weeks",
                    "responded": True,
                }
            )

        def _get_agent(name: str) -> dict[str, Any] | None:
            for a in parsed_agents:
                if a.get("name") == name and a.get("responded"):
                    return a
            return None

        inst = _get_agent("institutional_trend")
        mean = _get_agent("mean_reversion")
        retail = _get_agent("retail_fomo")

        inst_weight = 0.0
        if inst is not None:
            inst_sma_alignment = max(-1.0, min(1.0, float(inst.get("sma_alignment", 0.0))))
            inst_weight = 1.0 + 0.9 * abs(inst_sma_alignment) + 0.3 * max(0.0, inst_sma_alignment)

        # Mean-reversion keeps a constant weight. Amplifying it with
        # bull_trap_probability made a single bearish vote dominate when
        # the other agents timed out.
        mean_weight = 1.0 if mean is not None else 0.0

        # Retail weighted by prompt news proxy (heuristic).
        retail_sentiment = max(-1.0, min(1.0, float(news_proxy)))
        retail_weight = max(0.2, 1.0 + 0.6 * retail_sentiment) if retail is not None else 0.0

        base_weights = {
            "institutional_trend": float(inst_weight),
            "mean_reversion": float(mean_weight),
            "retail_fomo": float(retail_weight),
        }
        try:
            from agent_intelligence import compute_vote_disagreement, resolve_dynamic_weights

            dynamic_weights, weighting_meta = resolve_dynamic_weights(
                base_weights=base_weights,
                skill_dir=self.skill_dir,
                regime_is_bullish=self.regime_is_bullish,
            )
            disagreement = compute_vote_disagreement(agent_votes)
        except Exception as e:
            LOG.debug("Dynamic weighting unavailable for %s: %s", self.ticker, e)
            dynamic_weights = {
                "institutional_trend": 1.0,
                "mean_reversion": 1.0,
                "retail_fomo": 1.0,
            }
            weighting_meta = {
                "version": 1,
                "mode": "off",
                "weights": dynamic_weights,
                "regime_bucket": "unknown",
                "applied": False,
            }
            disagreement = 0.0

        def _score_for_agent(agent_name: str) -> int:
            for v in agent_votes:
                if v.get("name") == agent_name:
                    return int(v.get("score", 0))
            return 0

        inst_score = _score_for_agent("institutional_trend")
        mean_score = _score_for_agent("mean_reversion")
        retail_score = _score_for_agent("retail_fomo")

        # Legacy weights are used unless MIROFISH_WEIGHTING_MODE=live.
        legacy_weights = {
            "institutional_trend": float(inst_weight),
            "mean_reversion": float(mean_weight),
            "retail_fomo": float(retail_weight),
        }
        use_weights = dict(dynamic_weights if bool(weighting_meta.get("applied")) else legacy_weights)
        for agent_name in ("institutional_trend", "mean_reversion", "retail_fomo"):
            if agent_name not in responded_names:
                use_weights[agent_name] = 0.0
        weight_sum = sum(use_weights.values())
        if weight_sum <= 0:
            final_score_int = 0
            overall_cont = 0.5
            overall_bull = 0.5
        else:
            final_score = (
                (use_weights.get("institutional_trend", 0.0) * inst_score)
                + (use_weights.get("mean_reversion", 0.0) * mean_score)
                + (use_weights.get("retail_fomo", 0.0) * retail_score)
            ) / weight_sum
            final_score_int = int(round(max(-100.0, min(100.0, final_score))))

            def _p(agent: dict[str, Any], k: str, default: float) -> float:
                return max(0.0, min(1.0, float(agent.get(k, default))))

            inst_d = inst or {}
            mean_d = mean or {}
            retail_d = retail or {}
            inst_cont = _p(inst_d, "continuation_probability", 0.5)
            inst_bull = _p(inst_d, "bull_trap_probability", 0.5)
            mean_cont = _p(mean_d, "continuation_probability", 0.5)
            mean_bull = _p(mean_d, "bull_trap_probability", 0.5)
            retail_cont = _p(retail_d, "continuation_probability", 0.5)
            retail_bull = _p(retail_d, "bull_trap_probability", 0.5)

            overall_cont = (
                (use_weights.get("institutional_trend", 0.0) * inst_cont)
                + (use_weights.get("mean_reversion", 0.0) * mean_cont)
                + (use_weights.get("retail_fomo", 0.0) * retail_cont)
            ) / weight_sum
            overall_bull = (
                (use_weights.get("institutional_trend", 0.0) * inst_bull)
                + (use_weights.get("mean_reversion", 0.0) * mean_bull)
                + (use_weights.get("retail_fomo", 0.0) * retail_bull)
            ) / weight_sum

        diff = overall_cont - overall_bull
        if diff >= 0.25 and overall_cont >= 0.6:
            summary = "Strong Continuation"
        elif diff >= 0.10 and overall_cont >= 0.55:
            summary = "Moderate Continuation"
        elif diff <= -0.25 and overall_bull >= 0.6:
            summary = "Bull Trap"
        elif diff <= -0.10 and overall_bull >= 0.52:
            summary = "Moderate Pullback"
        else:
            summary = "Neutral / Mixed"

        sim_id = f"sim_{uuid.uuid4().hex[:12]}"
        result = {
            "simulation_id": sim_id,
            "ticker": self.ticker,
            "conviction_score": int(final_score_int),
            "summary": summary,
            "agent_votes": agent_votes,
            "mirofish_disagreement": float(disagreement),
            "agent_weighting": weighting_meta,
            # Scenario probabilities (useful for scoring & UI).
            "continuation_probability": float(overall_cont),
            "bull_trap_probability": float(overall_bull),
            "seed_fingerprint": seed_fingerprint,
            "persona_prompt_version": MIROFISH_PROMPT_VERSION,
            "seed_preview": seed[:500] + "..." if len(seed) > 500 else seed,
            "shadow_agent_votes": _shadow_persona_votes(sections, shadow_systems, self._env),
            "prompt_versions": prompt_bindings,
            "agents_responded": int(llm_response_count),
        }
        if prompt_bindings:
            try:
                from core.tab_agent import record_scan_prompt_use

                record_scan_prompt_use(
                    self.skill_dir,
                    tab_id="today",
                    ticker=self.ticker,
                    bindings=prompt_bindings,
                )
            except Exception as exc:
                LOG.debug("Prompt attribution skipped for %s: %s", self.ticker, exc)
        try:
            from core.llm_endpoint import resolve_daytime_llm_endpoint

            endpoint = resolve_daytime_llm_endpoint(self._env)
            result["llm_provider"] = endpoint.provider
            result["llm_model"] = endpoint.model
        except Exception as e:
            LOG.debug("LLM endpoint stamp skipped for %s: %s", self.ticker, e)
        _persist_simulation(sim_id, result, self.skill_dir)
        return result


MIROFISH_CACHE_FILE = ".mirofish_cache.json"

# Per-process budget for fresh LLM simulations. SaaS Celery workers use an
# ephemeral tenant skill_dir, so the on-disk MiroFish cache is wiped every
# scan unless MIROFISH_CACHE_DIR points at a shared path. Without a budget,
# Stage B can issue 3 OpenAI calls per shortlist ticker and hang for 30+ min
# on a solo 512MB worker.
_LLM_TICKER_BUDGET: dict[str, int] = {"used": 0}


def reset_mirofish_llm_budget() -> None:
    """Reset the per-scan MiroFish LLM ticker budget (call at scan start)."""
    _LLM_TICKER_BUDGET["used"] = 0


def _mirofish_llm_budget_limit() -> int | None:
    raw = (os.environ.get("MIROFISH_MAX_LLM_TICKERS_PER_SCAN") or "").strip()
    if not raw:
        return None
    try:
        limit = int(raw)
    except ValueError:
        return None
    if limit < 0:
        return None
    return limit


def _mirofish_llm_budget_allow() -> bool:
    limit = _mirofish_llm_budget_limit()
    if limit is None:
        return True
    return int(_LLM_TICKER_BUDGET["used"]) < limit


def _mirofish_llm_budget_consume() -> None:
    _LLM_TICKER_BUDGET["used"] = int(_LLM_TICKER_BUDGET["used"]) + 1


def _persist_simulation(sim_id: str, result: dict[str, Any], skill_dir: Path | None = None) -> None:
    """Write simulation result to mirofish_sims/{sim_id}.json for viewer consumption."""
    from _io_utils import atomic_write_json

    sim_dir = (skill_dir or SKILL_DIR) / "mirofish_sims"
    try:
        sim_dir.mkdir(parents=True, exist_ok=True)
        path = sim_dir / f"{sim_id}.json"
        atomic_write_json(path, result, indent=2)
        LOG.debug("Persisted simulation %s to %s", sim_id, path)
    except Exception as e:
        LOG.warning("Failed to persist simulation %s: %s", sim_id, e)


def _get_cache_path(skill_dir: Path | None) -> Path:
    # Prefer an explicit shared cache dir so SaaS temp tenant dirs do not
    # discard MiroFish results between scans.
    shared = (os.environ.get("MIROFISH_CACHE_DIR") or "").strip() or (
        os.environ.get("SAAS_SHARED_CACHE_DIR") or ""
    ).strip()
    if shared:
        base = Path(shared)
        try:
            base.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            LOG.warning("MiroFish shared cache dir unavailable (%s): %s", base, exc)
            return (skill_dir or SKILL_DIR) / MIROFISH_CACHE_FILE
        return base / MIROFISH_CACHE_FILE
    return (skill_dir or SKILL_DIR) / MIROFISH_CACHE_FILE


def cache_conviction(ticker: str, result: dict, skill_dir: Path | None = None) -> None:
    """Cache conviction score in .mirofish_cache.json (separate from watchlist cache).

    Skips writes when the result has no conviction score (i.e. MiroFish ran
    in "unavailable" mode because the LLM was unreachable). Caching a
    placeholder would mask a real run for the cache TTL even after the
    operator fixes their API key.
    """
    if result is None or result.get("conviction_score") is None:
        return
    import time

    cache_path = _get_cache_path(skill_dir)
    data: dict[str, Any] = {}
    if cache_path.exists():
        try:
            data = json.loads(cache_path.read_text())
        except Exception:
            data = {}
    scores = dict(data.get("mirofish_scores") or {})
    scores[ticker.upper()] = {
        "conviction_score": result["conviction_score"],
        "summary": result["summary"],
        "agent_votes": result.get("agent_votes", []),
        "simulation_id": result.get("simulation_id"),
        "seed_fingerprint": result.get("seed_fingerprint"),
        "continuation_probability": result.get("continuation_probability"),
        "bull_trap_probability": result.get("bull_trap_probability"),
        "mirofish_disagreement": result.get("mirofish_disagreement"),
        "agent_weighting": result.get("agent_weighting"),
        "llm_model": result.get("llm_model"),
        "llm_provider": result.get("llm_provider"),
        "persona_prompt_version": result.get("persona_prompt_version"),
        "timestamp": time.time(),
    }
    data["mirofish_scores"] = scores
    try:
        from _io_utils import atomic_write_json

        atomic_write_json(cache_path, data, indent=0)
    except Exception as e:
        LOG.warning("Conviction cache write failed: %s", e)


def export_mirofish_json(result: dict[str, Any]) -> str:
    """
    Export MiroFish simulation result as formatted JSON for display or storage.
    Includes simulation_id, conviction_score, summary, and agent_votes.
    """
    export = {
        "simulation_id": result.get("simulation_id"),
        "conviction_score": result.get("conviction_score", 0),
        "summary": result.get("summary", ""),
        "agent_votes": result.get("agent_votes", []),
    }
    return json.dumps(export, indent=2)


def public_mirofish_view(result: dict[str, Any] | None) -> dict[str, Any]:
    """Simulation payload safe to attach on a signal. Drops nothing secret; seed text stays in seed_preview."""
    if not isinstance(result, dict):
        return {}
    return {key: value for key, value in result.items() if key not in _PUBLIC_MIROFISH_DROP}


def get_cached_conviction(
    ticker: str,
    skill_dir: Path | None = None,
    max_age_hours: float = 24,
    seed_fingerprint: str | None = None,
    llm_model: str | None = None,
    prompt_version: str | None = None,
) -> dict | None:
    """Get cached conviction if fresh. Returns None if missing or stale."""
    import time

    cache_path = _get_cache_path(skill_dir)
    if not cache_path.exists():
        return None
    try:
        data = json.loads(cache_path.read_text())
        scores = data.get("mirofish_scores", {})
        entry = scores.get(ticker.upper())
        if not entry:
            return None
        age_h = (time.time() - entry.get("timestamp", 0)) / 3600
        if age_h > max_age_hours:
            return None
        if seed_fingerprint is not None:
            if entry.get("seed_fingerprint") != seed_fingerprint:
                return None
        if llm_model is not None and str(entry.get("llm_model") or "") != str(llm_model):
            return None
        if prompt_version is not None and str(entry.get("persona_prompt_version") or "") != str(prompt_version):
            return None
        return entry
    except Exception:
        return None
