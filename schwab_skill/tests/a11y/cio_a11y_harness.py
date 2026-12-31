"""Offline host for the CIO Brain accessibility tests.

Serves the real dashboard HTML and static files on an ephemeral loopback port
and answers ``/api/*`` from synthetic payloads. Nothing here imports the
dashboard app, opens a database, or reaches a broker. All values are SYNTHETIC
display fixtures and must not be read as measurements.
"""

from __future__ import annotations

import json
import mimetypes
import queue
import threading
import time
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

SKILL_DIR = Path(__file__).resolve().parents[2]
STATIC_DIR = SKILL_DIR / "webapp" / "static"
ENVELOPES = SKILL_DIR / "tests" / "fixtures" / "js_envelopes"
CHART_VENDOR = STATIC_DIR / "vendor" / "lightweight-charts-4.1.3.standalone.production.js"

AS_OF_OLD = "2026-12-28"
AS_OF_NEW = "2026-12-29"

Query = dict[str, list[str]]
Reply = dict[str, Any] | Callable[[Query], dict[str, Any]]


def ok(data: Any) -> dict[str, Any]:
    return {"ok": True, "data": data, "error": None}


def failed(message: str = "SYNTHETIC failure") -> dict[str, Any]:
    return {"ok": False, "data": None, "error": message}


def envelope(relative: str) -> dict[str, Any]:
    """Load a committed payload, wrapping it when it is stored unwrapped."""
    payload = json.loads((ENVELOPES / relative).read_text(encoding="utf-8"))
    if isinstance(payload, dict) and "ok" in payload and "data" in payload:
        return payload
    return ok(payload)


def inbox_item(ticker: str, **extra: Any) -> dict[str, Any]:
    return {
        "id": f"candidate-{ticker}",
        "ticker": ticker,
        "kind": "candidate",
        "market_change": "Technology vs SPY 1.5",
        "thesis": "SYNTHETIC last-scan candidate. Rank is not a trade instruction.",
        "evidence": "SYNTHETIC stored signal score. Filing availability is Unknown.",
        "risk_challenge": "Health probe connected.",
        "company_href": f"/?screen=research&section=company&ticker={ticker}",
        "pending_href": "/?screen=operations&section=pending",
        "scan_at": f"{AS_OF_NEW}T14:47:00Z",
        "event_date": AS_OF_OLD,
        "filing_available_at": f"{AS_OF_OLD}T21:05:00Z",
        "review_due": True,
        "last_decision": None,
        "evidence_readiness": {
            "status": "unknown",
            "thesis_status": "unknown",
            "missing_fields": ["source_identity", "falsifier"],
            "catalyst": None,
            "conviction": None,
            "trade_instruction": None,
        },
        **extra,
    }


def inbox(as_of: str = AS_OF_NEW, tickers: tuple[str, ...] = ("AAA", "BBB")) -> dict[str, Any]:
    stamp = f"{as_of}T21:00:00Z"
    return ok(
        {
            "headline": f"SYNTHETIC inbox at {as_of}.",
            "scan_at": f"{as_of}T14:47:00Z",
            "item_count": len(tickers),
            "items_shown": len(tickers),
            "items_capped": False,
            "review_due_count": len(tickers),
            "review_due_count_shown": len(tickers),
            "items": [inbox_item(ticker, scan_at=f"{as_of}T14:47:00Z") for ticker in tickers],
            "evidence_assessment": {"as_of": stamp, "as_of_valid": True},
            "provenance": {"as_of": stamp},
            "limitations": ["Human records only. Nothing here places or prepares an order."],
        }
    )


def scan_status(as_of: str = AS_OF_NEW, signals: int = 0) -> dict[str, Any]:
    stamp = f"{as_of}T14:47:00Z"
    return ok(
        {
            "status": "idle",
            "last_scan": {"at": stamp, "signals_found": signals},
            "provenance": {"as_of": stamp, "stale_after_sec": 3600},
        }
    )


