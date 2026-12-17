"""Readable Discord fact card for the conviction paper sleeve.

Display only. Fixtures are recorded payloads; nothing here touches the network.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pandas as pd

from core.conviction_paper_facts import REPLY_PROMPT, build_fact_lines

FIXTURES = Path(__file__).resolve().parent / "fixtures"

QLYS_CARD = "\n".join(
    [
        "**QLYS** · Qualys · Services-Prepackaged Software",
        "$231.86 · mkt cap $8.1B · 9% below 52w high (74.51–255.98)",
        "Revenue +11% y/y · last 4q +10 / +10 / +11 / +11",
        "Cash $555M · op cash flow $357M/yr ⚠️ May data · shares −2.6% (1y)",
        "Earnings in ~15 days",
        "Reply ✅ story holds · ❌ pass · ✏️ one-line story",
        "_SEC filings to Nov 9 · prices Dec 16_",
    ]
)


def _qlys() -> dict:
    return json.loads((FIXTURES / "conviction_paper_facts_qlys.json").read_text())


def _bars(rows: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    frame["date"] = pd.to_datetime(frame["date"])
    return frame.set_index("date")


def _build(payload: dict, **kwargs) -> dict:
    return build_fact_lines(
        symbol="QLYS",
        close=payload.get("close"),
        as_of=payload["as_of"],
        bars=_bars(payload["bars"]) if payload.get("bars") else None,
        companyfacts=payload.get("companyfacts"),
        submissions=payload.get("submissions"),
        finra=payload.get("finra"),
        nasdaq=payload.get("nasdaq"),
        **kwargs,
    )


def test_qlys_card_golden_output():
    built = _build(_qlys())
    assert built["fact_block"] == QLYS_CARD
    assert len(built["fact_block"]) < 1024
    # The separate earnings line on the entry field keeps its old sourced format.
    assert built["earnings_line"] == (
        "Days to next earnings: 15 (estimate) · SEC submissions filing cadence · as of 2026-12-16"
    )


def test_card_has_no_per_line_sources_and_keeps_the_reply_prompt():
    lines = _build(_qlys())["fact_block"].splitlines()
    assert REPLY_PROMPT == "Reply ✅ story holds · ❌ pass · ✏️ one-line story"
    assert lines[-2] == REPLY_PROMPT
    for line in lines[:-1]:
        assert "as of" not in line
        assert "SEC companyfacts" not in line
        assert "Nasdaq profile" not in line
    assert "Common Stock" not in lines[0]


def test_missing_sources_drop_their_pieces():
    payload = _qlys()
    payload["companyfacts"] = None
    payload["bars"] = None
    block = _build(payload)["fact_block"]
    lines = block.splitlines()
    assert lines[0] == "**QLYS** · Qualys · Services-Prepackaged Software"
    assert lines[1] == "$231.86"
    assert "Revenue" not in block
    assert "Cash" not in block
    assert "52w" not in block
    assert "mkt cap" not in block
    assert "Earnings in ~15 days" in block
    assert REPLY_PROMPT in block

    bare = build_fact_lines(symbol="QLYS", close=None, as_of="2026-12-16")
    assert bare["fact_block"] == "**QLYS**\n" + REPLY_PROMPT


def test_security_name_only_shows_the_name_without_common_stock():
    payload = _qlys()
    payload["companyfacts"] = None
    payload["submissions"] = None
    block = _build(payload)["fact_block"]
    assert block.splitlines()[0] == "**QLYS** · Qualys"
    assert "Common Stock" not in block


def test_nasdaq_profile_description_is_used_when_there_is_no_sic():
    payload = _qlys()
    payload["submissions"] = copy.deepcopy(payload["submissions"])
    payload["submissions"].pop("sicDescription")
    payload["nasdaq"] = dict(payload["nasdaq"], description="Cloud security and compliance platform")
    block = _build(payload)["fact_block"]
    assert block.splitlines()[0] == "**QLYS** · Qualys · Cloud security and compliance platform"
    assert block.splitlines()[-1] == "_SEC filings to Nov 9 · Nasdaq Dec 16 · prices Dec 16_"


def test_stale_figure_is_flagged_and_threshold_is_configurable(monkeypatch):
    block = _build(_qlys())["fact_block"]
    assert "op cash flow $357M/yr ⚠️ May data" in block
    assert block.count("⚠️") == 1

    relaxed = _build(_qlys(), stale_days=400)["fact_block"]
    assert "⚠️" not in relaxed

    monkeypatch.setenv("CONVICTION_PAPER_FACT_STALE_DAYS", "400")
    assert "⚠️" not in _build(_qlys())["fact_block"]
    monkeypatch.setenv("CONVICTION_PAPER_FACT_STALE_DAYS", "10")
    strict = _build(_qlys())["fact_block"]
    assert "Cash $555M ⚠️ Nov data" in strict


def test_plain_text_footer_uses_discord_subtext():
    block = _build(_qlys(), embed_field=False)["fact_block"]
    assert block.splitlines()[-1] == "-# SEC filings to Nov 9 · prices Dec 16"


def test_card_fits_an_embed_field_with_every_source():
    payload = _qlys()
    payload["finra"] = {
        "as_of": "2026-11-30",
        "settlement_date": "2026-11-30",
        "short_interest_shares": 1_500_000,
        "days_to_cover": 2.1,
    }
    block = _build(payload)["fact_block"]
    assert "Short interest" in block and "FINRA Nov 30" in block
    assert len(block) <= 1024
