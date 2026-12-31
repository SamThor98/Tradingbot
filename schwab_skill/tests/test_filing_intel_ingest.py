"""Ingest, rate limit, cursor, and user-agent skip tests."""

from __future__ import annotations

from pathlib import Path

from filing_intel_support import load_submissions
from sqlalchemy import func, select

from core.filing_intel import ingest
from core.filing_intel.edgar_client import EdgarClient, RateLimiter
from core.filing_intel.ingest import ingest_tickers
from core.filing_intel.store import make_session
from webapp.models import FiFiling


class FakeResponse:
    def __init__(self, status_code: int, payload: bytes = b"{}", headers: dict | None = None) -> None:
        self.status_code = status_code
        self.content = payload
        self.headers = headers or {}
        self.is_redirect = False
        self.is_permanent_redirect = False

    def json(self):
        import json

        return json.loads(self.content.decode("utf-8"))


class FakeSession:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self.responses = list(responses)
        self.calls = 0

    def get(self, url, headers=None, timeout=None, allow_redirects=False):
        self.calls += 1
        if not self.responses:
            return FakeResponse(200, b'{"ok": true}')
        return self.responses.pop(0)


def test_rate_limiter_spaces_requests() -> None:
    sleeps: list[float] = []
    now = {"t": 0.0}

    def clock() -> float:
        return now["t"]

    def sleeper(delay: float) -> None:
        sleeps.append(delay)
        now["t"] += delay

    limiter = RateLimiter(rps=6.0, sleeper=sleeper, clock=clock)
    limiter.wait()
    limiter.wait()
    assert sleeps
    assert sleeps[0] >= 1.0 / 6.0 - 1e-9


def test_429_honors_retry_after() -> None:
    sleeps: list[float] = []
    session = FakeSession(
        [
            FakeResponse(429, b"{}", {"Retry-After": "2"}),
            FakeResponse(200, b'{"ok": true}'),
        ]
    )
    client = EdgarClient("Desk research bot desk@examplecorp.com", session=session, sleeper=sleeps.append, rps=8.0)
    data = client.get_json("https://data.sec.gov/submissions/CIK0000810136.json")
    assert data["ok"] is True
    assert 2.0 in sleeps
    assert client.requests_made == 2


def test_empty_user_agent_skips_ingest(tmp_path: Path, monkeypatch) -> None:
    from conftest import isolate_repo_dotenv

    isolate_repo_dotenv(monkeypatch, "SEC_USER_AGENT", "EDGAR_USER_AGENT")
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    result = ingest_tickers(session, None, ["PLAB"], skill_dir=tmp_path, fetch_docs=False)
    assert result["status"] == "skipped"
    assert result["reason"] == "edgar_user_agent_missing"
    assert result["requests"] == 0


def test_fixture_ingest_is_idempotent_and_cursor_advances_after_commit(tmp_path: Path, monkeypatch) -> None:
    # In memory and without pending markers: per-filing disk work across ten tickers
    # takes minutes. The crash-resume test below keeps both on disk.
    monkeypatch.setattr(ingest, "_write_pending", lambda *_args: None)
    session = make_session("sqlite://")
    tickers = ["PLAB", "STAA", "PEGA", "USLM", "COLM", "UFPI", "BOOT", "ITRI", "NTCT", "KLIC"]
    submissions = {t: load_submissions(t) for t in tickers}
    cik_by = {t: str(submissions[t].get("cik")).zfill(10) for t in tickers}
    client = EdgarClient("Desk research bot desk@examplecorp.com", session=FakeSession([]), rps=8.0)
    first = ingest_tickers(
        session,
        client,
        tickers,
        skill_dir=tmp_path,
        submissions_by_ticker=submissions,
        cik_by_ticker=cik_by,
        fetch_docs=False,
    )
    assert first["status"] == "ok"
    count1 = session.scalar(select(func.count()).select_from(FiFiling))
    assert count1 and count1 > 0
    second = ingest_tickers(
        session,
        client,
        tickers,
        skill_dir=tmp_path,
        submissions_by_ticker=submissions,
        cik_by_ticker=cik_by,
        fetch_docs=False,
    )
    count2 = session.scalar(select(func.count()).select_from(FiFiling))
    assert second["filings_new"] == 0
    assert count2 == count1
    plab = session.scalar(select(FiFiling).where(FiFiling.ticker == "PLAB", FiFiling.form == "8-K"))
    assert plab is not None


def test_crash_resume_does_not_skip_uncommitted_accession(tmp_path: Path) -> None:
    session = make_session(f"sqlite:///{tmp_path / 'fi.db'}")
    submissions = {"PLAB": load_submissions("PLAB")}
    cik_by = {"PLAB": str(submissions["PLAB"].get("cik")).zfill(10)}
    client = EdgarClient("Desk research bot desk@examplecorp.com", session=FakeSession([]), rps=8.0)
    try:
        ingest_tickers(
            session,
            client,
            ["PLAB"],
            skill_dir=tmp_path,
            submissions_by_ticker=submissions,
            cik_by_ticker=cik_by,
            fetch_docs=False,
            crash_after=3,
        )
    except RuntimeError as exc:
        assert "injected_crash" in str(exc)
    mid = session.scalar(select(func.count()).select_from(FiFiling))
    assert mid == 3
    resumed = ingest_tickers(
        session,
        client,
        ["PLAB"],
        skill_dir=tmp_path,
        submissions_by_ticker=submissions,
        cik_by_ticker=cik_by,
        fetch_docs=False,
    )
    final = session.scalar(select(func.count()).select_from(FiFiling))
    assert resumed["filings_new"] > 0
    assert final > mid