_SECTOR_ROWS = [
    {
        "etf": "XLK",
        "name": "Technology",
        "return_pct": 2,
        "vs_spy": 1.5,
        "name_count": 2,
        "leaders": ["AAA"],
        "laggards": ["BBB"],
        "stage2_names": ["AAA"],
    },
    {"etf": "XLI", "name": "Industrials", "return_pct": -3, "vs_spy": -3.5, "name_count": 0, "stage2_count": 0},
    {"etf": "XLF", "name": "Financials", "return_pct": 0.5, "vs_spy": 0, "stage2_count": None},
    {"etf": "XLY", "name": "Consumer cyclicals", "return_pct": None, "vs_spy": None},
]
_GAPS = [{"id": "fixture", "label": "SYNTHETIC source gap", "reason": "Illustrative test data."}]
_KPIS = [
    {"label": "Illustrative return", "value": 0, "unit": "pct", "hint": "Known zero"},
    {"label": "Evidence pending", "value": None, "unit": "count", "hint": "Missing stays missing"},
]
_FILING = {
    "event_date": "2026-12-22",
    "source": "SYNTHETIC filing",
    "accession": "fixture-1",
    "summary": "SYNTHETIC summary. Not an issuer filing.",
    "excerpt": "SYNTHETIC excerpt.",
}


def _clock(as_of: str) -> dict[str, Any]:
    return {
        "as_of": f"{as_of}T21:00:00Z",
        "provenance": {"source": "fixture", "as_of": f"{as_of}T21:00:00Z", "stale": False},
        "source_gaps": _GAPS,
    }


def brief(as_of: str = AS_OF_NEW) -> dict[str, Any]:
    return ok(
        {
            **_clock(as_of),
            "headline": f"SYNTHETIC brief at {as_of}",
            "standouts": _SECTOR_ROWS,
            "kpis": _KPIS,
            "for_you": [
                {
                    "ticker": "AAA",
                    "flags": ["holding"],
                    "headline": "SYNTHETIC stored observation.",
                    "source": "fixture",
                    "as_of": as_of,
                    "ret_1s": 0,
                    "ret_5s": None,
                }
            ],
        }
    )


def company(ticker: str) -> dict[str, Any]:
    return ok(
        {
            **_clock(AS_OF_NEW),
            "ticker": ticker,
            "found": True,
            "identity": {"name": f"SYNTHETIC {ticker} Company", "sector": "Industrials", "exchange": "Fixture"},
            "last_close": 123.45,
            "returns": {"ret_1s": 0, "ret_5s": -2, "ret_20s": None},
            "valuation": {"pe": 23.5},
            "filing": {
                "events": [_FILING, {**_FILING, "event_date": "2026-11-22"}],
                "next_earnings_date": "2027-01-20",
                "next_earnings_estimated": True,
            },
            "scan": {"present": False},
            "related": ["BBB"],
            "financials": {
                "fields": [{"id": "revenue", "label": "Revenue"}],
                "rows": [{"period": "2026-09-30", "revenue": 10}],
            },
        }
    )


def _terrain_row(ticker: str, value: float | None, relative: float | None, start: str, end: str) -> dict[str, Any]:
    known = value is not None
    return {
        "ticker": ticker,
        "name": ticker,
        "return_pct": value,
        "relative_pp": relative,
        "start_date": start,
        "end_date": end,
        "start_close": 100 if known else None,
        "end_close": 101 if known else None,
        "n_sessions": 1,
        "n_matched_dates": 2,
        "status": "ok" if known else "unknown",
        "stale": False,
    }


def terrain(as_of: str = AS_OF_NEW, horizon: int = 1) -> dict[str, Any]:
    start = "2026-12-26" if as_of == AS_OF_NEW else "2026-12-24"
    tickers = ["XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY"]
    sectors = [
        _terrain_row(
            ticker,
            None if ticker == "XLRE" else round(index * 0.2 - 0.8, 2),
            None if ticker == "XLRE" else round(index * 0.2 - 1.2, 2),
            start,
            as_of,
        )
        for index, ticker in enumerate(tickers)
    ]
    return ok(
        {
            "schema_id": "market_terrain_v1",
            "status": "ok",
            "as_of": as_of,
            "session_date": as_of,
            "session_start": start,
            "session_end": as_of,
            "window": {"start": start, "end": as_of},
            "horizon_sessions": horizon,
            "price_only": True,
            "price_basis": "split_adjusted_close",
            "source": {"name": "synthetic_fixture"},
            "altitude_scale_pp": 5,
            "benchmark": {
                "ticker": "SPY",
                "return_pct": 0.4,
                "start_date": start,
                "end_date": as_of,
                "start_close": 500,
                "end_close": 502,
                "status": "ok",
            },
            "sectors": sectors,
            "themes": [],
            "macro": [],
            "caveats": ["SYNTHETIC price-only fixture."],
        }
    )


