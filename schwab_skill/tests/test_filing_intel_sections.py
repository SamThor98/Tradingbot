"""Section extraction, 8-K buyback, and Form 4 parsing."""

from __future__ import annotations

from filing_intel_support import latest_doc, load_text

from core.filing_intel.eightk import classify_8k
from core.filing_intel.form4 import parse_form4
from core.filing_intel.sections import extract_sections
from sec_filing_reader import _normalize_text


def test_section_extraction_finds_mda_and_handles_toc() -> None:
    text = """
    TABLE OF CONTENTS
    Item 1A. Risk Factors 12
    Item 7. Management Discussion 30

    Item 1A. Risk Factors
    We face competition and supply risk. This section is long enough to beat the table of contents duplicate because it continues with several sentences about customers, factories, and liquidity needs of the business over the coming year.

    Item 1B. Unresolved Staff Comments
    None.

    Item 7. Management Discussion
    Results of operations improved.
    Liquidity and Capital Resources
    Cash remains adequate for the next twelve months and the company has no revolver draws outstanding at quarter end.
    Critical Accounting Estimates
    None.
    Item 7A. Market Risk
    """
    sections = {row["section_key"]: row for row in extract_sections(text, "10-K")}
    assert sections["risk_factors"]["extractor"] != "missing"
    assert sections["mda"]["char_count"] > 40
    assert sections["liquidity"]["char_count"] > 20


def test_incorporated_by_reference_is_missing() -> None:
    text = "Item 1A. Risk Factors\nThe information is incorporated by reference to the proxy.\nItem 1B. Unresolved\n"
    sections = {row["section_key"]: row for row in extract_sections(text, "10-K")}
    assert sections["risk_factors"]["extractor"] == "missing"


def test_plab_buyback_8k_tagged() -> None:
    html = load_text(latest_doc("PLAB", "8-K_"))
    text = _normalize_text(html)
    events = classify_8k(
        ticker="PLAB",
        cik="0000810136",
        accession="0000810136-26-000013",
        filing_date="2026-12-28",
        items="8.01,9.01",
        text=text,
    )
    buybacks = [
        event for event in events if "buyback" in (event.get("tags_json") or []) or event["change_type"] == "buyback"
    ]
    assert buybacks
    assert buybacks[0]["amount_usd"] == 50_000_000
    assert buybacks[0]["event_date"] == "2026-12-28"


def test_form4_parser_reads_recorded_xml() -> None:
    xml = load_text(latest_doc("PLAB", "4_"))
    parsed = parse_form4(
        xml, ticker="PLAB", cik="0000810136", accession="0001140361-26-047260", filing_date="2026-12-01"
    )
    assert "trades" in parsed
