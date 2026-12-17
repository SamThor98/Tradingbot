"""Ticker-to-CIK identity for conviction-paper SEC fact lines.

The shared ``sec-tickers`` cache used to store one CIK, so every later symbol
reused it and the per-ticker companyfacts files inherited that company.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from core import conviction_paper_facts as facts

UA = "TradingBot conviction-facts research@tradingbot.local"
PAYC = ("0001592386", "PAYC", "Paycom Software, Inc.", 800_000_000.0, 60_000_000.0, 100_000_000.0, 150_000_000.0)
CRL = (
    "0001100682",
    "CRL",
    "Charles River Laboratories International, Inc.",
    2_500_000_000.0,
    82_000_000.0,
    200_000_000.0,
    220_000_000.0,
)
VLO = ("0001035002", "VLO", "Valero Energy Corp", 4_000_000_000.0, 300_000_000.0, 400_000_000.0, 480_000_000.0)
SN = ("0001958217", "SN", "SharkNinja, Inc.", 487_800_000.0, 257_500_000.0, 50_000_000.0, 80_000_000.0)
ROSTER = (PAYC, CRL, VLO, SN)


def _companyfacts(row: tuple, *, issued: float | None = None) -> dict:
    cik, _ticker, name, cash, shares, prior, current = row
    gaap: dict = {
        "Revenues": {
            "units": {
                "USD": [
                    {"start": "2024-01-01", "end": "2024-03-31", "val": prior, "filed": "2024-05-01", "form": "10-Q"},
                    {"start": "2025-01-01", "end": "2025-03-31", "val": current, "filed": "2025-05-01", "form": "10-Q"},
                ]
            }
        },
        "CashAndCashEquivalentsAtCarryingValue": {
            "units": {"USD": [{"end": "2025-03-31", "val": cash, "filed": "2025-05-01", "form": "10-Q"}]}
        },
        "CommonStockSharesOutstanding": {
            "units": {"shares": [{"end": "2025-03-31", "val": shares, "filed": "2025-05-01", "form": "10-Q"}]}
        },
    }
    if issued is not None:
        # Later than the outstanding observations, so "latest share fact" would
        # pick issued shares and inflate market cap.
        gaap["CommonStockSharesIssued"] = {
            "units": {"shares": [{"end": "2025-12-31", "val": issued, "filed": "2026-02-01", "form": "10-K"}]}
        }
    return {"cik": int(cik), "entityName": name, "facts": {"us-gaap": gaap}}


def _ticker_file() -> dict:
    payload = {}
    for index, row in enumerate(ROSTER):
        cik, ticker, title, *_rest = row
        payload[str(index)] = {"cik_str": int(cik), "ticker": ticker, "title": title}
    return payload


def _submissions(row: tuple) -> dict:
    cik, ticker, name, *_rest = row
    return {"cik": cik, "name": name, "tickers": [ticker]}


def _row_for_cik(cik: str) -> tuple:
    padded = str(cik).zfill(10)
    for row in ROSTER:
        if row[0] == padded:
            return row
    raise AssertionError(f"unexpected CIK {cik}")


def _patch_sources(monkeypatch, facts_for):
    calls: list[tuple[str, dict[str, str]]] = []

    def _http(url, headers, **_kwargs):
        calls.append((url, dict(headers)))
        if "sec.gov" in url:
            assert headers.get("User-Agent") == UA
        if url.endswith("/company_tickers.json"):
            return _ticker_file()
        if "/companyfacts/CIK" in url:
            return facts_for(url.split("CIK", 1)[1].replace(".json", ""))
        if "/submissions/CIK" in url:
            cik = url.split("CIK", 1)[1].replace(".json", "")
            try:
                return _submissions(_row_for_cik(cik))
            except AssertionError:
                return {"cik": SN[0], "name": SN[2], "tickers": ["SN"]}
        return None

    monkeypatch.setattr(facts, "_http_json", _http)
    monkeypatch.setattr(facts, "_nasdaq_profile", lambda _symbol: None)
    monkeypatch.setattr(facts, "_finra_short_interest", lambda _symbol: None)
    monkeypatch.setattr("config.get_sec_user_agent", lambda _skill=None: UA)
    monkeypatch.setattr("config.get_conviction_paper_fact_cache_hours", lambda _skill=None: 12.0)
    return calls


def _lookup(tmp_path: Path, symbol: str, close: float = 200.0) -> str:
    built = facts.network_fact_lookup(tmp_path, symbol, None, "2026-12-09", close)
    return str(built["fact_block"])


def test_each_ticker_resolves_to_its_own_cik(tmp_path, monkeypatch):
    calls = _patch_sources(monkeypatch, lambda cik: _companyfacts(_row_for_cik(cik)))

    payc = _lookup(tmp_path, "PAYC")
    crl = _lookup(tmp_path, "CRL")
    vlo = _lookup(tmp_path, "VLO")

    assert "Cash $800M" in payc and "+50%" in payc and "mkt cap $12.0B" in payc
    assert "Cash $2.5B" in crl and "+10%" in crl and "mkt cap $16.4B" in crl
    assert "Cash $4.0B" in vlo and "+20%" in vlo and "mkt cap $60.0B" in vlo
    assert "$488M" not in payc + crl + vlo
    assert "+60%" not in payc + crl + vlo

    ticker_calls = [url for url, _headers in calls if url.endswith("/company_tickers.json")]
    fact_urls = [url for url, _headers in calls if "/companyfacts/" in url]
    assert ticker_calls == ["https://www.sec.gov/files/company_tickers.json"]
    assert [url.split("CIK", 1)[1].replace(".json", "") for url in fact_urls] == [PAYC[0], CRL[0], VLO[0]]
    saved = json.loads((tmp_path / ".conviction_paper_facts" / "sec-tickers-v2.json").read_text())
    cached = saved["body"]["tickers"]
    assert cached["PAYC"]["cik"] != cached["CRL"]["cik"] != cached["VLO"]["cik"]
    assert len({row["cik"] for row in cached.values()}) == 4


def test_mismatched_companyfacts_drop_the_fact_line(tmp_path, monkeypatch, caplog):
    sn_doc = _companyfacts(SN)

    def _always_sharkninja(_cik: str) -> dict:
        return sn_doc

    _patch_sources(monkeypatch, _always_sharkninja)
    monkeypatch.setattr(
        facts,
        "_nasdaq_profile",
        lambda _symbol: {"market_cap": 16_400_000_000, "as_of": "2026-12-09", "description": "Drug discovery services"},
    )

    with caplog.at_level(logging.WARNING):
        block = _lookup(tmp_path, "CRL", 200.0)

    assert "does not match CIK 0001100682" in caplog.text
    assert "SEC companyfacts" not in block
    assert "$488M" not in block
    assert "$51.50B" not in block
    assert "shares × close" not in block
    assert "mkt cap $16.4B" in block and "Nasdaq Dec 9" in block
    assert not (tmp_path / ".conviction_paper_facts" / "CRL-companyfacts.json").exists()

    direct = facts.build_fact_lines(
        symbol="CRL",
        close=200.0,
        as_of="2026-12-09",
        companyfacts=sn_doc,
        expected_cik=CRL[0],
        expected_title=CRL[2],
        nasdaq={"market_cap": 16_400_000_000, "as_of": "2026-12-09"},
    )
    assert "SEC companyfacts" not in direct["fact_block"]
    assert "$51.50B" not in direct["fact_block"]
    assert "mkt cap $16.4B" in direct["fact_block"]


def test_poisoned_single_cik_cache_is_rebuilt(tmp_path, monkeypatch, caplog):
    calls = _patch_sources(monkeypatch, lambda cik: _companyfacts(_row_for_cik(cik)))
    now = time.time()
    sn_doc = _companyfacts(SN)
    facts.write_cached(tmp_path, "sec-tickers", {"cik": SN[0]}, now=now)
    facts.write_cached(
        tmp_path,
        "sec-tickers-v2",
        {
            "version": 2,
            "tickers": {
                "PAYC": {"cik": SN[0], "title": SN[2]},
                "CRL": {"cik": SN[0], "title": SN[2]},
                "VLO": {"cik": SN[0], "title": SN[2]},
            },
        },
        now=now,
    )
    for symbol in ("PAYC", "CRL", "VLO"):
        facts.write_cached(tmp_path, f"{symbol}-companyfacts", sn_doc, now=now)

    with caplog.at_level(logging.WARNING):
        payc = _lookup(tmp_path, "PAYC")
        crl = _lookup(tmp_path, "CRL")
        vlo = _lookup(tmp_path, "VLO")

    assert "one CIK for every symbol" in caplog.text
    assert "does not map tickers to distinct CIKs" in caplog.text
    assert "does not match CIK" in caplog.text
    assert "Cash $800M" in payc and "Cash $2.5B" in crl and "Cash $4.0B" in vlo
    assert "$488M" not in payc + crl + vlo
    assert "mkt cap $16.4B" in crl and "$51.50B" not in crl
    assert not (tmp_path / ".conviction_paper_facts" / "sec-tickers.json").exists()

    saved = json.loads((tmp_path / ".conviction_paper_facts" / "sec-tickers-v2.json").read_text())
    cached = saved["body"]["tickers"]
    assert cached["CRL"]["cik"] == CRL[0]
    assert cached["PAYC"]["cik"] == PAYC[0]
    assert cached["CRL"]["cik"] != cached["PAYC"]["cik"]

    repaired = json.loads((tmp_path / ".conviction_paper_facts" / "CRL-companyfacts.json").read_text())
    assert repaired["body"]["entityName"] == CRL[2]
    assert str(repaired["body"]["cik"]).zfill(10) == CRL[0]
    fact_urls = [url for url, _headers in calls if "/companyfacts/" in url]
    assert all(SN[0] not in url for url in fact_urls)
    assert {PAYC[0], CRL[0], VLO[0]} <= {url.split("CIK", 1)[1].replace(".json", "") for url in fact_urls}


def test_market_cap_ignores_issued_shares_and_uses_outstanding():
    doc = _companyfacts(CRL, issued=SN[4])
    doc["facts"]["dei"] = {
        "EntityCommonStockSharesOutstanding": {
            "units": {"shares": [{"end": "2025-09-30", "val": CRL[4], "filed": "2025-11-01", "form": "10-Q"}]}
        }
    }
    built = facts.build_fact_lines(symbol="CRL", close=200.0, as_of="2026-12-09", companyfacts=doc)
    assert "mkt cap $16.4B" in built["fact_block"] and "SEC filings" in built["fact_block"]
    assert "$51.50B" not in built["fact_block"]

    issued_only = {
        "cik": int(CRL[0]),
        "entityName": CRL[2],
        "facts": {
            "us-gaap": {
                "CommonStockSharesIssued": {
                    "units": {"shares": [{"end": "2025-09-30", "val": SN[4], "filed": "2025-11-01", "form": "10-Q"}]}
                }
            }
        },
    }
    fallback = facts.build_fact_lines(
        symbol="CRL",
        close=200.0,
        as_of="2026-12-09",
        companyfacts=issued_only,
        nasdaq={"market_cap": 16_400_000_000, "as_of": "2026-12-09"},
    )
    assert "shares × close" not in fallback["fact_block"]
    assert "mkt cap $16.4B" in fallback["fact_block"] and "Nasdaq Dec 9" in fallback["fact_block"]


def test_document_match_accepts_cik_or_entity_name():
    assert facts.sec_document_matches(
        {"cik": 1100682, "entityName": "CHARLES RIVER LABORATORIES INTERNATIONAL INC"},
        symbol="CRL",
        expected_cik="1100682",
        expected_title=CRL[2],
    )
    assert facts.sec_document_matches(
        {"entityName": "Valero Energy Corp/TX"},
        symbol="VLO",
        expected_cik=VLO[0],
        expected_title="Valero Energy Corp",
    )
    assert not facts.sec_document_matches(
        {"cik": int(SN[0]), "entityName": "SharkNinja, Inc."},
        symbol="CRL",
        expected_cik=CRL[0],
        expected_title=CRL[2],
    )
    assert not facts.sec_document_matches(
        {"cik": "0001496455", "name": "Glaukos Corp", "tickers": ["GKOS"]},
        symbol="ROIV",
        expected_cik="0001496455",
        expected_title="Roivant Sciences Ltd.",
    )