def macro(as_of: str = AS_OF_NEW) -> dict[str, Any]:
    payload = envelope("report92_research_watchlist_macro/macro_sources_actual.json")
    payload["data"]["as_of"] = as_of
    return payload


def _macro_reply(query: Query) -> dict[str, Any]:
    return macro((query.get("as_of") or [AS_OF_NEW])[0])


def _driver_studies() -> dict[str, Any]:
    holdout = {
        "error_improvement": -3.09,
        "rmse": 2.11,
        "baseline_rmse": 2.08,
        "n": 361,
        "start": "2025-04-04",
        "end": "2026-10-08",
    }
    rows = [
        {
            "ticker": ticker,
            "name": f"{ticker} SYNTHETIC Company",
            "role": "Producer",
            "coefficient": beta,
            "ci_low": beta - 0.12,
            "ci_high": beta + 0.12,
            "residual_variance_explained": 0.2,
            "holdout": holdout,
            "rolling": [
                {
                    "start": f"202{year}-01-02",
                    "end": f"202{year}-12-27",
                    "coefficient": beta,
                    "ci_low": beta - 0.2,
                    "ci_high": beta + 0.2,
                }
                for year in range(4)
            ],
        }
        for ticker, beta in (("AAA", 0.44), ("BBB", -0.14))
    ]
    return ok(
        {
            "status": "ok",
            "source": {"name": "synthetic", "as_of": f"{AS_OF_NEW}T21:00:00Z", "scope": "SYNTHETIC names"},
            "frequency": "daily",
            "driver": {"id": "oil", "label": "oil"},
            "market_control": "SPY",
            "period": {"start": "2021-10-04", "end": "2026-10-06", "n": 1194},
            "finding": "SYNTHETIC exposures. Not a prediction.",
            "exposures": rows,
            "caveats": ["SYNTHETIC demonstration only."],
            "methods": ["stock_return = intercept + beta * driver"],
            "industry": {"status": "empty"},
        }
    )


def _foundations() -> dict[str, Any]:
    return ok(
        {
            "status": "ok",
            "plugin_live": "regime_v2_only",
            "promotion": False,
            "counts": {"annotated_sources": 1, "planned_experiments": 1, "baseline_runs": 1, "baseline_failures": 1},
            "categories": ["short_term_reversal"],
            "sources": [
                {
                    "id": "fixture_1990",
                    "category": "short_term_reversal",
                    "title": "SYNTHETIC citation",
                    "authors": ["Fixture Author"],
                    "published": "1990-07",
                    "primary_url": "https://doi.org/10.1111/j.1540-6261.1990.tb05110.x",
                    "read_depth": "abstract",
                    "mechanism": "SYNTHETIC.",
                    "limits": "Not a local PF.",
                    "proposed_experiment": "None.",
                    "local_result": {"status": "UNMEASURED", "pf": None, "runs": []},
                }
            ],
            "hypotheses": [{"id": "H1", "result": "UNMEASURED"}],
            "planned_experiments": [{"id": "E1", "historical_status": "UNMEASURED", "measured_pf": None}],
            "baseline_runs": [{"id": "fixture", "window": "dev", "n": None, "pf": None, "failed": True}],
            "failed_tests": [],
            "data_blockers": [{"id": "B1", "status": "blocked", "reason": "SYNTHETIC"}],
            "caveats": ["UNMEASURED is not a pass."],
        }
    )


def _source_coverage() -> dict[str, Any]:
    return ok(
        {
            "status": "partial",
            "as_of": AS_OF_NEW,
            "checked_at": f"{AS_OF_NEW}T18:04:14Z",
            "counts": {"sources": 2, "checked": 2, "unchecked": 0, "stale": 1, "missing": 0, "partial": 1, "ok": 0},
            "sources": [
                {
                    "id": "bars",
                    "section": "price_cache",
                    "role": "pricing",
                    "label": "SYNTHETIC daily bars",
                    "checked": True,
                    "status": "partial",
                    "last_bar": AS_OF_NEW,
                    "coverage": {"present": 3, "requested": 4},
                },
                {
                    "id": "wide",
                    "section": "price_cache",
                    "role": "pricing",
                    "label": "SYNTHETIC wide bars",
                    "checked": True,
                    "status": "stale",
                    "stale": True,
                    "last_bar": "2026-12-18",
                    "coverage": {"files": 10},
                },
            ],
            "uncovered": [{"id": "USO", "section": "driver_sources", "reason": "missing", "manual": True}],
            "caveats": ["Source health is not predictive validity."],
        }
    )


