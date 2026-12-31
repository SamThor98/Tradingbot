"""Decision inbox theses cite stored evidence or say 'no sourced thesis yet'."""

from __future__ import annotations

from typing import Any

from core.decision_inbox import NO_SOURCED_THESIS, build_decision_inbox, build_sourced_thesis

AS_OF = "2026-12-29T21:00:00Z"
TEMPLATE_FRAGMENTS = (
    "Rank is not a trade instruction",
    "A pending approval is stored",
    "Holding is on the current book",
    "Holding is also on the last scan",
    "Last-scan candidate",
)


def _verified_event(**overrides: Any) -> dict[str, Any]:
    event: dict[str, Any] = {
        "ticker": "JAKK",
        "event_date": "2026-12-28",
        "summary": "Buyback authorization increased",
        "source": "8-K",
        "section_key": "item_8_01",
        "accession": "0000000000-26-000010",
        "availability_verified": True,
        "source_available_at": "2026-12-28T21:05:00Z",
    }
    event.update(overrides)
    return event


def _by_ticker(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {item["ticker"]: item for item in payload["items"]}


def _assert_no_template(payload: dict[str, Any]) -> None:
    for item in payload["items"]:
        for fragment in TEMPLATE_FRAGMENTS:
            assert fragment not in item["thesis"], (item["ticker"], item["thesis"])
        assert item["places_order"] is False
    assert payload["places_order"] is False


def test_no_evidence_shows_no_sourced_thesis_for_every_kind() -> None:
    payload = build_decision_inbox(
        last_scan={
            "at": "2026-12-29T14:47:00Z",
            "signals": [{"ticker": "UFPT", "signal_score": 81}, {"ticker": "AAPL", "signal_score": 70}],
        },
        portfolio={"positions": [{"ticker": "JAKK"}]},
        pending=[{"ticker": "UFPT", "status": "pending"}],
        events=[],
        records=[],
        as_of=AS_OF,
    )
    kinds = {item["kind"] for item in payload["items"]}
    assert kinds == {"pending", "holding", "candidate"}
    for item in payload["items"]:
        assert item["thesis"] == NO_SOURCED_THESIS
        assert item["thesis_sources"] == []
        assert item["thesis_sourced"] is False
    _assert_no_template(payload)


def test_unverified_or_future_filing_is_not_cited() -> None:
    unverified = _verified_event()
    unverified.pop("availability_verified")
    future = _verified_event(source_available_at="2026-12-30T00:00:00Z")
    for event in (unverified, future):
        payload = build_decision_inbox(
            portfolio={"positions": [{"ticker": "JAKK"}]},
            events=[event],
            as_of=AS_OF,
        )
        jakk = _by_ticker(payload)["JAKK"]
        assert jakk["thesis"] == NO_SOURCED_THESIS
        assert "0000000000-26-000010" not in jakk["thesis"]


def test_verified_filing_thesis_cites_accession_section_and_date() -> None:
    payload = build_decision_inbox(
        portfolio={"positions": [{"ticker": "JAKK"}]},
        events=[_verified_event()],
        as_of=AS_OF,
    )
    jakk = _by_ticker(payload)["JAKK"]
    assert jakk["thesis_sourced"] is True
    assert "Filing accession 0000000000-26-000010" in jakk["thesis"]
    assert "section item_8_01" in jakk["thesis"]
    assert "filing date 2026-12-28" in jakk["thesis"]
    assert "Buyback authorization increased" in jakk["thesis"]
    source = jakk["thesis_sources"][0]
    assert source["kind"] == "filing"
    assert source["accession"] == "0000000000-26-000010"
    assert source["section"] == "item_8_01"
    assert source["available_at"] == "2026-12-28T21:05:00Z"
    assert jakk["places_order"] is False


def test_filing_without_section_or_accession_stays_honest() -> None:
    no_section = build_decision_inbox(
        portfolio={"positions": [{"ticker": "JAKK"}]},
        events=[_verified_event(section_key=None)],
        as_of=AS_OF,
    )
    assert "section Unknown" in _by_ticker(no_section)["JAKK"]["thesis"]
    no_accession = build_decision_inbox(
        portfolio={"positions": [{"ticker": "JAKK"}]},
        events=[_verified_event(accession="")],
        as_of=AS_OF,
    )
    assert _by_ticker(no_accession)["JAKK"]["thesis"] == NO_SOURCED_THESIS


def test_floor_screen_values_are_cited_with_screen_date() -> None:
    payload = build_decision_inbox(
        last_scan={"at": "2026-12-29T14:47:00Z", "signals": [{"ticker": "AAPL", "signal_score": 70}]},
        floor_screens=[
            {
                "ticker": "AAPL",
                "screen_date": "2026-12-26",
                "tier": "watch",
                "hard_floor": 150.0,
            },
            {
                "ticker": "AAPL",
                "screen_date": "2026-12-29",
                "tier": "ready",
                "hard_floor": 162.5,
                "hard_floor_type": "cash",
                "pct_above_floor": 8.25,
                "score": 71,
            },
            {
                "ticker": "AAPL",
                "screen_date": "2026-12-30",
                "tier": "ready",
                "hard_floor": 999.0,
            },
        ],
        as_of=AS_OF,
    )
    aapl = _by_ticker(payload)["AAPL"]
    assert aapl["thesis"].startswith("Floor screen dated 2026-12-29: tier ready")
    assert "hard floor 162.5 (cash)" in aapl["thesis"]
    assert "8.25% above floor" in aapl["thesis"]
    assert "score 71" in aapl["thesis"]
    assert "999" not in aapl["thesis"]
    assert "150" not in aapl["thesis"]
    assert aapl["thesis_sources"][0]["kind"] == "floor_screen"


def test_insufficient_floor_screen_is_not_a_thesis() -> None:
    payload = build_decision_inbox(
        last_scan={"at": "2026-12-29T14:47:00Z", "signals": [{"ticker": "AAPL"}]},
        floor_screens=[
            {"ticker": "AAPL", "screen_date": "2026-12-29", "tier": "insufficient_data", "hard_floor": None}
        ],
        as_of=AS_OF,
    )
    assert _by_ticker(payload)["AAPL"]["thesis"] == NO_SOURCED_THESIS


def test_research_finding_is_cited_with_its_date_and_future_finding_is_ignored() -> None:
    payload = build_decision_inbox(
        pending=[{"ticker": "UFPT", "status": "pending"}],
        research_findings=[
            {
                "ticker": "UFPT",
                "finding": "Gross margin held above the stored five-year median",
                "as_of": "2026-12-20",
                "source": "driver_study",
            },
            {"ticker": "UFPT", "finding": "Future finding", "as_of": "2027-01-05"},
            {"ticker": "UFPT", "finding": "Undated finding"},
        ],
        as_of=AS_OF,
    )
    ufpt = _by_ticker(payload)["UFPT"]
    assert ufpt["kind"] == "pending"
    assert "Stored research finding dated 2026-12-20 (driver_study)" in ufpt["thesis"]
    assert "Gross margin held above the stored five-year median" in ufpt["thesis"]
    assert "Future finding" not in ufpt["thesis"]
    assert "Undated finding" not in ufpt["thesis"]
    assert ufpt["places_order"] is False


def test_missing_as_of_clock_does_not_cite_floor_or_findings() -> None:
    payload = build_decision_inbox(
        last_scan={"signals": [{"ticker": "AAPL"}]},
        floor_screens=[{"ticker": "AAPL", "screen_date": "2026-12-29", "tier": "ready", "hard_floor": 1.0}],
        research_findings=[{"ticker": "AAPL", "finding": "x", "as_of": "2026-12-20"}],
    )
    assert _by_ticker(payload)["AAPL"]["thesis"] == NO_SOURCED_THESIS


def test_build_sourced_thesis_combines_sources_without_inventing_numbers() -> None:
    thesis, sources = build_sourced_thesis(
        filing_event=_verified_event(),
        floor_row={"ticker": "JAKK", "screen_date": "2026-12-29", "tier": "ready"},
    )
    assert [source["kind"] for source in sources] == ["filing", "floor_screen"]
    assert thesis == " ".join(source["line"] for source in sources)
    assert "hard floor" not in thesis
    assert build_sourced_thesis() == (NO_SOURCED_THESIS, [])
