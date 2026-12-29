"""Offline research price source for ``backtest.py``.

Reads the EODHD compact store and the recovered Sharadar sidecar. Each
membership spell resolves to one security, independent of how far the replay
later extends, and one unsplit price series. A local file is accepted only
when a Sharadar reference series confirms it. Nothing is fetched remotely and
no store is modified.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

LOG = logging.getLogger(__name__)

SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = SKILL_DIR.parent
DEFAULT_COMPACT_DIR = REPO_ROOT / "data" / "eodhd" / "compact"
DEFAULT_US_ALL_DIR = REPO_ROOT / "data" / "eodhd" / "us_all" / "compact"
DEFAULT_SHARADAR_DIR = SKILL_DIR / "validation_artifacts" / "omega2" / "recovered" / "sharadar"
DEFAULT_COVERAGE_REPORT = SKILL_DIR / "validation_artifacts" / "omega2" / "data_coverage.json"

PRICE_BASIS = "split_adjusted_ohlc_not_dividend_adjusted"
MAX_GAP_DAYS = 30
MIN_RETURN_AGREEMENT = 0.8
MIN_OVERLAP_SHARE = 0.5
COLLAPSE_RATIO = 0.25
COLLAPSE_HOLD_SESSIONS = 2
COLLAPSE_RECOVERY_MULT = 2.0
COLLAPSE_LOOKAHEAD = 30

# The 30 local-vs-Sharadar identity disagreements recorded in
# validation_artifacts/omega2/data_coverage.json: (universe, ticker, sharadar).
IDENTITY_DISAGREEMENTS: tuple[tuple[str, str, str], ...] = (
    ("sp500_pit", "BBBY", "BBBYQ"),
    ("sp500_pit", "BBT", "TFC"),
    ("sp1500_compact", "COHR", "COHR1"),
    ("sp1500_compact", "COR", "COR2"),
    ("sp1500_compact", "CZR", "CZR2"),
    ("sp1500_compact", "DLPH", "DLPH"),
    ("sp1500_compact", "DOC", "DOC2"),
    ("sp1500_compact", "RBC", "RRX"),
    ("sp1500_compact", "SPWR_OLD", "SPWR"),
    ("sp1500_compact", "WTW", "WGHTQ"),
    ("sp1500_compact", "AXON", "SIOX"),
    ("sp1500_compact", "BGC", "BGC2"),
    ("sp1500_compact", "CADE", "CADE3"),
    ("sp1500_compact", "CECO", "PRDO"),
    ("sp1500_compact", "COHR", "COHR1"),
    ("sp1500_compact", "COHR", "COHR1"),
    ("sp1500_compact", "COR", "COR2"),
    ("sp1500_compact", "EE", "EE1"),
    ("sp1500_compact", "ELME", "ELMES"),
    ("sp1500_compact", "GCI", "TDAY"),
    ("sp1500_compact", "RPT_OLD", "RPT1"),
    ("sp1500_compact", "SPWR_OLD", "SPWR"),
    ("sp1500_compact", "SUPN", "SUPN1"),
    ("sp1500_compact", "WRE", "ELMES"),
    ("sp1500_compact", "XPER", "XPER"),
    ("sp1500_compact", "BBT", "TFC"),
    ("sp1500_compact", "DV", "CVSA"),
    ("sp1500_compact", "GRUB", "GRUB1"),
    ("sp1500_compact", "ACET", "ACETQ"),
    ("sp1500_compact", "FG", "FG2"),
)

_OHLCV = ["open", "high", "low", "close", "volume"]


def _coverage_mod() -> Any:
    from scripts import report_data_coverage

    return report_data_coverage


def _empty() -> pd.DataFrame:
    return pd.DataFrame(columns=_OHLCV, index=pd.DatetimeIndex([], name="date"))


def _read_frame(path: Path) -> pd.DataFrame | None:
    try:
        raw = pd.read_parquet(path)
    except Exception as exc:
        LOG.warning("Research price file unreadable %s: %s", path, exc)
        return None
    raw.columns = [str(c).strip().lower() for c in raw.columns]
    if "date" in raw.columns:
        raw = raw.set_index("date")
    if raw.empty or any(c not in raw.columns for c in _OHLCV):
        return None
    out = raw[_OHLCV].apply(pd.to_numeric, errors="coerce").astype(float)
    idx = pd.DatetimeIndex(pd.to_datetime(out.index))
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    out.index = idx.normalize()
    out.index.name = "date"
    out = out.sort_index()
    out = out[~out.index.duplicated(keep="last")]
    return out.dropna(subset=["close"])


def _days(index: pd.DatetimeIndex) -> np.ndarray:
    return index.to_numpy().astype("datetime64[D]").astype(np.int64)


def _to_date(day: int) -> date:
    return date(1970, 1, 1) + timedelta(days=int(day))


def _day(value: date | str) -> int:
    d = value if isinstance(value, date) else date.fromisoformat(str(value)[:10])
    return (d - date(1970, 1, 1)).days


def _clip(frame: pd.DataFrame, lo: int, hi: int) -> pd.DataFrame:
    d = _days(frame.index)
    return frame.loc[(d >= lo) & (d <= hi)]


def _segments(frame: pd.DataFrame) -> list[pd.DataFrame]:
    """Split a series wherever bars stop for more than ``MAX_GAP_DAYS``."""
    if frame.empty:
        return []
    d = _days(frame.index)
    cuts = np.flatnonzero(np.diff(d) > MAX_GAP_DAYS) + 1
    bounds = [0, *cuts.tolist(), len(frame)]
    return [frame.iloc[a:b] for a, b in zip(bounds, bounds[1:])]


def _overlap_days(frame: pd.DataFrame, spans: list[tuple[int, int]]) -> int:
    if frame.empty:
        return 0
    d = _days(frame.index)
    mask = np.zeros(d.size, dtype=bool)
    for lo, hi in spans:
        mask |= (d >= lo) & (d <= hi)
    return int(mask.sum())


def _span_share(frame: pd.DataFrame, spans: list[tuple[int, int]]) -> float:
    if frame.empty or not spans:
        return 0.0
    d = _days(frame.index)
    first, last = int(d[0]), int(d[-1])
    total = sum(hi - lo + 1 for lo, hi in spans)
    hit = sum(max(0, min(hi, last) - max(lo, first) + 1) for lo, hi in spans)
    return hit / total if total else 0.0


def series_corruption(frame: pd.DataFrame) -> dict[str, Any] | None:
    """Reject a split-adjusted path with an unreversed multi-session collapse."""
    if frame is None or frame.empty or "close" not in frame.columns:
        return None
    close = pd.to_numeric(frame["close"], errors="coerce").to_numpy(dtype=float)
    n = int(close.size)
    for i in range(1, n):
        prev = float(close[i - 1])
        cur = float(close[i])
        if not (prev > 0 and cur > 0) or (cur / prev) >= COLLAPSE_RATIO:
            continue
        held = 1
        recovered = False
        trough = cur
        for j in range(i, min(n, i + COLLAPSE_LOOKAHEAD)):
            px = float(close[j])
            if not (px > 0):
                continue
            trough = min(trough, px)
            if px / prev < 0.40:
                held += 1 if j > i else 0
            if px >= 0.5 * prev or (trough > 0 and px >= COLLAPSE_RECOVERY_MULT * trough and px / prev >= 0.30):
                recovered = True
                break
        if held >= COLLAPSE_HOLD_SESSIONS or recovered:
            first = pd.Timestamp(frame.index[i])
            return {
                "reason": "unreversed_collapse",
                "first_date": first.date().isoformat(),
                "prior_close": round(prev, 6),
                "collapse_close": round(cur, 6),
                "held_sessions": int(held),
                "recovered": bool(recovered),
            }
    return None


def _agreement(a: pd.DataFrame, b: pd.DataFrame) -> float | None:
    common = a.index.intersection(b.index)
    if len(common) < 30:
        return None
    x = a.loc[common, "close"].to_numpy(dtype=float)
    y = b.loc[common, "close"].to_numpy(dtype=float)
    ok = (x > 0) & (y > 0)
    if ok.sum() < 30:
        return None
    return float(np.mean(np.abs(np.diff(np.log(x[ok])) - np.diff(np.log(y[ok]))) <= 0.01))


def load_identity_disagreements(report_path: Path | None = DEFAULT_COVERAGE_REPORT) -> list[tuple[str, str, str]]:
    rows = list(IDENTITY_DISAGREEMENTS)
    seen = set(rows)
    if report_path is not None and report_path.is_file():
        try:
            payload = json.loads(report_path.read_text(encoding="utf-8"))
            universes = (payload.get("recovery") or {}).get("universes") or {}
            for name, block in universes.items():
                for ex in ((block or {}).get("local_vs_sharadar_identity") or {}).get("examples") or []:
                    key = (str(name), str(ex.get("ticker") or "").upper(), str(ex.get("sharadar") or "").upper())
                    if key[1] and key[2] and key not in seen:
                        seen.add(key)
                        rows.append(key)
        except (OSError, ValueError, AttributeError) as exc:
            LOG.warning("Coverage report unreadable %s: %s", report_path, exc)
    return rows


@dataclass
class _Spell:
    code: str
    start: int | None
    end: int | None
    index: str
    name: str = ""
    excluded: bool = False
    delisted: bool | None = None
    identity: dict[str, Any] = field(default_factory=dict)


class ResearchPriceSource:
    """Dated security resolver over the local research price stores."""

    def __init__(
        self,
        *,
        compact_dir: Path | None = None,
        sharadar_dir: Path | None = None,
        us_all_dir: Path | None = None,
        coverage_report: Path | None = DEFAULT_COVERAGE_REPORT,
        disagreements: list[tuple[str, str, str]] | None = None,
    ) -> None:
        self.compact_dir = Path(compact_dir or DEFAULT_COMPACT_DIR)
        self.sharadar_dir = Path(sharadar_dir or DEFAULT_SHARADAR_DIR)
        cov = _coverage_mod()
        self._cov = cov
        self.eod = cov.BarStore("compact_eod", self.compact_dir / "eod")
        self.extra = cov.BarStore("compact_eod_extra", self.compact_dir / "eod_extra")
        self.sharadar = cov.BarStore("sharadar", self.sharadar_dir / "prices")
        if us_all_dir is None and compact_dir is None:
            us_all_dir = DEFAULT_US_ALL_DIR
        self.us_all = cov.BarStore("us_all_compact", Path(us_all_dir) if us_all_dir else self.compact_dir / "_none")
        if not self.eod.files:
            raise FileNotFoundError(f"EODHD compact store missing: {self.compact_dir / 'eod'}")
        if not (self.sharadar_dir / "tickers.parquet").is_file():
            raise FileNotFoundError(f"Sharadar sidecar missing: {self.sharadar_dir}")

        def table(name: str) -> pd.DataFrame:
            path = self.sharadar_dir / f"{name}.parquet"
            return pd.read_parquet(path) if path.is_file() else pd.DataFrame()

        self.index = cov.SharadarIndex(table("tickers"), table("actions"))
        self.events = table("sp500")
        self.store_end = max(int(r["last"]) for r in self.index.rows.values())
        self.disagreements = (
            list(disagreements) if disagreements is not None else load_identity_disagreements(coverage_report)
        )
        self._blocked_pairs = {(t.upper(), s.upper()) for _, t, s in self.disagreements}
        self._blocked_tickers = {t for t, _ in self._blocked_pairs}

        self._old_variants: dict[str, list[str]] = defaultdict(list)
        for key in self.eod.files:
            if "_OLD" in key:
                self._old_variants[cov.base_code(key)].append(key)
        self._us_all_old: dict[str, list[str]] = defaultdict(list)
        for key in self.us_all.files:
            if "_OLD" in key:
                self._us_all_old[cov.base_code(key)].append(key)

        self._compact_meta: dict[tuple[str, int | None, int | None], _Spell] = {}
        kept, _ = cov.load_spells(self.compact_dir / "membership_spells.csv")
        excluded, _ = cov.load_spells(self.compact_dir / "excluded_spells.csv", excluded=True)
        for s in kept:
            self._compact_meta[(s.key, s.start, s.end)] = _Spell(
                s.code, s.start, s.end, s.index, s.name, False, s.delisted
            )
        self.excluded_spells = [_Spell(s.code, s.start, s.end, s.index, s.name, True, s.delisted) for s in excluded]
        self._excluded_keys = {(s.code.upper(), s.start, s.end) for s in self.excluded_spells}
        self._spells: dict[str, list[_Spell]] = {}
        self._allowed: dict[str, list[tuple[date, date]]] = {}
        self._frames: dict[Path, pd.DataFrame | None] = {}
        self._alias_drop: set[str] = set()
        self._canonical: dict[str, str] = {}
        self._fixed_ident: dict[str, dict[str, Any]] = {}
        self.records: dict[str, dict[str, Any]] = {}

    # ------------------------------------------------------------ membership

    def attach_membership(self, book: Any, *, index_name: str = "sp1500", include_excluded: bool = True) -> Any:
        """Return a membership book for this source, optionally adding excluded spells."""
        from sp1500_membership import MembershipBook

        intervals = {sym: list(spans) for sym, spans in book.intervals.items()}
        if include_excluded:
            for s in self.excluded_spells:
                if index_name == "sp500" and s.index != "sp500":
                    continue
                span = (
                    date.min if s.start is None else _to_date(s.start),
                    date.max if s.end is None else _to_date(s.end),
                )
                spans = intervals.setdefault(s.code.upper(), [])
                if span not in spans:
                    spans.append(span)
        self._index_name = index_name
        self._spells = {}
        self._allowed = {}
        all_spells: list[_Spell] = []
        for sym, spans in intervals.items():
            for start, end in spans:
                lo = None if start == date.min else _day(start)
                hi = None if end == date.max else _day(end)
                key = (sym, lo, hi)
                meta = self._compact_meta.get(key)
                if meta is not None:
                    spell = _Spell(meta.code, lo, hi, meta.index, meta.name, False, meta.delisted)
                elif key in self._excluded_keys:
                    ex = next(s for s in self.excluded_spells if (s.code.upper(), s.start, s.end) == key)
                    spell = _Spell(ex.code, lo, hi, ex.index, ex.name, True, ex.delisted)
                else:
                    spell = _Spell(sym, lo, hi, "sp500" if index_name == "sp500" else "sp1500")
                self._spells.setdefault(sym, []).append(spell)
                all_spells.append(spell)
        self._resolve(all_spells)
        self._collapse_permanent_ids()
        self._publish_resolved_membership()
        return MembershipBook(intervals)

    def _spell_interval(self, spell: _Spell) -> tuple[date, date]:
        return (
            date.min if spell.start is None else _to_date(spell.start),
            date.max if spell.end is None else _to_date(spell.end),
        )

    def _publish_resolved_membership(self) -> None:
        """Allow only spells whose own identity is resolved.

        Eligibility for a spell must not depend on whether a later replay
        window reaches a subsequent spell of the same ticker.
        """
        self._allowed = {}
        for code, spells in self._spells.items():
            if code in self._alias_drop or code in self._blocked_tickers:
                self._allowed[code] = []
                continue
            spans: list[tuple[date, date]] = []
            for spell in spells:
                ident = spell.identity or {}
                if ident.get("status") != "resolved":
                    continue
                sec = str(ident.get("ticker") or "").upper()
                if (code, sec) in self._blocked_pairs:
                    continue
                spans.append(self._spell_interval(spell))
            self._allowed[code] = spans

    def _security_key(self, ident: dict[str, Any], fallback: str) -> str:
        perma = str(ident.get("permaticker") or "").strip()
        if ident.get("status") == "resolved" and perma:
            return f"perma:{perma}"
        ticker = str(ident.get("ticker") or "").strip().upper()
        if ident.get("status") == "resolved" and ticker:
            return f"sec:{ticker}"
        return f"ticker:{fallback.upper()}"

    def _collapse_permanent_ids(self) -> None:
        groups: dict[str, set[str]] = defaultdict(set)
        resolved_name: dict[str, str] = {}
        for code, spells in self._spells.items():
            for spell in spells:
                key = self._security_key(spell.identity, code)
                groups[key].add(code)
                if spell.identity.get("status") == "resolved":
                    resolved_name[key] = str(spell.identity.get("ticker") or code).upper()
        self._alias_drop = set()
        self._canonical = {}
        for key, names in groups.items():
            if len(names) < 2:
                only = next(iter(names))
                self._canonical[only] = only
                continue
            preferred = resolved_name.get(key)
            keep = preferred if preferred in names else sorted(names)[0]
            self._canonical[keep] = keep
            for name in names:
                self._canonical[name] = keep
                if name != keep:
                    self._alias_drop.add(name)

    def collapse_universe(self, universe: list[str]) -> dict[str, Any]:
        """Drop tickers that share a permanent id with a kept alias."""
        if not self._spells:
            self._resolve_fixed_identities(universe)
            self._collapse_fixed_permanent_ids()
        kept: dict[str, str] = {}
        dropped: list[dict[str, str]] = []
        out: list[str] = []
        seen: set[str] = set()
        names = {str(t).upper() for t in universe}
        for raw in universe:
            code = str(raw).upper()
            canon = self._canonical.get(code, code)
            if code in self._alias_drop or (canon != code and canon in names):
                dropped.append({"ticker": code, "kept": canon, "reason": "duplicate_permanent_id"})
                continue
            if canon in seen:
                dropped.append({"ticker": code, "kept": canon, "reason": "duplicate_permanent_id"})
                continue
            seen.add(canon)
            kept[code] = canon
            out.append(code)
        return {"universe": out, "dropped": dropped, "kept": kept}

    def _resolve_fixed_identities(self, universe: list[str]) -> None:
        cov = self._cov
        for raw in universe:
            code = str(raw).upper()
            probe = cov.Spell(code, self.store_end - 5, self.store_end, "sp1500")
            self._fixed_ident[code] = self.index.resolve(probe, self.store_end - 5, self.store_end)

    def _collapse_fixed_permanent_ids(self) -> None:
        groups: dict[str, set[str]] = defaultdict(set)
        resolved_name: dict[str, str] = {}
        for code, ident in self._fixed_ident.items():
            key = self._security_key(ident, code)
            groups[key].add(code)
            if ident.get("status") == "resolved":
                resolved_name[key] = str(ident.get("ticker") or code).upper()
        self._alias_drop = set()
        self._canonical = {}
        for key, names in groups.items():
            preferred = resolved_name.get(key)
            keep = preferred if preferred in names else sorted(names)[0]
            self._canonical[keep] = keep
            for name in names:
                self._canonical[name] = keep
                if name != keep:
                    self._alias_drop.add(name)

    def _resolve(self, spells: list[_Spell]) -> None:
        cov = self._cov
        raw = [cov.Spell(s.code, s.start, s.end, s.index, s.name, s.delisted, s.excluded) for s in spells]
        # Resolve each spell on its own window so a long history is not diluted.
        floor = cov.day_num("2000-01-03")
        paired = cov.match_sp500_events(raw, self.events) if not self.events.empty else {}
        for i, (spell, r) in enumerate(zip(spells, raw)):
            lo = max(floor, r.start if r.start is not None else floor)
            hi = min(self.store_end, r.end if r.end is not None else self.store_end)
            res = self.index.resolve(r, lo, hi) if lo <= hi else {"status": "outside_window"}
            event = paired.get(i)
            if event is not None:
                ticker = str(event["ticker"]).upper()
                rec = self.index.rows.get(ticker)
                if rec is not None:
                    res = {
                        "status": "resolved",
                        "ticker": ticker,
                        "permaticker": str(rec.get("permaticker") or ""),
                        "how": "sp500_removal_event",
                        "name": rec.get("name"),
                        "isdelisted": rec.get("isdelisted") == "Y",
                        "firstpricedate": rec.get("firstpricedate"),
                        "lastpricedate": rec.get("lastpricedate"),
                    }
            spell.identity = res

    def membership_view(self, book: Any) -> Any:
        """Membership restricted to the security chosen for each ticker."""
        from sp1500_membership import MembershipBook

        intervals = dict(book.intervals)
        intervals.update(self._allowed)
        return MembershipBook(intervals)

    # ------------------------------------------------------------ prices

    def _frame(self, store: Any, code: str) -> pd.DataFrame | None:
        path = store.files.get(code.upper())
        if path is None:
            return None
        if path not in self._frames:
            self._frames[path] = _read_frame(path)
        return self._frames[path]

    def _release(self) -> None:
        self._frames.clear()

    def benchmark(self, symbol: str, start: str, end: str) -> tuple[pd.DataFrame, dict[str, Any]]:
        """SPY and sector ETF bars from the compact ETF store."""
        code = symbol.upper()
        for store in (self.extra, self.eod):
            frame = self._frame(store, code)
            if frame is not None:
                out = _clip(frame, _day(start), _day(end)).copy()
                self._release()
                return out, self._meta("eodhd_compact", f"{store.name}:{code}", out)
        return _empty(), self._meta("research_local", "missing_benchmark", _empty())

    @staticmethod
    def _meta(provider: str, reason: str, frame: pd.DataFrame, **extra: Any) -> dict[str, Any]:
        return {
            "provider": provider,
            "used_fallback": False,
            "reason": reason,
            "rows": int(len(frame)),
            "cache_status": "off",
            "history_price_basis": PRICE_BASIS,
            **extra,
        }

    def _reject(self, ticker: str, reason: str, **extra: Any) -> tuple[pd.DataFrame, dict[str, Any]]:
        self.records[ticker] = {"ticker": ticker, "status": "excluded", "reason": reason, **extra}
        return _empty(), self._meta("research_local", reason, _empty(), **extra)

    def history(
        self,
        ticker: str,
        fetch_start: str,
        end: str,
        *,
        replay_start: str | None = None,
    ) -> tuple[pd.DataFrame, dict[str, Any]]:
        code = ticker.upper()
        try:
            return self._history(code, _day(fetch_start), _day(replay_start or fetch_start), _day(end))
        finally:
            self._release()

    def _accept_series(
        self,
        code: str,
        frame: pd.DataFrame,
        provider: str,
        source: str,
        info: dict[str, Any],
        f_lo: int,
        hi: int,
    ) -> tuple[pd.DataFrame, dict[str, Any]] | str:
        corrupt = series_corruption(frame)
        if corrupt is not None:
            return str(corrupt["reason"])
        out = _clip(frame, f_lo, hi).copy()
        if out.empty:
            return "no_research_bars"
        self.records[code] = {"ticker": code, "status": "loaded", "provider": provider, **info}
        return out, self._meta(provider, f"{provider}_ok", out, **info)

    def _history(self, code: str, f_lo: int, r_lo: int, hi: int) -> tuple[pd.DataFrame, dict[str, Any]]:
        if code in self._alias_drop:
            return self._reject(code, "duplicate_permanent_id", kept=self._canonical.get(code))
        spells = self._spells.get(code)
        if spells is None:
            return self._fixed_history(code, f_lo, r_lo, hi)

        window_hi = min(hi, self.store_end)
        active: list[tuple[_Spell, tuple[int, int]]] = []
        for s in spells:
            lo = max(r_lo, s.start if s.start is not None else r_lo)
            top = min(window_hi, s.end if s.end is not None else window_hi)
            if lo <= top:
                active.append((s, (lo, top)))
        if not active:
            return self._reject(code, "no_membership_in_window")

        groups: dict[str, list[tuple[_Spell, tuple[int, int]]]] = defaultdict(list)
        blocked: list[str] = []
        for s, span in active:
            ident = s.identity
            if ident.get("status") == "resolved":
                sec = str(ident["ticker"]).upper()
                if (code, sec) in self._blocked_pairs:
                    blocked.append(sec)
                    continue
                groups[sec].append((s, span))
            elif code in self._blocked_tickers:
                blocked.append(str(ident.get("status")))
            elif ident.get("status") == "ambiguous":
                continue
            elif s.excluded:
                continue
            else:
                groups[""].append((s, span))
        if not groups:
            if blocked:
                return self._reject(code, "identity_disagreement", securities=sorted(set(blocked)))
            return self._reject(code, "identity_unresolved")

        ordered = sorted(groups.items(), key=lambda kv: -sum(b - a + 1 for _, (a, b) in kv[1]))
        last_reason = "no_research_bars"
        for sec, members in ordered:
            spans = [span for _, span in members]
            choice = self._choose(code, sec, members, spans, f_lo, hi)
            if isinstance(choice, str):
                last_reason = choice
                continue
            provider, source, frame = choice
            chosen_ids = {id(s) for s, _ in members}
            # Keep other spells of the same security outside the window too.
            keep = [
                s
                for s in spells
                if id(s) in chosen_ids
                or (sec and s.identity.get("status") == "resolved" and str(s.identity.get("ticker")).upper() == sec)
            ]
            self._allowed[code] = [self._spell_interval(s) for s in keep]
            ident = members[0][0].identity
            info = {
                "security": sec or None,
                "permaticker": ident.get("permaticker") or None,
                "identity_method": ident.get("how") or ident.get("status"),
                "delisted": bool(ident.get("isdelisted")) if sec else bool(members[0][0].delisted),
                "source": source,
                "other_securities_dropped": sorted(k for k in groups if k != sec and k),
                "disagreements_dropped": sorted(set(blocked)),
            }
            spell_lo = min(s.start if s.start is not None else f_lo for s in keep)
            spell_hi = max(s.end if s.end is not None else hi for s in keep)
            clipped = _clip(frame, max(f_lo, spell_lo - 420), min(hi, spell_hi))
            accepted = self._accept_series(code, clipped, provider, source, info, f_lo, hi)
            if isinstance(accepted, str):
                last_reason = accepted
                continue
            return accepted
        return self._reject(code, last_reason)

    def _local_candidates(self, code: str, members: list[tuple[_Spell, tuple[int, int]]]) -> list[tuple[str, bool]]:
        """(file code, needs_verification) pairs from the compact store."""
        out: list[tuple[str, bool]] = []
        excluded_only = all(s.excluded for s, _ in members)
        if not excluded_only and code in self.eod:
            out.append((code, False))
        base = self._cov.base_code(code)
        if "_OLD" not in code:
            if base != code and base in self.eod and not excluded_only:
                out.append((base, False))
            for variant in sorted(self._old_variants.get(base, [])):
                out.append((variant, True))
        return out

    def _choose(
        self,
        code: str,
        sec: str,
        members: list[tuple[_Spell, tuple[int, int]]],
        spans: list[tuple[int, int]],
        f_lo: int,
        hi: int,
    ) -> tuple[str, str, pd.DataFrame] | str:
        if not sec:
            return "identity_unresolved"
        rec = self.index.rows.get(sec) if sec else None
        life_lo = int(rec["first"]) if rec else -(10**7)
        life_hi = int(rec["last"]) if rec else 10**7
        # A still-listed security may have a few newer local bars.
        if rec and rec.get("isdelisted") != "Y" and life_hi >= self.store_end - 10:
            life_hi = 10**7
        shar = self._frame(self.sharadar, sec) if sec else None
        if shar is not None:
            shar = _clip(shar, life_lo, life_hi)
        ended = any(s.end is not None or s.excluded for s, _ in members)
        use_sharadar = shar is not None and not shar.empty and (ended or (rec or {}).get("isdelisted") == "Y")
        # Identity is a property of the spell. Compare local files to the
        # reference on the security lifetime, not on the replay end date.
        ref_lo, ref_hi = life_lo, life_hi
        ref = shar if shar is not None and not shar.empty else self._us_all_reference(code, life_lo, life_hi)

        best: tuple[int, str, str, pd.DataFrame] | None = None
        for local_code, verify in self._local_candidates(code, members):
            frame = self._frame(self.eod, local_code)
            if frame is None:
                continue
            frame = _clip(frame, life_lo, life_hi)
            for seg in _segments(frame):
                if _span_share(seg, spans) < MIN_OVERLAP_SHARE:
                    continue
                if ref is None or ref.empty:
                    continue
                agree = _agreement(_clip(seg, ref_lo, ref_hi), _clip(ref, ref_lo, ref_hi))
                if agree is None or agree < MIN_RETURN_AGREEMENT:
                    if verify:
                        continue
                    return "identity_disagreement_runtime" if agree is not None else "reference_series_missing"
                n = _overlap_days(seg, spans)
                if best is None or n > best[0]:
                    best = (n, "eodhd_compact", f"compact_eod:{local_code}", seg)
        if use_sharadar and shar is not None:
            for seg in _segments(shar):
                n = _overlap_days(seg, spans)
                if n and (best is None or n > best[0]):
                    best = (n, "sharadar_sidecar", f"sharadar:{sec}", seg)
        if rec is not None and self.us_all.files and (best is None or _span_share(best[3], spans) < 0.98):
            best = self._verified_us_all(code, sec, shar, spans, life_lo, life_hi, best)
        if best is None and shar is not None and not shar.empty:
            for seg in _segments(shar):
                n = _overlap_days(seg, spans)
                if n and (best is None or n > best[0]):
                    best = (n, "sharadar_sidecar", f"sharadar:{sec}", seg)
        if best is None:
            return "no_research_bars"
        return best[1], best[2], best[3]

    def _us_all_reference(self, code: str, life_lo: int, life_hi: int) -> pd.DataFrame | None:
        base = self._cov.base_code(code)
        for cand in dict.fromkeys([code, base, *sorted(self._us_all_old.get(base, []))]):
            frame = self._frame(self.us_all, cand)
            if frame is None or frame.empty:
                continue
            clipped = _clip(frame, life_lo, life_hi)
            if not clipped.empty:
                return clipped
        return None

    def _verified_us_all(
        self,
        code: str,
        sec: str,
        shar: pd.DataFrame | None,
        spans: list[tuple[int, int]],
        life_lo: int,
        life_hi: int,
        best: tuple[int, str, str, pd.DataFrame] | None,
    ) -> tuple[int, str, str, pd.DataFrame] | None:
        """Use a us_all series only when it matches a known series of this security."""
        refs: list[pd.DataFrame] = []
        if shar is not None and not shar.empty:
            refs.append(shar)
        else:
            local = self._frame(self.eod, code)
            if local is not None and not local.empty:
                refs.append(_clip(local, life_lo, life_hi))
        if not refs:
            return best
        base = self._cov.base_code(code)
        candidates = dict.fromkeys([code, base, *sorted(self._us_all_old.get(base, []))])
        for cand in candidates:
            frame = self._frame(self.us_all, cand)
            if frame is None:
                continue
            for seg in _segments(_clip(frame, life_lo, life_hi)):
                n = _overlap_days(seg, spans)
                if not n or (best is not None and n <= best[0]):
                    continue
                scores = [s for s in (_agreement(seg, ref) for ref in refs) if s is not None]
                if scores and min(scores) >= MIN_RETURN_AGREEMENT:
                    best = (n, "eodhd_us_all", f"us_all_compact:{cand}", seg)
        return best

    def _fixed_history(self, code: str, f_lo: int, r_lo: int, hi: int) -> tuple[pd.DataFrame, dict[str, Any]]:
        """Present-day ticker: the security trading under it at the store end."""
        cov = self._cov
        probe = cov.Spell(code, self.store_end - 5, self.store_end, "sp1500")
        ident = self.index.resolve(probe, self.store_end - 5, self.store_end)
        sec = str(ident.get("ticker") or "").upper() if ident.get("status") == "resolved" else ""
        if (sec and (code, sec) in self._blocked_pairs) or (not sec and code in self._blocked_tickers):
            return self._reject(code, "identity_disagreement", securities=[sec or code])
        if not sec:
            return self._reject(code, "identity_unresolved")
        rec = self.index.rows.get(sec)
        life_lo = int(rec["first"]) if rec else -(10**7)
        life_hi = 10**7
        shar = self._frame(self.sharadar, sec)
        if shar is not None:
            shar = _clip(shar, life_lo, life_hi)
        ref = shar if shar is not None and not shar.empty else self._us_all_reference(code, life_lo, life_hi)
        if ref is None or ref.empty:
            return self._reject(code, "reference_series_missing", security=sec)
        spans = [(f_lo, hi)]
        best: tuple[int, str, str, pd.DataFrame] | None = None
        base = cov.base_code(code)
        for store, provider, prefix in (
            (self.eod, "eodhd_compact", "compact_eod"),
            (self.extra, "eodhd_compact", "compact_eod_extra"),
        ):
            for local in dict.fromkeys((code, base)):
                frame = self._frame(store, local)
                if frame is None or frame.empty:
                    continue
                frame = _clip(frame, life_lo, life_hi)
                for seg in _segments(frame):
                    agree = _agreement(seg, ref)
                    if agree is None or agree < MIN_RETURN_AGREEMENT:
                        continue
                    n = _overlap_days(seg, spans)
                    if n and (best is None or n > best[0]):
                        best = (n, provider, f"{prefix}:{local}", seg)
        if self.us_all.files:
            best = self._verified_us_all(code, sec, shar, spans, life_lo, life_hi, best)
        if best is None and shar is not None and not shar.empty:
            for seg in _segments(shar):
                n = _overlap_days(seg, spans)
                if n and (best is None or n > best[0]):
                    best = (n, "sharadar_sidecar", f"sharadar:{sec}", seg)
        if best is None:
            return self._reject(code, "no_research_bars", security=sec)
        info = {
            "security": sec,
            "permaticker": ident.get("permaticker") or None,
            "identity_method": ident.get("how") or ident.get("status"),
            "source": best[2],
        }
        accepted = self._accept_series(code, best[3], best[1], best[2], info, f_lo, hi)
        if isinstance(accepted, str):
            return self._reject(code, accepted, security=sec, source=best[2])
        return accepted

    def summary(self) -> dict[str, Any]:
        counts: dict[str, int] = defaultdict(int)
        excluded: list[dict[str, Any]] = []
        for rec in self.records.values():
            if rec["status"] == "loaded":
                counts[str(rec["provider"])] += 1
            else:
                counts[str(rec["reason"])] += 1
                if str(rec["reason"]).startswith("identity"):
                    excluded.append(rec)
        return {
            "price_source": "research_local",
            "compact_dir": str(self.compact_dir),
            "sharadar_dir": str(self.sharadar_dir),
            "price_basis": PRICE_BASIS,
            "splicing": "none_single_security_single_series",
            "identity_disagreements_listed": len(self.disagreements),
            "counts": dict(counts),
            "identity_excluded": excluded,
            "quality_rejected": [rec for rec in self.records.values() if rec.get("reason") == "unreversed_collapse"],
            "quality_rejected_count": sum(
                1 for rec in self.records.values() if rec.get("reason") == "unreversed_collapse"
            ),
            "reference_series_missing": sum(
                1 for rec in self.records.values() if rec.get("reason") == "reference_series_missing"
            ),
            "duplicate_permanent_id": sorted(self._alias_drop),
            "store_end": _to_date(self.store_end).isoformat(),
        }