def _edge() -> dict[str, Any]:
    return ok(
        {
            "status": "loaded",
            "verdict": "no_survivor",
            "promotion": False,
            "headline": "SYNTHETIC historical dossier.",
            "holdout_note": "Examined evidence is not a holdout.",
            "study_id": "synthetic",
            "cycle": 4,
            "generated_at": f"{AS_OF_NEW}T19:34:06Z",
            "coverage": {"tickers_requested": 10, "tickers_loaded": 0, "panel_rows": 0, "weeks": 0},
            "hypothesis_rows": [
                {"id": "E1_synthetic", "family": "event", "development_n": 0, "examined_n": 0},
            ],
            "limitations": ["SYNTHETIC fixture."],
        }
    )


def _prospective() -> dict[str, Any]:
    return ok(
        {
            "status": "loaded",
            "ledger_available": True,
            "capture_authorized": True,
            "capture_status": "capturing",
            "genuine_surprise_status": "UNMEASURED",
            "headline": "SYNTHETIC enrollment counts.",
            "holdout_note": "UNMEASURED is not a pass.",
            "enrollment": {"consensus_snapshots": 56, "receipt_verified_snapshots": 0},
            "provenance": {"source": "fixture", "ledger_updated_at": f"{AS_OF_NEW}T21:10:27Z"},
            "readiness": {
                "status": "UNMEASURED",
                "ledger_state": "provisional",
                "as_of": f"{AS_OF_NEW}T21:10:27Z",
                "counts": {"consensus_snapshots": 56, "real_events": 0},
                "events": [],
                "receipts": [],
                "locks": {"ok": True},
                "promotion": False,
            },
            "promotion": False,
        }
    )


def _screener() -> dict[str, Any]:
    return ok(
        {
            "headline": "SYNTHETIC screener",
            "as_of": f"{AS_OF_NEW}T21:00:00Z",
            "universe_count": 2,
            "source_counts": {"last_scan": 2, "daily_bars": 2, "sharadar": 2, "filing_intel": 1},
            "rows": [
                {"ticker": "AAA", "stage2": True, "ret_5": 0, "ret_20": 10, "roe": 0.2, "currentratio": 1.5},
                {"ticker": "BBB", "stage2": None, "ret_5": None, "ret_20": None, "roe": None},
            ],
            "screens": [
                {
                    "id": f"fixture-{index}",
                    "title": f"SYNTHETIC preset {index}",
                    "sentence": "Illustrative stored observations.",
                    "available": index != 2,
                    "count": None if index == 2 else index,
                    "source": "fixture",
                    "tickers": ["AAA"] if index == 1 else [],
                }
                for index in range(3)
            ],
            "source_gaps": _GAPS,
        }
    )


def _audits() -> dict[str, dict[str, Any]]:
    path = ENVELOPES / "report89_research_evidence_audit" / "report88_complete_api_envelopes.json"
    return json.loads(path.read_text(encoding="utf-8"))


