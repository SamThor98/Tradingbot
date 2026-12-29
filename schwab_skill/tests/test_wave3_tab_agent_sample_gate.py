from __future__ import annotations

from pathlib import Path

import pytest

from core.tab_agent import TabAgentError
from core.today_tab_agent import TodayTabAgent


def _score_payload(*, n: int, edge: str, version_id: str) -> dict:
    return {
        "versions": [
            {"version_id": "live", "n": max(n, 30), "status": "live", "prompt_key": "institutional_trend"},
            {"version_id": version_id, "n": n, "status": "shadow", "prompt_key": "institutional_trend"},
        ],
        "comparisons": [
            {
                "version_id": version_id,
                "baseline_version_id": "live",
                "edge_vs_live": edge,
            }
        ],
    }


def test_manual_approve_refuses_zero_and_short_samples(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    agent = TodayTabAgent()
    agent.registry(tmp_path)
    row = agent.registry(tmp_path).add_version(
        "today",
        prompt_key="institutional_trend",
        text=agent.registry(tmp_path).live_version("today", "institutional_trend")["text"] + " Extra.",
        parent=str(agent.registry(tmp_path).live_version("today", "institutional_trend")["id"]),
        rationale="Need a sample.",
        status="shadow",
    )
    version_id = str(row["id"])
    monkeypatch.setattr(agent, "score", lambda *_a, **_k: _score_payload(n=0, edge="insufficient_sample", version_id=version_id))
    with pytest.raises(TabAgentError, match="sample size"):
        agent.approve(tmp_path, version_id)
    monkeypatch.setattr(agent, "score", lambda *_a, **_k: _score_payload(n=12, edge="insufficient_sample", version_id=version_id))
    with pytest.raises(TabAgentError, match="below the floor"):
        agent.approve(tmp_path, version_id)


def test_manual_approve_accepts_floor_when_better_than_live(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    agent = TodayTabAgent()
    live = agent.registry(tmp_path).live_version("today", "institutional_trend")
    row = agent.registry(tmp_path).add_version(
        "today",
        prompt_key="institutional_trend",
        text=str(live["text"]) + " Eligible revision.",
        parent=str(live["id"]),
        rationale="Clears the floor.",
        status="shadow",
    )
    version_id = str(row["id"])
    monkeypatch.setattr(
        agent,
        "score",
        lambda *_a, **_k: _score_payload(n=30, edge="better_than_live", version_id=version_id),
    )
    promoted = agent.approve(tmp_path, version_id)
    assert promoted["status"] == "live"
    with pytest.raises(TabAgentError, match="already live"):
        agent.approve(tmp_path, version_id)
