"""CSS-only nav/skip/legend correction checks."""

from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMPLETE = Path(r"D:/TradingBot_cio_research_complete_20261230")
MATRIX = Path(r"D:/TradingBot_cio_operator_matrix_20261230")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_only_three_css_runtime_files_changed() -> None:
    changed = []
    for name in (
        "preview.js",
        "preview_app.py",
        "index.html",
        "researchFundamentalsComparison.js",
        "researchFundamentalsComparison.css",
        "researchValuationScope.js",
        "researchCvxReconciledHistory.js",
        "researchRetailSales.js",
        "researchLaborMacro.js",
        "researchInflationCpi.js",
    ):
        if _sha(ROOT / name) != _sha(COMPLETE / name):
            changed.append(name)
    assert changed == []
    assert _sha(ROOT / "preview.css") != _sha(COMPLETE / "preview.css")
    assert _sha(ROOT / "researchOperatorNavigation.css") != _sha(
        COMPLETE / "researchOperatorNavigation.css"
    )
    assert _sha(ROOT / "researchCvxReconciledHistory.css") != _sha(
        COMPLETE / "researchCvxReconciledHistory.css"
    )


def test_skip_nav_and_legend_css() -> None:
    preview = (ROOT / "preview.css").read_text(encoding="utf-8")
    nav = (ROOT / "researchOperatorNavigation.css").read_text(encoding="utf-8")
    cvx = (ROOT / "researchCvxReconciledHistory.css").read_text(encoding="utf-8")
    matrix_preview = (MATRIX / "preview.css").read_text(encoding="utf-8")
    matrix_nav = (MATRIX / "researchOperatorNavigation.css").read_text(encoding="utf-8")
    assert "position: fixed;" in preview
    assert "top: -4.5rem;" in preview
    assert ".cio-preview-skip:focus-visible" in preview
    assert "transform: translateY(-160%);" not in preview
    assert "z-index: 50;" in preview
    assert "@media (min-width: 2560px)" in preview
    assert "@media (min-width: 3840px)" in preview
    assert "position: fixed;" in matrix_preview
    assert ".cio-operator-nav-actions button" in nav
    assert ".cio-operator-nav-actions button" in matrix_nav
    assert "display: inline;" in cvx
    assert "overflow-wrap: anywhere;" in cvx
    assert "display: inline-block;" in cvx
    assert "display: inline-flex;" not in cvx
