"""Daytime scan and tab-agent LLM routing defaults to xAI Grok."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from core.llm_endpoint import DEFAULT_GROK_MODEL, XAI_DEFAULT_BASE_URL
from engine_analysis import _LLM_CIRCUIT, _call_llm


def _reset_circuit() -> None:
    _LLM_CIRCUIT["consecutive_failures"] = 0.0
    _LLM_CIRCUIT["open_until"] = 0.0


def _clear_route(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in (
        "MIROFISH_API_KEY",
        "OPENAI_API_KEY",
        "OPENAI_KEY",
        "XAI_API_KEY",
        "LLM_MODEL_NAME",
        "LLM_BASE_URL",
        "DAYTIME_LLM_MODEL",
        "DAYTIME_LLM_BASE_URL",
    ):
        monkeypatch.delenv(key, raising=False)


def _patch_openai(
    monkeypatch: pytest.MonkeyPatch,
    *,
    content: str | None = None,
    error: BaseException | None = None,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    import openai

    constructed: list[dict[str, object]] = []
    created: list[dict[str, object]] = []

    class _Completions:
        def create(self, **kwargs: object) -> object:
            created.append(dict(kwargs))
            if error is not None:
                raise error
            message = type("Msg", (), {"content": content})()
            choice = type("Choice", (), {"message": message})()
            return type("Resp", (), {"choices": [choice]})()

    class _Client:
        def __init__(self, **kwargs: object) -> None:
            constructed.append(dict(kwargs))
            self.chat = type("Chat", (), {"completions": _Completions()})()

    monkeypatch.setattr(openai, "OpenAI", _Client)
    return constructed, created


def _price_frame(rows: int = 220) -> pd.DataFrame:
    index = pd.date_range("2024-01-01", periods=rows, freq="B")
    close = [100.0 + (i * 0.2) for i in range(rows)]
    return pd.DataFrame(
        {
            "close": close,
            "high": [value + 1.0 for value in close],
            "low": [value - 1.0 for value in close],
            "volume": [1_000_000.0] * rows,
        },
        index=index,
    )


def test_daytime_endpoint_ignores_llm_model_name(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from config import get_daytime_llm_base_url, get_daytime_llm_model

    _clear_route(monkeypatch)
    monkeypatch.setenv("LLM_MODEL_NAME", "gpt-4o-mini")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("XAI_API_KEY", "xai-test")

    assert get_daytime_llm_model(tmp_path) == DEFAULT_GROK_MODEL
    assert get_daytime_llm_base_url(tmp_path) == XAI_DEFAULT_BASE_URL


def test_daytime_model_override(monkeypatch: pytest.MonkeyPatch) -> None:
    from core.llm_endpoint import resolve_daytime_llm_endpoint

    _clear_route(monkeypatch)
    monkeypatch.setenv("LLM_MODEL_NAME", "gpt-4o-mini")
    monkeypatch.setenv("DAYTIME_LLM_MODEL", "grok-4.3")
    monkeypatch.setenv("DAYTIME_LLM_BASE_URL", "https://proxy.x.ai/v1")
    monkeypatch.setenv("XAI_API_KEY", "xai-test")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai")

    endpoint = resolve_daytime_llm_endpoint({})
    assert endpoint.provider == "xai"
    assert endpoint.model == "grok-4.3"
    assert endpoint.base_url == "https://proxy.x.ai/v1"
    assert endpoint.api_key == "xai-test"


def test_daytime_call_uses_xai_key_not_openai(monkeypatch: pytest.MonkeyPatch) -> None:
    _reset_circuit()
    _clear_route(monkeypatch)
    monkeypatch.setenv("LLM_MODEL_NAME", "gpt-4o-mini")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.openai.com/v1")
    constructed, created = _patch_openai(monkeypatch, content="ok")

    reply = _call_llm(
        "prompt",
        "system",
        {
            "XAI_API_KEY": "xai-file",
            "MIROFISH_API_KEY": "miro-file",
            "OPENAI_API_KEY": "sk-file",
            "LLM_MODEL_NAME": "gpt-4o-mini",
            "LLM_BASE_URL": "https://api.openai.com/v1",
        },
    )

    assert reply == "ok"
    assert constructed[0]["api_key"] == "xai-file"
    assert constructed[0]["base_url"] == XAI_DEFAULT_BASE_URL
    assert created[0]["model"] == DEFAULT_GROK_MODEL
    _reset_circuit()


def test_daytime_does_not_send_openai_key_to_xai(monkeypatch: pytest.MonkeyPatch) -> None:
    _reset_circuit()
    _clear_route(monkeypatch)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai")
    constructed, _created = _patch_openai(monkeypatch, content="should-not-run")

    reply = _call_llm("prompt", "system", {"OPENAI_API_KEY": "sk-file"})

    assert reply == ""
    assert constructed == []
    _reset_circuit()


def test_daytime_tab_agents_resolve_grok(monkeypatch: pytest.MonkeyPatch) -> None:
    from core.backtest_tab_agent import _default_llm as backtest_llm
    from core.debate_tab_agent import _default_llm as debate_llm
    from core.research_tab_agent import _default_llm as research_llm
    from core.system_tab_agent import _default_llm as system_llm
    from core.tab_agent_replay import _debate_complete, _default_complete
    from core.today_tab_agent import _default_llm as today_llm

    _reset_circuit()
    _clear_route(monkeypatch)
    monkeypatch.setenv("LLM_MODEL_NAME", "gpt-4o-mini")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setattr(
        "engine_analysis._load_env",
        lambda: {
            "XAI_API_KEY": "xai-tab",
            "LLM_MODEL_NAME": "gpt-4o-mini",
            "LLM_BASE_URL": "https://api.openai.com/v1",
        },
    )
    constructed, created = _patch_openai(monkeypatch, content="tab-ok")
    callers = (today_llm, debate_llm, research_llm, system_llm, backtest_llm, _default_complete, _debate_complete)

    for caller in callers:
        before = len(created)
        assert caller("system", "user") == "tab-ok"
        assert created[before]["model"] == DEFAULT_GROK_MODEL
        assert constructed[before]["base_url"] == XAI_DEFAULT_BASE_URL
        assert constructed[before]["api_key"] == "xai-tab"
    _reset_circuit()


def test_scan_diagnostics_stamp_uses_daytime_grok(monkeypatch: pytest.MonkeyPatch) -> None:
    from signal_scanner import _stamp_mirofish_llm_diagnostics

    _clear_route(monkeypatch)
    monkeypatch.setenv("LLM_MODEL_NAME", "gpt-4o-mini")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.setenv("XAI_API_KEY", "xai-test")
    diagnostics: dict[str, object] = {}

    _stamp_mirofish_llm_diagnostics(diagnostics, [])

    stamped = diagnostics["mirofish_llm"]
    assert isinstance(stamped, dict)
    assert stamped["provider"] == "xai"
    assert stamped["model"] == DEFAULT_GROK_MODEL
    assert stamped["base_url"] == XAI_DEFAULT_BASE_URL


def test_llm_error_keeps_non_ai_score(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import engine_analysis as ea
    from stage_analysis import compute_signal_components

    _reset_circuit()
    _clear_route(monkeypatch)
    monkeypatch.setenv("XAI_API_KEY", "xai-test")
    monkeypatch.setenv("LLM_MODEL_NAME", "gpt-4o-mini")
    monkeypatch.setattr(ea, "_get_news_seed", lambda *_args, **_kwargs: "No recent news available.")
    ea.reset_mirofish_llm_budget()
    constructed, created = _patch_openai(monkeypatch, error=RuntimeError("429 insufficient_quota"))
    frame = _price_frame()
    sim = ea.MarketSimulation("AAA", seed_df=frame, skill_dir=tmp_path)
    sim._env = {"XAI_API_KEY": "xai-test", "LLM_MODEL_NAME": "gpt-4o-mini"}

    try:
        result = sim.run()
        components = compute_signal_components(frame, mirofish_conviction=result.get("conviction_score"))
        with_ai = compute_signal_components(frame, mirofish_conviction=80)
        non_ai_score = float(components["score"] or 0.0)
        ai_score = float(with_ai["score"] or 0.0)

        assert result["conviction_score"] is None
        assert result["unavailable_reason"] == "no_llm_response"
        assert created
        assert created[0]["model"] == DEFAULT_GROK_MODEL
        assert constructed[0]["base_url"] == XAI_DEFAULT_BASE_URL
        assert components["pts_mirofish"] == 0.0
        assert float(with_ai["pts_mirofish"] or 0.0) > 0.0
        assert non_ai_score < ai_score
    finally:
        _reset_circuit()


def test_lab_raise_on_error_stays_on_openai_host(monkeypatch: pytest.MonkeyPatch) -> None:
    """The overnight lab's implicit route still defaults to gpt-4o-mini."""
    _reset_circuit()
    _clear_route(monkeypatch)
    monkeypatch.setenv("XAI_API_KEY", "xai-process")
    monkeypatch.setenv("DAYTIME_LLM_MODEL", "grok-4.6")
    constructed, created = _patch_openai(monkeypatch, content="lab-ok")

    reply = _call_llm(
        "prompt",
        "system",
        {"MIROFISH_API_KEY": "miro-lab", "XAI_API_KEY": "xai-file"},
        raise_on_error=True,
    )

    assert reply == "lab-ok"
    assert constructed[0]["api_key"] == "miro-lab"
    assert constructed[0]["base_url"] is None
    assert created[0]["model"] == "gpt-4o-mini"
    _reset_circuit()