def default_replies() -> dict[str, Reply]:
    audits = _audits()
    desk = "/api/research-desk"
    return {
        "/api/public-config": ok({"sse_enabled": True, "private_data_locked": False, "auth_required": False}),
        "/api/runtime-contract": ok({"runtime_mode": "local"}),
        "/api/scan/status": scan_status(),
        "/api/scan-lifecycle": scan_status(),
        "/api/portfolio": ok(
            {
                "positions": [],
                "positions_count": 0,
                "total_market_value": 0,
                "provenance": {"as_of": f"{AS_OF_NEW}T17:00:00Z", "fetched_at": f"{AS_OF_NEW}T17:00:00Z"},
            }
        ),
        "/api/pending-trades": ok([]),
        "/api/health/deep": ok({"quote_ok": True, "quote_health": {"as_of": f"{AS_OF_NEW}T20:00:00Z"}}),
        "/api/validation/status": ok({"status": "unknown"}),
        "/api/decision-inbox": inbox(),
        f"{desk}/brief": brief(),
        f"{desk}/map": ok(
            {
                **_clock(AS_OF_NEW),
                "rows": _SECTOR_ROWS,
                "themes": [{"name": "SYNTHETIC theme", "stage2": True, "stage2_count": 1, "leaders": ["AAA"]}],
            }
        ),
        f"{desk}/sectors": ok(
            {
                **_clock(AS_OF_NEW),
                "rows": _SECTOR_ROWS,
                "spy_return": 0.5,
                "selected": {"etf": "XLK", "names": [{"ticker": "AAA", "ret_1s": 0, "above_50d": True}]},
            }
        ),
        f"{desk}/earnings": ok(
            {
                **_clock(AS_OF_NEW),
                "kpis": _KPIS,
                "rows": [{"ticker": "AAA", "earnings_date": "2026-12-22", "reported": True, "reaction_1s": 0}],
                "upcoming": [{"ticker": "BBB", "earnings_date": "2027-01-20", "estimated": True}],
            }
        ),
        f"{desk}/financing": ok(
            {**_clock(AS_OF_NEW), "rows": [{**_FILING, "ticker": "AAA", "amount_usd": 1000000, "reaction_5s": -2}]}
        ),
        f"{desk}/following": ok(
            {**_clock(AS_OF_NEW), "rows": [{"ticker": "AAA", "last_close": 10, "ret_1s": 0, "roles": ["watchlist"]}]}
        ),
        f"{desk}/notes": ok(
            {"columns": {"inside": [{"ticker": "AAA", "body": "SYNTHETIC", "source": "desk", "created_at": AS_OF_NEW}]}}
        ),
        f"{desk}/library": ok({"rows": [{"name": "fixture.txt", "suffix": ".txt", "bytes": 10, "preview": "x"}]}),
        f"{desk}/guide": ok(
            {
                "steps": [
                    {"id": "brief", "title": "Brief", "body": "Read what changed."},
                    {
                        "id": "edge",
                        "title": "Edge",
                        "body": "UNMEASURED is not a pass.",
                        "href": "/?screen=research&section=edge",
                    },
                ]
            }
        ),
        f"{desk}/edge": _edge(),
        f"{desk}/prospective-evidence": _prospective(),
        f"{desk}/prospective-readiness-audit": audits["operator_prospective"],
        f"{desk}/industry-total-return-evidence": audits["operator_industry"],
        f"{desk}/data-repair-readiness": audits["operator_repair"],
        f"{desk}/driver-studies": _driver_studies(),
        f"{desk}/industry-study": ok({"status": "empty"}),
        f"{desk}/foundations": _foundations(),
        f"{desk}/source-coverage": _source_coverage(),
        f"{desk}/screener": _screener(),
        f"{desk}/market-terrain": lambda query: terrain(horizon=int((query.get("horizon") or ["1"])[0])),
        f"{desk}/macro-sources": _macro_reply,
        f"{desk}/watchlist-market-data": envelope(
            "report92_research_watchlist_macro/watchlist_market_data_actual.json"
        ),
        f"{desk}/relationship-study": envelope("report103_relationship_study_ui/five_name_relationship_study.json"),
        f"{desk}/tail-risk-evidence": envelope("report104_risk_benchmark_ui/five_name_tail_risk.json"),
        f"{desk}/benchmark-qualification-evidence": envelope(
            "report104_risk_benchmark_ui/benchmark_qualification.json"
        ),
        "/api/chart/AAA": ok(
            {
                "candles": [
                    {"time": f"2026-12-{day:02d}", "open": 10, "high": 12, "low": 9, "close": 11}
                    for day in (22, 23, 24)
                ]
            }
        ),
    }


