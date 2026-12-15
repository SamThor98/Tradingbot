"""Theme file: Sam's baskets, reference ETFs, and the government-news placeholder."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.themes import load_themes, resolved_members, theme_by_id, unresolved_symbols

SEEDED_ETF = {
    "semicap_equipment": ["SMH"],
    "chips": ["SOXX"],
    "cybersecurity": ["CIBR", "HACK"],
    "quantum_computing": ["QTUM"],
}
TOKENIZATION = ["ICE", "COIN", "CRCL", "FIGR", "SECZ", "TW"]


def test_catalog_maps_each_theme_without_invented_members() -> None:
    catalog = load_themes()
    assert catalog["version"] == 1
    ids = [theme["id"] for theme in catalog["themes"]]
    assert ids == [
        "semicap_equipment",
        "chips",
        "cybersecurity",
        "quantum_computing",
        "tokenization",
        "government_news",
    ]
    for theme_id, etfs in SEEDED_ETF.items():
        theme = theme_by_id(catalog, theme_id)
        assert theme is not None
        assert theme["kind"] == "basket"
        assert theme["reference_etfs"] == etfs
        assert theme["member_source"] == "reference_etf_only"
        assert [member["symbol"] for member in theme["members"]] == etfs
        assert resolved_members(theme) == etfs
        assert all(member["unresolved"] is False for member in theme["members"])

    token = theme_by_id(catalog, "tokenization")
    assert token is not None
    assert token["reference_etfs"] == []
    assert "no clean reference etf" in token["note"].lower()
    assert [member["symbol"] for member in token["members"]] == TOKENIZATION
    assert resolved_members(token) == TOKENIZATION

    news = theme_by_id(catalog, "government_news")
    assert news is not None
    assert news["kind"] == "placeholder"
    assert news["members"] == []
    assert news["reference_etfs"] == []
    assert resolved_members(news) == []
    assert "headline-to-sector tracker" in news["note"]
    assert "not a ticker basket" in news["note"]
    assert unresolved_symbols(catalog) == []


def test_unresolved_member_stays_in_the_file_and_out_of_the_series(tmp_path: Path) -> None:
    payload = {
        "version": 1,
        "themes": [
            {
                "id": "tokenization",
                "name": "Tokenization",
                "kind": "basket",
                "reference_etfs": [],
                "members": [
                    {"symbol": "ice", "unresolved": False},
                    {"symbol": "SECZ", "unresolved": True},
                ],
                "note": "No clean reference ETF.",
            }
        ],
    }
    path = tmp_path / "themes.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    catalog = load_themes(path=path)
    theme = catalog["themes"][0]
    assert theme["members"][1] == {"symbol": "SECZ", "unresolved": True}
    assert resolved_members(theme) == ["ICE"]
    assert unresolved_symbols(catalog) == ["SECZ"]


def test_placeholder_cannot_carry_a_basket_and_bad_json_fails(tmp_path: Path) -> None:
    placeholder = {
        "version": 1,
        "themes": [
            {
                "id": "government_news",
                "name": "Government news",
                "kind": "placeholder",
                "members": [{"symbol": "SPY", "unresolved": False}],
            }
        ],
    }
    path = tmp_path / "themes.json"
    path.write_text(json.dumps(placeholder), encoding="utf-8")
    with pytest.raises(ValueError, match="cannot list members"):
        load_themes(path=path)

    path.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid JSON"):
        load_themes(path=path)

    missing = tmp_path / "missing.json"
    with pytest.raises(ValueError, match="not found"):
        load_themes(path=missing)
