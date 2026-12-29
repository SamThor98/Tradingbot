"""Read-only agent monitor: task, objective, wait, drift, and last work."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from core.tab_agent import PromptRegistry
from core.tab_agent_monitor import build_agent_monitor
from core.tab_agent_review import write_verdict
from core.today_tab_agent import TodayTabAgent

NOW = datetime(2026, 12, 28, 16, 0, tzinfo=timezone.utc)


def _enable_today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAB_AGENT_TODAY_ENABLED", "true")
    monkeypatch.setenv("TAB_AGENT_DEBATE_ENABLED", "false")
    monkeypatch.setenv("TAB_AGENT_RESEARCH_ENABLED", "false")
    monkeypatch.setenv("TAB_AGENT_BACKTEST_ENABLED", "false")
    monkeypatch.setenv("TAB_AGENT_SYSTEM_ENABLED", "false")
    monkeypatch.setenv("TAB_AGENT_LAB_ENABLED", "false")
    monkeypatch.setenv("GROK_AGENT_MODE", "off")


def _write_attribution(skill_dir: Path, *, day: str, created_at: str) -> None:
    path = skill_dir / ".tab_agent_attributions.jsonl"
    path.write_text(
        json.dumps(
            {
                "tab_id": "today",
                "ticker": "CDW",
                "day": day,
                "prompt_key": "institutional_trend",
                "version_id": "live",
                "role": "live",
                "created_at": created_at,
            }
        )
        + "\n",
        encoding="utf-8",
    )


def test_monitor_reports_on_task_when_live_prompt_holds_contract(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _enable_today(monkeypatch)
    TodayTabAgent().status(tmp_path)
    live = TodayTabAgent().registry(tmp_path).live_version("today", "institutional_trend")
    assert live is not None
    _write_attribution(tmp_path, day="2026-12-27", created_at="2026-12-27T14:45:10+00:00")
    (tmp_path / ".tab_agent_replay.jsonl").write_text(
        json.dumps(
            {
                "tab_id": "today",
                "prompt_key": "institutional_trend",
                "version_id": live["id"],
                "ticker": "CDW",
                "as_of": "2026-12-20",
                "decision": "long",
                "realized_return_pct": 1.25,
                "source": "replay",
                "scored": True,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    payload = build_agent_monitor(tmp_path, now=NOW)
    assert payload["orders_touched"] is False
    worker = next(row for row in payload["workers"] if row["id"] == "today/institutional_trend")
    assert worker["status"] == "on_task"
    assert worker["live"]["contract_ok"] is True
    assert worker["last_activity"]["ticker"] == "CDW"
    assert worker["last_decisions"][0]["decision"] == "long"
    assert payload["objective"]["id"] == "risk_adjusted_equity"
    assert payload["grok"]["status"] == "off"
    grok_role = next(row for row in payload["workers"] if row["id"] == "today/grok_research")
    assert grok_role["status"] == "on_task"
    assert grok_role["decision_prompt"] is False


def test_monitor_flags_waiting_and_reject_still_open(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _enable_today(monkeypatch)
    agent = TodayTabAgent()
    live = agent.registry(tmp_path).live_version("today", "institutional_trend")
    created = agent.propose(
        tmp_path,
        llm=lambda _system, _user: json.dumps(
            {"text": live["text"] + " Stay in cash when the setup is weak.", "rationale": "Need a review."}
        ),
        prompt_key="institutional_trend",
    )
    version_id = str(created["created"][0]["id"])
    _write_attribution(tmp_path, day="2026-12-27", created_at="2026-12-27T14:45:10+00:00")
    waiting = build_agent_monitor(tmp_path, now=NOW)
    worker = next(row for row in waiting["workers"] if row["id"] == "today/institutional_trend")
    assert worker["status"] == "waiting_for_you"
    write_verdict(tmp_path, "today", version_id, "reject", reviewer="quant", notes="Off contract.")
    drifted = build_agent_monitor(tmp_path, now=NOW)
    worker = next(row for row in drifted["workers"] if row["id"] == "today/institutional_trend")
    assert worker["status"] == "drifted"
    assert "reject_still_open" in worker["flags"]
    assert drifted["summary"]["waiting_for_you"] >= 1


def test_monitor_flags_contract_break_and_stale_scan_tab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _enable_today(monkeypatch)
    TodayTabAgent().status(tmp_path)
    registry = PromptRegistry(tmp_path)
    live = registry.live_version("today", "institutional_trend")
    assert live is not None
    data = json.loads((tmp_path / ".tab_agent_registry.json").read_text(encoding="utf-8"))
    for row in data["tabs"]["today"]["keys"]["institutional_trend"]["versions"]:
        if row["id"] == live["id"]:
            row["text"] = "Pick exciting stocks and ignore the schema."
    (tmp_path / ".tab_agent_registry.json").write_text(json.dumps(data), encoding="utf-8")
    _write_attribution(tmp_path, day="2026-12-01", created_at="2026-12-01T14:45:10+00:00")
    payload = build_agent_monitor(tmp_path, now=NOW)
    worker = next(row for row in payload["workers"] if row["id"] == "today/institutional_trend")
    assert worker["status"] == "drifted"
    assert "contract_broken" in worker["flags"]

    data = json.loads((tmp_path / ".tab_agent_registry.json").read_text(encoding="utf-8"))
    for row in data["tabs"]["today"]["keys"]["institutional_trend"]["versions"]:
        if row["id"] == live["id"]:
            row["text"] = live["text"]
    (tmp_path / ".tab_agent_registry.json").write_text(json.dumps(data), encoding="utf-8")
    stale = build_agent_monitor(tmp_path, now=NOW)
    worker = next(row for row in stale["workers"] if row["id"] == "today/institutional_trend")
    assert worker["status"] == "stale"


def test_monitor_reads_lab_markdown_and_scan_votes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _enable_today(monkeypatch)
    TodayTabAgent().status(tmp_path)
    report_dir = tmp_path / ".tab_agent_lab" / "reports"
    report_dir.mkdir(parents=True)
    (report_dir / "2026-12-27.md").write_text(
        "\n".join(
            [
                "# Overnight prompt lab 2026-12-27",
                "Tokens: 100 spend_usd=1.25 cap=200",
                "Decisions: parsed=10 parse_failure=2 api_error=0 budget_skip=0",
                "Stopped early: window_end",
                "## today",
                "Shadow: installed=False versions=[] reason=None",
            ]
        ),
        encoding="utf-8",
    )
    payload = build_agent_monitor(
        tmp_path,
        now=NOW,
        last_scan={
            "signals": [
                {
                    "ticker": "CDW",
                    "agent_votes": [
                        {
                            "name": "institutional_trend",
                            "score": 71,
                            "reason": "Stage 2 continuation",
                            "key_drivers": ["volume"],
                        }
                    ],
                }
            ]
        },
    )
    assert payload["lab"]["report"]["night_id"] == "2026-12-27"
    assert payload["lab"]["report"]["parse_failure"] == 2
    assert "parse_failures" in payload["lab"]["flags"]
    assert payload["last_scan_votes"][0]["ticker"] == "CDW"
    assert payload["last_scan_votes"][0]["votes"][0]["name"] == "institutional_trend"


def test_monitor_api_is_read_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _enable_today(monkeypatch)
    TodayTabAgent().status(tmp_path)
    from fastapi.testclient import TestClient

    import webapp.main as web_main

    monkeypatch.setattr(web_main, "SKILL_DIR", tmp_path)
    client = TestClient(web_main.app)
    response = client.get("/api/tab-agents/monitor")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert body["data"]["orders_touched"] is False
    assert any(row["tab_id"] == "today" for row in body["data"]["workers"])