class FixtureHost:
    """Ephemeral loopback server with per-test reply overrides."""

    def __init__(self, dashboard_html: str) -> None:
        self._html = dashboard_html.encode("utf-8")
        self._defaults = default_replies()
        self._lock = threading.Lock()
        self._subscribers: list[queue.Queue[dict[str, Any] | None]] = []
        self._replies: dict[str, Reply] = {}
        self._delays: dict[str, float] = {}
        self.requests: list[tuple[str, str]] = []
        self.unmatched: set[str] = set()
        self.reset()
        host = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                host._serve(self)

            def do_POST(self) -> None:  # noqa: N802
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                host._serve(self)

        reserved = {8000, 8182, 8183, 8765}
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = int(self._server.server_address[1])
        if port in reserved:
            self._server.server_close()
            raise RuntimeError(f"a11y harness bound a reserved port: {port}")
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def origin(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def start(self) -> FixtureHost:
        self._thread.start()
        return self

    def stop(self) -> None:
        self.close_streams()
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=5)

    def reset(self) -> None:
        with self._lock:
            self._replies = dict(self._defaults)
            self._delays = {}
            self.requests = []
            self.unmatched = set()
        self.close_streams()

    def reply(self, path: str, value: Reply, *, delay: float = 0.0) -> None:
        with self._lock:
            self._replies[path] = value
            self._delays[path] = delay

    def count(self, path: str, method: str = "GET") -> int:
        with self._lock:
            return sum(1 for item in self.requests if item == (method, path))

    def close_streams(self) -> None:
        with self._lock:
            subscribers, self._subscribers = self._subscribers, []
        for stream in subscribers:
            stream.put(None)

    def publish(self, message: dict[str, Any]) -> bool:
        """Push one SSE message to every open page. False when none is listening.

        Never waits: Playwright's sync API answers route callbacks on the
        calling thread, so sleeping here would stall the page being tested.
        """
        with self._lock:
            subscribers = list(self._subscribers)
        for stream in subscribers:
            stream.put(message)
        return bool(subscribers)

    def _serve(self, handler: BaseHTTPRequestHandler) -> None:
        parts = urlsplit(handler.path)
        try:
            if parts.path == "/api/events":
                self._stream(handler)
            elif parts.path.startswith("/api/"):
                self._api(handler, parts.path, parse_qs(parts.query))
            elif parts.path == "/":
                self._send(handler, 200, "text/html; charset=utf-8", self._html)
            else:
                self._static(handler, parts.path)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            return

    def _api(self, handler: BaseHTTPRequestHandler, path: str, query: Query) -> None:
        with self._lock:
            self.requests.append((handler.command, path))
            reply = self._replies.get(path)
            delay = self._delays.get(path, 0.0)
            if reply is None and not path.startswith(("/api/research-desk/company/", "/api/chart/")):
                self.unmatched.add(path)
        if delay:
            time.sleep(delay)
        if handler.command == "POST":
            payload = ok({"recorded": True})
        elif callable(reply):
            payload = reply(query)
        elif reply is not None:
            payload = reply
        elif path.startswith("/api/research-desk/company/"):
            payload = company(path.rsplit("/", 1)[-1])
        else:
            # A 200 with ok=false keeps panels outside this slice in their own
            # unavailable state without adding failed-request console noise.
            payload = failed("SYNTHETIC fixture has no payload for this panel.")
        self._send(handler, 200, "application/json", json.dumps(payload).encode("utf-8"))

    def _static(self, handler: BaseHTTPRequestHandler, path: str) -> None:
        relative = path.removeprefix("/static/")
        target = (STATIC_DIR / relative).resolve()
        if not path.startswith("/static/") or STATIC_DIR not in target.parents or not target.is_file():
            self._send(handler, 404, "text/plain", b"not found")
            return
        kind = "text/javascript" if target.suffix in {".js", ".mjs"} else mimetypes.guess_type(target.name)[0]
        self._send(handler, 200, kind or "application/octet-stream", target.read_bytes())

    def _stream(self, handler: BaseHTTPRequestHandler) -> None:
        stream: queue.Queue[dict[str, Any] | None] = queue.Queue()
        with self._lock:
            self._subscribers.append(stream)
        handler.send_response(200)
        handler.send_header("Content-Type", "text/event-stream")
        handler.send_header("Cache-Control", "no-cache")
        handler.send_header("Connection", "close")
        handler.end_headers()
        handler.wfile.write(b"event: connected\ndata: {}\n\n")
        handler.wfile.flush()
        while True:
            try:
                message = stream.get(timeout=1.0)
            except queue.Empty:
                handler.wfile.write(b": keepalive\n\n")
                handler.wfile.flush()
                continue
            if message is None:
                handler.close_connection = True
                return
            handler.wfile.write(f"data: {json.dumps(message)}\n\n".encode())
            handler.wfile.flush()

    @staticmethod
    def _send(handler: BaseHTTPRequestHandler, status: int, kind: str, body: bytes) -> None:
        handler.send_response(status)
        handler.send_header("Content-Type", kind)
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(body)
