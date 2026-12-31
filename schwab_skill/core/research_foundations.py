"""Research Foundations evidence-library assembler.

Pure payload builder for annotated study cards, planned experiments,
baseline runs, and falsification conditions. Reads only an explicit
allowlist of project reports and artifacts, or injected fixtures.
Never fetches, never opens a broker session, never accepts an
arbitrary path, and never returns credentials.

Tenant callers fail closed. Operator callers must inject ``skill_dir``.
Unknown numeric fields stay ``None``. A stored zero stays zero.
Promotion stays false.
"""

from __future__ import annotations

import json
import logging
import math
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

SCHEMA_ID = "research_foundations_v1"
ENGINE_ID = "research_foundations_v1"

AUDIENCE_TENANT = "tenant"
AUDIENCE_OPERATOR = "operator"
ALLOWED_AUDIENCES = (AUDIENCE_TENANT, AUDIENCE_OPERATOR)

STATUS_OK = "ok"
STATUS_PARTIAL = "partial"
STATUS_UNKNOWN = "unknown"
STATUS_UNAVAILABLE = "unavailable"
STATUS_INVALID = "invalid"
STATUS_UNMEASURED = "UNMEASURED"

READ_FULL = "full_read"
READ_ABSTRACT = "abstract"
READ_CITATION = "citation_only"
ALLOWED_READ_DEPTHS = (READ_FULL, READ_ABSTRACT, READ_CITATION)

KIND_JSON = "json"
KIND_TEXT = "text"

# Static allowlist. Callers cannot add paths. Values are skill-relative.
ALLOWLISTED_SOURCES: dict[str, dict[str, str]] = {
    "preregistration": {
        "relpath": "research/edge_preregistration.json",
        "kind": KIND_JSON,
        "role": "locked_hypotheses",
    },
    "cycle4_preregistration": {
        "relpath": "research/edge_preregistration_cycle4.json",
        "kind": KIND_JSON,
        "role": "planned_experiments",
    },
    "e1_amendment": {
        "relpath": "research/edge_amendment_e1_m1_prospective.json",
        "kind": KIND_JSON,
        "role": "prospective_amendment",
    },
    "experiment_ledger": {
        "relpath": "research/out/edge_discovery_experiment_ledger.json",
        "kind": KIND_JSON,
        "role": "examined_hypotheses",
    },
    "dossier": {
        "relpath": "research/out/edge_discovery_dossier.json",
        "kind": KIND_JSON,
        "role": "cycle2_dossier",
    },
    "cio_verdict": {
        "relpath": "research/out/edge_discovery_cio_verdict.md",
        "kind": KIND_TEXT,
        "role": "cycle2_verdict",
    },
    "cycle3_audit": {
        "relpath": "research/out/edge_discovery_cycle3_audit.json",
        "kind": KIND_JSON,
        "role": "quarantined_alpha_audit",
    },
    "cycle4_ledger": {
        "relpath": "research/out/cycle4/cycle4_experiment_ledger.json",
        "kind": KIND_JSON,
        "role": "cycle4_diagnostic",
    },
    "cycle4_verdict": {
        "relpath": "research/out/cycle4/cycle4_cio_verdict.md",
        "kind": KIND_TEXT,
        "role": "cycle4_verdict",
    },
    "evidence_ledger": {
        "relpath": "research/out/prospective/evidence_ledger.json",
        "kind": KIND_JSON,
        "role": "historical_evidence_ledger",
    },
    "data_readiness": {
        "relpath": "research/out/prospective/data_readiness_audit.json",
        "kind": KIND_JSON,
        "role": "data_blockers",
    },
    "invented_edge": {
        "relpath": "research/out/invented_edge_swarm.json",
        "kind": KIND_JSON,
        "role": "baseline_runs",
    },
    "three_minds": {
        "relpath": "research/out/three_minds.json",
        "kind": KIND_JSON,
        "role": "baseline_runs",
    },
    "signal_edge_ledger": {
        "relpath": "signal_edge_ledger.json",
        "kind": KIND_JSON,
        "role": "historical_signal_ledger",
    },
    "phase1_gate": {
        "relpath": "phase1_progress_signal_gate.json",
        "kind": KIND_JSON,
        "role": "phase1_baseline",
    },
    "experiments_v2_analysis": {
        "relpath": "validation_artifacts/omega2/experiments_v2/analysis.json",
        "kind": KIND_JSON,
        "role": "operator_2x2",
    },
}

ALLOWED_RELPATHS = frozenset(row["relpath"] for row in ALLOWLISTED_SOURCES.values())
ALLOWED_SOURCE_IDS = frozenset(ALLOWLISTED_SOURCES)

SECRET_KEY_RE = re.compile(
    r"(api[_-]?key|secret|token|password|credential|authorization|bearer)",
    re.IGNORECASE,
)
SAFE_HTTPS_RE = re.compile(r"^https://[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+$")

CATEGORIES = (
    "short_term_reversal",
    "cross_sectional_momentum",
    "time_series_trend",
    "stage_breakout",
    "investment_profitability",
    "overnight_intraday",
    "opening_range",
    "expectations_surprise",
)

STANDING_CAVEATS = (
    "Literature claims are not local measurements.",
    "Read-depth labels record what this library actually reviewed.",
    "2020-2026 is examined development evidence, not a holdout.",
    "UNMEASURED is not a pass. Missing numbers stay Unknown.",
    "Promotion stays false. Plugin LIVE is quoted from the stored ledger.",
    "This assembler does not place orders or call Schwab.",
)

# Bibliographic cards. Project citations come from scan_catalog, invented-edge,
# three-minds, and horizon-strategy notes. Publisher abstracts were checked on
# 2026-12-29. No card is labeled full_read: this pass did not complete a full
# paper review. Practitioner books stay citation_only with no URL.
SOURCE_CARDS: tuple[dict[str, Any], ...] = (
    {
        "id": "jegadeesh_1990",
        "category": "short_term_reversal",
        "title": "Evidence of Predictable Behavior of Security Returns",
        "authors": ["Narasimhan Jegadeesh"],
        "published": "1990-07",
        "venue": "Journal of Finance 45(3)",
        "primary_url": "https://doi.org/10.1111/j.1540-6261.1990.tb05110.x",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "core/scan_catalog.py st_reversal_5d / weekly_reversal",
            "wiki/horizon-strategies.md",
        ],
        "mechanism": (
            "Publisher abstract: monthly individual-stock returns show negative "
            "first-order serial correlation, with stronger positive correlation "
            "at longer lags, including twelve months."
        ),
        "limits": (
            "The paper studies monthly loser/winner portfolios. Local screens "
            "are single-name completed-bar bounce rules with a dollar-volume "
            "floor, not that portfolio book."
        ),
        "proposed_experiment": (
            "Keep the local 5-day and weekly bounce screens in research. Do not "
            "treat a bounce hit as a Jegadeesh 1990 portfolio replication."
        ),
        "local_sleeve_ids": ["st_reversal_5d", "weekly_reversal"],
    },
    {
        "id": "lehmann_1990",
        "category": "short_term_reversal",
        "title": "Fads, Martingales, and Market Efficiency",
        "authors": ["Bruce N. Lehmann"],
        "published": "1990-02",
        "venue": "Quarterly Journal of Economics 105(1)",
        "primary_url": "https://doi.org/10.2307/2937816",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "core/scan_catalog.py st_reversal_5d / weekly_reversal",
        ],
        "mechanism": (
            "Publisher abstract: weekly winners and losers reverse the next "
            "week; the abstract attributes the pattern to liquidity provision "
            "around large price changes."
        ),
        "limits": (
            "Weekly winner/loser reversal is not the local single-name bounce "
            "screen. Transaction-cost survival is a paper claim, not a local PF."
        ),
        "proposed_experiment": (
            "If a weekly reversal sleeve is scored, measure it as a local "
            "completed-Friday screen after costs, not as the Lehmann portfolio."
        ),
        "local_sleeve_ids": ["st_reversal_5d", "weekly_reversal"],
    },
    {
        "id": "avramov_chordia_goyal_2006",
        "category": "short_term_reversal",
        "title": "Liquidity and Autocorrelations in Individual Stock Returns",
        "authors": ["Doron Avramov", "Tarun Chordia", "Amit Goyal"],
        "published": "2006-10",
        "venue": "Journal of Finance 61(5)",
        "primary_url": "https://doi.org/10.1111/j.1540-6261.2006.01060.x",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "core/scan_catalog.py st_reversal_5d caveat",
        ],
        "mechanism": (
            "Publisher abstract: short-run reversals concentrate in high-turnover, "
            "low-liquidity stocks; contrarian profits are smaller than likely "
            "transaction costs."
        ),
        "limits": (
            "The local $2M ADV floor removes many illiquid names where the paper "
            "effect concentrated. That is a construction difference, not a local "
            "replication."
        ),
        "proposed_experiment": (
            "Do not score the bounce screen on the illiquid tail the paper used. "
            "Keep the liquidity floor and label the sleeve a proxy."
        ),
        "local_sleeve_ids": ["st_reversal_5d"],
    },
    {
        "id": "jegadeesh_titman_1993",
        "category": "cross_sectional_momentum",
        "title": "Returns to Buying Winners and Selling Losers: Implications for Stock Market Efficiency",
        "authors": ["Narasimhan Jegadeesh", "Sheridan Titman"],
        "published": "1993-03",
        "venue": "Journal of Finance 48(1)",
        "primary_url": "https://doi.org/10.1111/j.1540-6261.1993.tb04702.x",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "core/scan_catalog.py momentum_12_1",
            "research/edge_preregistration.json simple_momentum control",
        ],
        "mechanism": (
            "Publisher abstract: buying past winners and selling past losers "
            "produced positive 3- to 12-month returns that the authors say were "
            "not explained by systematic risk; part of the first-year abnormal "
            "return dissipated over the next two years."
        ),
        "limits": (
            "The paper is a winner-minus-loser book. The local 12-1 sleeve is a "
            "single-name strength screen. Edge-discovery used 12-1 as a control, "
            "and that control itself had negative development excess versus SPY."
        ),
        "proposed_experiment": (
            "Keep 12-1 as a control. A local screen that beats a negative 12-1 "
            "control is not positive alpha versus SPY."
        ),
        "local_sleeve_ids": ["momentum_12_1"],
    },
    {
        "id": "jegadeesh_titman_2001",
        "category": "cross_sectional_momentum",
        "title": "Profitability of Momentum Strategies: An Evaluation of Alternative Explanations",
        "authors": ["Narasimhan Jegadeesh", "Sheridan Titman"],
        "published": "2001-04",
        "venue": "Journal of Finance 56(2)",
        "primary_url": "https://doi.org/10.1111/0022-1082.00342",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "core/scan_catalog.py momentum_12_1",
        ],
        "mechanism": (
            "Publisher abstract: momentum profits continued in the 1990s, which "
            "the authors treat as evidence against data-snooping of the 1993 "
            "result; behavioral delayed-overreaction support is described as "
            "requiring caution."
        ),
        "limits": (
            "A 1990s continuation result is not a 2015-2026 local measurement. "
            "The local 12-1 control on the edge-discovery panel was negative "
            "versus SPY after costs."
        ),
        "proposed_experiment": (
            "Do not import the 2001 continuation claim as a local expected PF. "
            "Score any 12-1 sleeve on the frozen local panel after costs."
        ),
        "local_sleeve_ids": ["momentum_12_1"],
    },
    {
        "id": "moskowitz_ooi_pedersen_2012",
        "category": "time_series_trend",
        "title": "Time series momentum",
        "authors": ["Tobias J. Moskowitz", "Yao Hua Ooi", "Lasse Heje Pedersen"],
        "published": "2012",
        "venue": "Journal of Financial Economics 104(2)",
        "primary_url": "https://doi.org/10.1016/j.jfineco.2011.11.003",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "core/scan_catalog.py tsmom_12m",
        ],
        "mechanism": (
            "Publisher abstract: 1- to 12-month return persistence in equity-index, "
            "currency, commodity, and bond futures, with partial reversal at "
            "longer horizons; the paper studies a diversified futures overlay."
        ),
        "limits": (
            "Original TSMOM is a vol-scaled futures book. The local sleeve is a "
            "single-name month-end close versus the close 12 months earlier."
        ),
        "proposed_experiment": (
            "Keep tsmom_12m labeled as a single-name analog. Do not present it as crisis-alpha futures TSMOM."
        ),
        "local_sleeve_ids": ["tsmom_12m"],
    },
    {
        "id": "faber_2007",
        "category": "time_series_trend",
        "title": "A Quantitative Approach to Tactical Asset Allocation",
        "authors": ["Meb Faber"],
        "published": "2007",
        "venue": "Journal of Wealth Management; SSRN 962461",
        "primary_url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=962461",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "core/scan_catalog.py monthly_position",
            "wiki/horizon-strategies.md",
        ],
        "mechanism": (
            "Publisher/SSRN abstract: a moving-average timing model on asset-class "
            "indices, tested in-sample on U.S. equities and out-of-sample on other "
            "markets, with later updates posted on the same SSRN record."
        ),
        "limits": (
            "The paper uses asset-class total-return indices. The local sleeve is "
            "a single-name month-end close versus a rising 10-month SMA on "
            "split-adjusted prices, not dividend-adjusted total return."
        ),
        "proposed_experiment": (
            "Score monthly_position as a local single-name analog. Do not treat it as the Faber GTAA ETF book."
        ),
        "local_sleeve_ids": ["monthly_position"],
    },
    {
        "id": "cooper_gulen_schill_2008",
        "category": "investment_profitability",
        "title": "Asset Growth and the Cross-Section of Stock Returns",
        "authors": ["Michael J. Cooper", "Huseyin Gulen", "Michael J. Schill"],
        "published": "2008-08",
        "venue": "Journal of Finance 63(4)",
        "primary_url": "https://doi.org/10.1111/j.1540-6261.2008.01370.x",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "docs/INVENTED_EDGE_SWARM.md conservative_compounder",
        ],
        "mechanism": (
            "Publisher abstract: firm-level annual asset growth predicts later "
            "abnormal returns and retains forecasting ability on large-cap stocks."
        ),
        "limits": (
            "The invented-edge book combined low asset growth with a gross-profit "
            "median filter, a 200-day trend gate, and a 63-session hold. That is "
            "not the paper's cross-sectional sort."
        ),
        "proposed_experiment": (
            "The stored conservative_compounder development book failed its bar. "
            "Do not retune that sample. A new test needs a new preregistration."
        ),
        "local_sleeve_ids": ["conservative_compounder"],
    },
    {
        "id": "novy_marx_2013",
        "category": "investment_profitability",
        "title": "The other side of value: The gross profitability premium",
        "authors": ["Robert Novy-Marx"],
        "published": "2013",
        "venue": "Journal of Financial Economics 108(1)",
        "primary_url": "https://doi.org/10.1016/j.jfineco.2013.01.003",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "docs/INVENTED_EDGE_SWARM.md conservative_compounder",
        ],
        "mechanism": (
            "Publisher abstract: gross profits-to-assets predicts the cross "
            "section of average returns with power comparable to book-to-market."
        ),
        "limits": (
            "Gross profit is missing for many financials in the local SEC book. "
            "The stored development book did not beat its random control on "
            "average R."
        ),
        "proposed_experiment": (
            "Do not treat the failed conservative_compounder development print "
            "as a Novy-Marx replication. Missing gross profit stays missing."
        ),
        "local_sleeve_ids": ["conservative_compounder"],
    },
    {
        "id": "bogousslavsky_2021",
        "category": "overnight_intraday",
        "title": "The cross-section of intraday and overnight returns",
        "authors": ["Vincent Bogousslavsky"],
        "published": "2021",
        "venue": "Journal of Financial Economics 141(1)",
        "primary_url": "https://doi.org/10.1016/j.jfineco.2020.07.020",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "core/scan_catalog.py overnight_gap_fade",
        ],
        "mechanism": (
            "Publisher abstract: overnight margin and lending constraints give "
            "arbitrageurs a reason to cut mispricing positions before the close; "
            "a mispricing factor earns daytime returns and does poorly at day's end."
        ),
        "limits": (
            "The local sleeve labels a completed session where a gap down "
            "recovered by the close. It is not an overnight hold and not the "
            "paper's mispricing-factor book."
        ),
        "proposed_experiment": (
            "Keep overnight_gap_fade as an EOD diagnostic label. Do not score it "
            "as an open fade or overnight premium harvest."
        ),
        "local_sleeve_ids": ["overnight_gap_fade"],
    },
    {
        "id": "nyfed_overnight_drift_2021",
        "category": "overnight_intraday",
        "title": "The Overnight Drift in U.S. Equity Returns",
        "authors": ["Nina Boyarchenko", "Lars C. Larsen", "Paul Whelan"],
        "published": "2021-05-26",
        "venue": "Liberty Street Economics, Federal Reserve Bank of New York",
        "primary_url": "https://libertystreeteconomics.newyorkfed.org/2021/05/the-overnight-drift-in-us-equity-returns/",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "core/scan_catalog.py overnight_gap_fade cites NY Fed overnight drift",
        ],
        "mechanism": (
            "The New York Fed post documents positive overnight S&P 500 futures "
            "returns concentrated around the European open, which the authors "
            "interpret as compensation for end-of-day liquidity provision."
        ),
        "limits": (
            "The post studies index futures, not single-name gap-recovery labels. "
            "The catalog citation groups this post with Bogousslavsky 2021; they "
            "are distinct sources."
        ),
        "proposed_experiment": (
            "Do not use the NY Fed futures overnight drift as a local single-name "
            "expected return. Keep the gap-recovery sleeve diagnostic."
        ),
        "local_sleeve_ids": ["overnight_gap_fade"],
    },
    {
        "id": "zarattini_barbon_aziz_2024",
        "category": "opening_range",
        "title": "A Profitable Day Trading Strategy For The U.S. Equity Market",
        "authors": ["Carlo Zarattini", "Andrea Barbon", "Andrew Aziz"],
        "published": "2024-02-16",
        "venue": "Swiss Finance Institute Research Paper 24-98; SSRN 4729284",
        "primary_url": "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4729284",
        "url_status": "verified_publisher",
        "read_depth": READ_ABSTRACT,
        "project_citations": [
            "core/scan_catalog.py opening_range_breakout",
        ],
        "mechanism": (
            "SSRN abstract: 5-minute opening-range breakout on stocks in play, "
            "with a top-20 relative-volume portfolio, using 2016-2023 U.S. stocks."
        ),
        "limits": (
            "The local sleeve is a completed-daily RVOL strong-close screen. It "
            "is not a 5-minute ORB engine. Paper performance figures are not "
            "local measurements and are not imported here."
        ),
        "proposed_experiment": (
            "If ORB is tested locally, it needs minute bars and a stocks-in-play "
            "definition. The daily proxy cannot stand in for that test."
        ),
        "local_sleeve_ids": ["opening_range_breakout"],
    },
    {
        "id": "weinstein_1988",
        "category": "stage_breakout",
        "title": "Stan Weinstein's Secrets for Profiting in Bull and Bear Markets",
        "authors": ["Stan Weinstein"],
        "published": "1988",
        "venue": "McGraw-Hill practitioner book",
        "primary_url": None,
        "url_status": "no_verified_publisher_html",
        "read_depth": READ_CITATION,
        "project_citations": [
            "docs/THREE_MINDS.md",
            "research/edge_preregistration.json purpose",
            "wiki/horizon-strategies.md weekly_swing",
        ],
        "mechanism": (
            "Project notes implement a Stage 2 analog: price above a rising "
            "30-week / 150-day average, with a market filter. The book itself "
            "was not reviewed in this pass."
        ),
        "limits": (
            "Citation-only. No publisher HTML abstract was verified. Local "
            "three-minds and Stage 2 books are rule translations, not a book "
            "replication, and the stored three-minds books failed their bar."
        ),
        "proposed_experiment": (
            "Keep Stage 2 rules frozen. Do not retune on the examined 2020-2026 "
            "window. Prospective paper remains the untouched path."
        ),
        "local_sleeve_ids": ["weekly_swing", "C_base", "weinstein_only"],
    },
    {
        "id": "minervini_trend_template",
        "category": "stage_breakout",
        "title": "Minervini trend template and volatility contraction (project citation)",
        "authors": ["Mark Minervini"],
        "published": None,
        "venue": "Practitioner method cited by project research notes",
        "primary_url": None,
        "url_status": "no_verified_primary_url",
        "read_depth": READ_CITATION,
        "project_citations": [
            "docs/THREE_MINDS.md",
            "agent_mode_prompt.md stage_analysis",
        ],
        "mechanism": (
            "Project notes encode an eight-point trend template plus a VCP-style "
            "range contraction. The underlying practitioner texts were not "
            "reviewed in this pass."
        ),
        "limits": (
            "Citation-only. The stored minervini_only holdout book lost money "
            "after costs. weekly_vcp in the scan catalog is volume dryness, not "
            "Minervini range contraction."
        ),
        "proposed_experiment": (
            "Do not relabel weekly volume dryness as Minervini VCP. Keep the "
            "failed three-minds comparison books as failed baselines."
        ),
        "local_sleeve_ids": ["minervini_only", "vcp_pre_breakout"],
    },
    {
        "id": "oneil_canslim",
        "category": "stage_breakout",
        "title": "O'Neil CAN SLIM earnings and breakout rules (project citation)",
        "authors": ["William J. O'Neil"],
        "published": None,
        "venue": "Practitioner method cited by project research notes",
        "primary_url": None,
        "url_status": "no_verified_primary_url",
        "read_depth": READ_CITATION,
        "project_citations": [
            "docs/THREE_MINDS.md",
            "docs/INVENTED_EDGE_SWARM.md eps_beat_pullback",
        ],
        "mechanism": (
            "Project notes use quarterly EPS growth, annual EPS growth, relative "
            "strength, and a base breakout as O'Neil-style rules. Institutional "
            "sponsorship was declared unavailable."
        ),
        "limits": (
            "Citation-only. Actual EPS growth is not a consensus surprise. Cycle-4 "
            "forbids substituting growth for surprise. Stored oneil_only and "
            "eps_beat_pullback books failed their bars."
        ),
        "proposed_experiment": (
            "E1/M1 remain the planned surprise tests. They stay UNMEASURED until "
            "pre-event consensus vintages and announcement clocks exist."
        ),
        "local_sleeve_ids": ["oneil_only", "eps_beat_pullback", "B1_eps_accel"],
    },
)


def default_skill_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def research_foundations_contract() -> dict[str, Any]:
    """Frozen integration contract for the next root wave."""
    return {
        "schema_id": SCHEMA_ID,
        "engine": ENGINE_ID,
        "assembler": "core.research_foundations.assemble_research_foundations",
        "filter": "core.research_foundations.filter_research_foundations",
        "default_audience": AUDIENCE_TENANT,
        "operator_requires_skill_dir": True,
        "allowlisted_source_ids": sorted(ALLOWED_SOURCE_IDS),
        "allowlisted_relpaths": sorted(ALLOWED_RELPATHS),
        "read_depths": list(ALLOWED_READ_DEPTHS),
        "categories": list(CATEGORIES),
        "ui_module": "webapp/static/modules/researchFoundations.js",
        "ui_css": "webapp/static/researchFoundations.css",
        "suggested_host_id": "researchFoundationsBody",
        "suggested_section_id": "researchFoundationsSection",
        "promotion": False,
        "places_order": False,
        "tenant_fail_closed": True,
        "arbitrary_path_forbidden": True,
    }


def assemble_research_foundations(
    *,
    skill_dir: Path | str | None = None,
    audience: str = AUDIENCE_TENANT,
    fixtures: Mapping[str, Any] | None = None,
    query: str | None = None,
    category: str | None = None,
    read_depth: str | None = None,
) -> dict[str, Any]:
    """Assemble the evidence-library payload.

    ``audience`` defaults to tenant and fail-closes without reading disk.
    Operator mode reads only allowlisted relative paths under ``skill_dir``.
    ``fixtures`` replaces disk reads and is the test path.
    """
    audience_key = str(audience or AUDIENCE_TENANT).strip().lower()
    if audience_key not in ALLOWED_AUDIENCES:
        return _closed_payload(
            status=STATUS_INVALID,
            reason="invalid_audience",
            audience=audience_key,
        )
    if fixtures is None and audience_key != AUDIENCE_OPERATOR:
        return _closed_payload(
            status=STATUS_UNAVAILABLE,
            reason="tenant_scope_required",
            audience=AUDIENCE_TENANT,
        )

    loaded = _load_sources(skill_dir=skill_dir, fixtures=fixtures, audience=audience_key)
    payload = _build_payload(loaded, audience=audience_key, fixtures_used=fixtures is not None)
    return filter_research_foundations(
        payload,
        query=query,
        category=category,
        read_depth=read_depth,
    )


def filter_research_foundations(
    payload: Mapping[str, Any],
    *,
    query: str | None = None,
    category: str | None = None,
    read_depth: str | None = None,
) -> dict[str, Any]:
    """Return a copy of ``payload`` with sources filtered. Counts stay unfiltered."""
    out = dict(payload)
    sources = [dict(row) for row in _mapping_rows(payload.get("sources"))]
    q = str(query or "").strip().lower()
    cat = str(category or "").strip()
    depth = str(read_depth or "").strip()
    filtered: list[dict[str, Any]] = []
    for row in sources:
        if cat and cat != "all" and str(row.get("category") or "") != cat:
            continue
        if depth and depth != "all" and str(row.get("read_depth") or "") != depth:
            continue
        if q and q not in _source_haystack(row):
            continue
        filtered.append(row)
    out["sources"] = filtered
    out["filter"] = {
        "query": q or None,
        "category": cat or None,
        "read_depth": depth or None,
        "matched_sources": len(filtered),
        "unfiltered_sources": _count_or_none(payload.get("counts"), "annotated_sources"),
    }
    return out


def _closed_payload(*, status: str, reason: str, audience: str) -> dict[str, Any]:
    return {
        "schema_id": SCHEMA_ID,
        "engine": ENGINE_ID,
        "status": status,
        "reason": reason,
        "audience": audience,
        "authorized": False,
        "promotion": False,
        "places_order": False,
        "plugin_live": None,
        "counts": _unknown_counts(),
        "categories": list(CATEGORIES),
        "sources": [],
        "hypotheses": [],
        "planned_experiments": [],
        "examined_runs": [],
        "baseline_runs": [],
        "failed_tests": [],
        "data_blockers": [],
        "falsification": [],
        "unmeasured": [],
        "quarantined_alpha_audit": None,
        "evidence_ledger": None,
        "source_status": {},
        "caveats": list(STANDING_CAVEATS),
        "filter": {
            "query": None,
            "category": None,
            "read_depth": None,
            "matched_sources": 0,
            "unfiltered_sources": None,
        },
    }


def _unknown_counts() -> dict[str, Any]:
    return {
        "annotated_sources": None,
        "planned_experiments": None,
        "baseline_runs": None,
        "baseline_failures": None,
        "falsification_conditions": None,
        "evidence_snapshots": None,
        "evidence_events": None,
    }


def _load_sources(
    *,
    skill_dir: Path | str | None,
    fixtures: Mapping[str, Any] | None,
    audience: str,
) -> dict[str, dict[str, Any]]:
    loaded: dict[str, dict[str, Any]] = {}
    if fixtures is not None:
        if not isinstance(fixtures, Mapping):
            return {
                "_error": {
                    "status": STATUS_INVALID,
                    "reason": "fixtures_must_be_mapping",
                }
            }
        unknown = [key for key in fixtures if key not in ALLOWED_SOURCE_IDS]
        if unknown:
            LOG.warning("Rejected non-allowlisted fixture keys: %s", ",".join(sorted(unknown)))
        for source_id, spec in ALLOWLISTED_SOURCES.items():
            if source_id not in fixtures:
                loaded[source_id] = {
                    "status": STATUS_UNKNOWN,
                    "reason": "fixture_missing",
                    "relpath": spec["relpath"],
                    "data": None,
                }
                continue
            loaded[source_id] = _coerce_fixture(source_id, spec, fixtures[source_id])
        return loaded

    if audience != AUDIENCE_OPERATOR:
        return loaded
    if skill_dir is None:
        return {
            "_error": {
                "status": STATUS_UNAVAILABLE,
                "reason": "operator_skill_dir_required",
            }
        }
    root = Path(skill_dir).resolve()
    for source_id, spec in ALLOWLISTED_SOURCES.items():
        loaded[source_id] = _read_allowlisted(root, source_id, spec)
    return loaded


def _coerce_fixture(source_id: str, spec: Mapping[str, str], raw: Any) -> dict[str, Any]:
    relpath = spec["relpath"]
    if raw is None:
        return {"status": STATUS_UNKNOWN, "reason": "fixture_null", "relpath": relpath, "data": None}
    if spec["kind"] == KIND_JSON:
        if isinstance(raw, (dict, list)):
            return {"status": STATUS_OK, "reason": None, "relpath": relpath, "data": raw}
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                return {
                    "status": STATUS_INVALID,
                    "reason": "fixture_json_invalid",
                    "relpath": relpath,
                    "data": None,
                }
            return {"status": STATUS_OK, "reason": None, "relpath": relpath, "data": parsed}
        return {
            "status": STATUS_INVALID,
            "reason": "fixture_type_invalid",
            "relpath": relpath,
            "data": None,
        }
    if isinstance(raw, str):
        return {"status": STATUS_OK, "reason": None, "relpath": relpath, "data": raw}
    return {
        "status": STATUS_INVALID,
        "reason": "fixture_type_invalid",
        "relpath": relpath,
        "data": None,
    }


def _read_allowlisted(root: Path, source_id: str, spec: Mapping[str, str]) -> dict[str, Any]:
    relpath = spec["relpath"]
    if relpath not in ALLOWED_RELPATHS or source_id not in ALLOWED_SOURCE_IDS:
        return {
            "status": STATUS_INVALID,
            "reason": "path_not_allowlisted",
            "relpath": relpath,
            "data": None,
        }
    candidate = (root / relpath).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        LOG.warning("Allowlisted path escaped skill dir: %s", source_id)
        return {
            "status": STATUS_INVALID,
            "reason": "path_escape",
            "relpath": relpath,
            "data": None,
        }
    if not candidate.is_file():
        return {
            "status": STATUS_UNKNOWN,
            "reason": "source_missing",
            "relpath": relpath,
            "data": None,
        }
    try:
        text = candidate.read_text(encoding="utf-8")
    except OSError as exc:
        LOG.warning("Failed reading allowlisted source %s: %s", source_id, exc)
        return {
            "status": STATUS_UNKNOWN,
            "reason": "source_unreadable",
            "relpath": relpath,
            "data": None,
        }
    if spec["kind"] == KIND_TEXT:
        return {"status": STATUS_OK, "reason": None, "relpath": relpath, "data": text}
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return {
            "status": STATUS_INVALID,
            "reason": "json_invalid",
            "relpath": relpath,
            "data": None,
        }
    return {"status": STATUS_OK, "reason": None, "relpath": relpath, "data": parsed}


def _build_payload(
    loaded: Mapping[str, Any],
    *,
    audience: str,
    fixtures_used: bool,
) -> dict[str, Any]:
    if "_error" in loaded:
        err = loaded["_error"]
        return _closed_payload(
            status=str(err.get("status") or STATUS_UNAVAILABLE),
            reason=str(err.get("reason") or "unavailable"),
            audience=audience,
        )

    source_status = {
        source_id: {
            "status": row.get("status"),
            "reason": row.get("reason"),
            "relpath": row.get("relpath"),
        }
        for source_id, row in loaded.items()
        if isinstance(row, Mapping)
    }
    missing = [source_id for source_id, row in source_status.items() if row.get("status") != STATUS_OK]

    sources = [_public_card(card, loaded) for card in SOURCE_CARDS]
    hypotheses = _hypotheses_from_ledger(loaded)
    planned = _planned_experiments(loaded)
    baseline_runs = _baseline_runs(loaded)
    failed_tests = [row for row in baseline_runs if row.get("failed") is True]
    examined_runs = _examined_runs(loaded, hypotheses)
    blockers = _data_blockers(loaded)
    falsification = _falsification(loaded)
    unmeasured = _unmeasured(loaded, planned, hypotheses)
    ledger_quote = _ledger_quote(loaded)
    evidence = _evidence_ledger_summary(loaded)
    audit = _quarantined_alpha_audit(loaded)

    counts = {
        "annotated_sources": len(SOURCE_CARDS),
        "planned_experiments": _len_or_unknown(planned, loaded, "cycle4_preregistration"),
        "baseline_runs": None if not baseline_runs and _runs_unknown(loaded) else len(baseline_runs),
        "baseline_failures": None if not baseline_runs and _runs_unknown(loaded) else len(failed_tests),
        "falsification_conditions": _len_or_unknown(falsification, loaded, "dossier", "cycle4_preregistration"),
        "evidence_snapshots": evidence.get("snapshot_count") if evidence else None,
        "evidence_events": evidence.get("event_count") if evidence else None,
    }
    if loaded.get("evidence_ledger", {}).get("status") != STATUS_OK:
        counts["evidence_snapshots"] = None
        counts["evidence_events"] = None

    status = STATUS_OK if not missing else STATUS_PARTIAL
    if all(row.get("status") != STATUS_OK for row in source_status.values()):
        status = STATUS_UNKNOWN

    payload = {
        "schema_id": SCHEMA_ID,
        "engine": ENGINE_ID,
        "status": status,
        "reason": None if status == STATUS_OK else "partial_sources",
        "audience": audience,
        "authorized": True,
        "fixtures_used": fixtures_used,
        "promotion": False,
        "places_order": False,
        "plugin_live": ledger_quote.get("plugin_live"),
        "promotion_floors": ledger_quote.get("promotion_floors"),
        "phase1_control_legacy": ledger_quote.get("phase1_control_legacy"),
        "counts": counts,
        "categories": list(CATEGORIES),
        "sources": sources,
        "hypotheses": hypotheses,
        "planned_experiments": planned,
        "examined_runs": examined_runs,
        "baseline_runs": baseline_runs,
        "failed_tests": failed_tests,
        "data_blockers": blockers,
        "falsification": falsification,
        "unmeasured": unmeasured,
        "quarantined_alpha_audit": audit,
        "evidence_ledger": evidence,
        "source_status": source_status,
        "caveats": list(STANDING_CAVEATS),
        "missing_sources": missing,
    }
    _assert_no_secrets(payload)
    return payload


def _public_card(card: Mapping[str, Any], loaded: Mapping[str, Any]) -> dict[str, Any]:
    url = card.get("primary_url")
    safe_url = url if isinstance(url, str) and SAFE_HTTPS_RE.match(url) else None
    local = _local_result_for_card(card, loaded)
    return {
        "id": card["id"],
        "category": card["category"],
        "title": card["title"],
        "authors": list(card.get("authors") or []),
        "published": card.get("published"),
        "venue": card.get("venue"),
        "primary_url": safe_url,
        "url_status": card.get("url_status"),
        "read_depth": card.get("read_depth"),
        "project_citations": list(card.get("project_citations") or []),
        "mechanism": card.get("mechanism"),
        "limits": card.get("limits"),
        "proposed_experiment": card.get("proposed_experiment"),
        "local_sleeve_ids": list(card.get("local_sleeve_ids") or []),
        "local_result": local,
        "promotion": False,
    }


def _local_result_for_card(card: Mapping[str, Any], loaded: Mapping[str, Any]) -> dict[str, Any]:
    sleeves = set(card.get("local_sleeve_ids") or [])
    invented = _ok_data(loaded, "invented_edge")
    three = _ok_data(loaded, "three_minds")
    ledger = _ok_data(loaded, "experiment_ledger")
    matches: list[dict[str, Any]] = []
    if isinstance(invented, Mapping):
        books = invented.get("books")
        if isinstance(books, Mapping):
            for book_id, book in books.items():
                if book_id in sleeves and isinstance(book, Mapping):
                    matches.append(_invented_book_row(str(book_id), book))
    if isinstance(three, Mapping):
        variants = three.get("variants")
        if isinstance(variants, Mapping):
            for book_id, book in variants.items():
                if book_id in sleeves and isinstance(book, Mapping):
                    matches.extend(_three_minds_rows(str(book_id), book))
    if isinstance(ledger, Mapping):
        for row in _mapping_rows(ledger.get("hypotheses")):
            hid = str(row.get("id") or "")
            if hid in sleeves:
                matches.append(_hypothesis_row(row))
    if not matches:
        return {
            "status": STATUS_UNMEASURED,
            "reason": "no_stored_local_score_for_this_source",
            "pf": None,
            "cost_note": None,
            "benchmark": None,
        }
    failed = any(item.get("failed") is True for item in matches)
    return {
        "status": "failed_local_bar" if failed else "measured_local",
        "reason": None,
        "runs": matches,
        "pf": None,
        "cost_note": "Local costs stay on each run row when stored.",
        "benchmark": "See run rows. Literature returns are not local PF.",
    }


def _hypotheses_from_ledger(loaded: Mapping[str, Any]) -> list[dict[str, Any]]:
    ledger = _ok_data(loaded, "experiment_ledger")
    if not isinstance(ledger, Mapping):
        return []
    rows = []
    for row in _mapping_rows(ledger.get("hypotheses")):
        rows.append(_hypothesis_row(row))
    return rows


def _hypothesis_row(row: Mapping[str, Any]) -> dict[str, Any]:
    effect: Any = row.get("effect_size") if isinstance(row.get("effect_size"), Mapping) else {}
    sample: Any = row.get("sample_coverage") if isinstance(row.get("sample_coverage"), Mapping) else {}
    uncertainty: Any = row.get("uncertainty") if isinstance(row.get("uncertainty"), Mapping) else {}
    result = str(row.get("result") or "")
    failed = result in {"rejected", "development_survivor_examined_fail"}
    return {
        "id": row.get("id"),
        "family": row.get("family"),
        "kind": "examined_hypothesis",
        "economic_rationale": row.get("economic_rationale"),
        "result": row.get("result"),
        "failed": failed,
        "development_n": _finite_or_none(sample.get("development_n")),
        "examined_n": _finite_or_none(sample.get("examined_n")),
        "development_mean_excess_spy": _finite_or_none(effect.get("development_mean_excess_spy")),
        "examined_mean_excess_spy": _finite_or_none(effect.get("examined_mean_excess_spy")),
        "development_ci95": _ci_or_none(uncertainty.get("development_ci95")),
        "holm": uncertainty.get("holm") if isinstance(uncertainty.get("holm"), bool) else None,
        "cost_bps_per_side": 15.0,
        "benchmark": "SPY open-to-close over the same fill-to-exit window",
        "window_note": "2020-2026 is examined evidence, not a holdout.",
        "rejection_reason": row.get("rejection_reason"),
        "limitations": list(row.get("limitations") or []) if isinstance(row.get("limitations"), list) else [],
        "promotion": False,
    }


def _planned_experiments(loaded: Mapping[str, Any]) -> list[dict[str, Any]]:
    prereg = _ok_data(loaded, "cycle4_preregistration")
    if not isinstance(prereg, Mapping):
        return []
    hypotheses = prereg.get("hypotheses")
    if not isinstance(hypotheses, Mapping):
        return []
    falsify: Any = prereg.get("falsification") if isinstance(prereg.get("falsification"), Mapping) else {}
    rows = []
    for hid, spec in hypotheses.items():
        if not isinstance(spec, Mapping):
            continue
        family = str(spec.get("family") or "")
        rows.append(
            {
                "id": hid,
                "family": family or None,
                "kind": "planned_experiment",
                "mechanism": spec.get("mechanism"),
                "definition": spec.get("definition"),
                "historical_status": spec.get("historical_status_at_lock") or STATUS_UNMEASURED,
                "historical_status_reason": spec.get("historical_status_reason"),
                "required_fields": list(spec.get("required_fields") or [])
                if isinstance(spec.get("required_fields"), list)
                else [],
                "forbidden_substitutes": list(spec.get("forbidden_substitutes") or [])
                if isinstance(spec.get("forbidden_substitutes"), list)
                else [],
                "falsification": falsify.get(family) or falsify.get(str(hid).split("_")[0]),
                "measured_pf": None,
                "promotion": False,
            }
        )
    return rows


def _baseline_runs(loaded: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    rows.extend(_phase1_runs(loaded))
    rows.extend(_three_minds_all(loaded))
    rows.extend(_invented_all(loaded))
    rows.extend(_two_by_two_runs(loaded))
    rows.extend(_signal_ledger_books(loaded))
    return rows


def _phase1_runs(loaded: Mapping[str, Any]) -> list[dict[str, Any]]:
    gate = _ok_data(loaded, "phase1_gate")
    if not isinstance(gate, Mapping):
        return []
    rows: list[dict[str, Any]] = []
    ranking = {str(item.get("config_id")): item for item in _mapping_rows(gate.get("ranking"))}
    unranked = {str(item.get("config_id")): item for item in _mapping_rows(gate.get("unranked_insufficient_sample"))}
    for config_id in list(gate.get("completed") or []):
        item = ranking.get(str(config_id)) or unranked.get(str(config_id)) or {}
        sample_status = item.get("sample_status")
        pf = _finite_or_none(item.get("pf_mean_treatment"))
        worst = _finite_or_none(item.get("worst_era_pf_treatment"))
        insufficient = sample_status == "insufficient_sample"
        failed = True
        if str(config_id) == "control_legacy" and pf is not None:
            failed = not (pf >= 1.20 and worst is not None and worst >= 1.00)
        elif pf is not None and worst is not None:
            failed = not (pf >= 1.20 and worst >= 1.00)
        rows.append(
            {
                "id": f"phase1:{config_id}",
                "family": "phase1_signal_gate",
                "kind": "baseline_run",
                "window": "multi_era",
                "sample_status": sample_status,
                "n": None,
                "pf": None if insufficient else pf,
                "worst_era_pf": None if insufficient else worst,
                "pf_placeholder_ignored": item.get("placeholder_pf_mean_treatment") if insufficient else None,
                "failed": True if insufficient else failed,
                "fail_reason": "insufficient_sample_empty_book"
                if insufficient
                else ("below_promotion_floors" if failed else None),
                "cost_note": "Phase-1 multi-era artifacts; floors PF mean 1.20 / worst era 1.00.",
                "benchmark": "era profit factor, not a literature portfolio",
                "promotion": False,
            }
        )
    for item in _mapping_rows(gate.get("failed")):
        rows.append(
            {
                "id": f"phase1:{item.get('config_id')}",
                "family": "phase1_signal_gate",
                "kind": "baseline_run",
                "window": "multi_era",
                "sample_status": "failed_process",
                "n": None,
                "pf": None,
                "worst_era_pf": None,
                "failed": True,
                "fail_reason": f"process_rc_{item.get('rc')}",
                "cost_note": None,
                "benchmark": None,
                "promotion": False,
            }
        )
    return rows


def _three_minds_all(loaded: Mapping[str, Any]) -> list[dict[str, Any]]:
    data = _ok_data(loaded, "three_minds")
    if not isinstance(data, Mapping):
        return []
    variants = data.get("variants")
    if not isinstance(variants, Mapping):
        return []
    rows: list[dict[str, Any]] = []
    for book_id, book in variants.items():
        if isinstance(book, Mapping):
            rows.extend(_three_minds_rows(str(book_id), book))
    return rows


def _three_minds_rows(book_id: str, book: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for window in ("development", "holdout"):
        block = book.get(window)
        if not isinstance(block, Mapping):
            continue
        passed = block.get("numeric_pass")
        rows.append(
            {
                "id": f"three_minds:{book_id}:{window}",
                "family": "three_minds",
                "kind": "baseline_run",
                "window": window,
                "n": _finite_or_none(block.get("n_closed")),
                "pf": _finite_or_none(block.get("profit_factor")),
                "expectancy_r": _finite_or_none(block.get("expectancy_r")),
                "stress_2x_profit_factor": _finite_or_none(block.get("stress_2x_profit_factor")),
                "failed": passed is not True,
                "fail_reason": None
                if passed is True
                else ",".join(str(x) for x in (block.get("numeric_fail_reasons") or [])) or "numeric_pass_false",
                "cost_note": "15 bps per side; stress 30 bps.",
                "benchmark": "R-multiple book versus locked pass bar, not SPY PF floors.",
                "holdout_note": "three_minds labeled 2020+ as holdout at run time; later notes treat overlapping history as examined.",
                "promotion": False,
            }
        )
    return rows


def _invented_all(loaded: Mapping[str, Any]) -> list[dict[str, Any]]:
    data = _ok_data(loaded, "invented_edge")
    if not isinstance(data, Mapping):
        return []
    books = data.get("books")
    if not isinstance(books, Mapping):
        return []
    rows = []
    for book_id, book in books.items():
        if isinstance(book, Mapping):
            rows.append(_invented_book_row(str(book_id), book))
    return rows


def _invented_book_row(book_id: str, book: Mapping[str, Any]) -> dict[str, Any]:
    dev: Any = book.get("development") if isinstance(book.get("development"), Mapping) else {}
    passed = dev.get("numeric_pass")
    return {
        "id": f"invented_edge:{book_id}:development",
        "family": "invented_edge",
        "kind": "baseline_run",
        "window": "development",
        "n": _finite_or_none(dev.get("n_closed")),
        "pf": _finite_or_none(dev.get("profit_factor")),
        "expectancy_r": _finite_or_none(dev.get("expectancy_r")),
        "stress_2x_profit_factor": _finite_or_none(dev.get("stress_2x_profit_factor")),
        "failed": passed is not True,
        "fail_reason": None
        if passed is True
        else ",".join(str(x) for x in (dev.get("fail_reasons") or [])) or "numeric_pass_false",
        "cost_note": "15 bps per side; stress 30 bps.",
        "benchmark": "development pass bar; holdout 2020+ was not scored.",
        "promotion": False,
    }


def _two_by_two_runs(loaded: Mapping[str, Any]) -> list[dict[str, Any]]:
    data = _ok_data(loaded, "experiments_v2_analysis")
    if not isinstance(data, Mapping):
        return []
    cells = data.get("cells")
    if not isinstance(cells, Mapping):
        return []
    rows = []
    for cell_id, cell in cells.items():
        if not isinstance(cell, Mapping):
            continue
        agg: Any = cell.get("aggregate") if isinstance(cell.get("aggregate"), Mapping) else {}
        pooled: Any = agg.get("pooled") if isinstance(agg.get("pooled"), Mapping) else {}
        clears = agg.get("clears_numeric_floors")
        rows.append(
            {
                "id": f"operator_2x2:{cell_id}",
                "family": "operator_2x2",
                "kind": "baseline_run",
                "window": "2015_2026_sample",
                "n": _finite_or_none(pooled.get("trades")),
                "pf": _finite_or_none(agg.get("pf_mean")),
                "worst_era_pf": _finite_or_none(agg.get("worst_era_pf")),
                "pooled_pf": _finite_or_none(pooled.get("profit_factor")),
                "avg_cost_pct": _finite_or_none(agg.get("avg_cost_pct")),
                "failed": clears is not True,
                "fail_reason": None if clears is True else "does_not_clear_numeric_floors",
                "cost_note": "Stored avg_cost_pct from the 2x2 aggregate.",
                "benchmark": "Promotion floors PF mean 1.20 / worst-era PF 1.00. Not promotion evidence.",
                "promotion": False,
            }
        )
    return rows


def _signal_ledger_books(loaded: Mapping[str, Any]) -> list[dict[str, Any]]:
    data = _ok_data(loaded, "signal_edge_ledger")
    if not isinstance(data, Mapping):
        return []
    rows = []
    for book in _mapping_rows(data.get("books")):
        role = str(book.get("role") or "book")
        clears = book.get("clears_floors")
        promote = book.get("promote")
        failed = clears is False or promote is False
        rows.append(
            {
                "id": f"signal_edge_ledger:{role}",
                "family": "signal_edge_ledger",
                "kind": "baseline_run",
                "window": "quoted_historical",
                "n": _finite_or_none(book.get("n_trades")),
                "pf": _finite_or_none(book.get("pf_mean")),
                "worst_era_pf": _finite_or_none(book.get("worst_era_pf")),
                "failed": failed,
                "fail_reason": None if not failed else str(book.get("verdict") or "not_promoted"),
                "cost_note": book.get("note"),
                "benchmark": "Quoted from signal_edge_ledger.json; not recomputed here.",
                "promotion": False,
            }
        )
    capped = data.get("capped_replay")
    if isinstance(capped, Mapping):
        rows.append(
            {
                "id": "signal_edge_ledger:capped_replay",
                "family": "signal_edge_ledger",
                "kind": "baseline_run",
                "window": "quoted_historical",
                "n": _finite_or_none(capped.get("n_trades")),
                "pf": _finite_or_none(capped.get("pf_mean")),
                "worst_era_pf": _finite_or_none(capped.get("worst_era_pf")),
                "failed": False,
                "fail_reason": None,
                "cost_note": "Signed capped replay quoted from the ledger. Plugin LIVE remains regime_v2_only.",
                "benchmark": "Floors 1.20 / 1.00. Quote only; this library does not promote.",
                "promotion": False,
            }
        )
    return rows


def _examined_runs(loaded: Mapping[str, Any], hypotheses: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    ledger = _ok_data(loaded, "experiment_ledger")
    if isinstance(ledger, Mapping):
        rows.append(
            {
                "id": "edge_discovery_cycle2",
                "kind": "examined_run",
                "verdict": ledger.get("verdict"),
                "promotion": False,
                "generated_at": ledger.get("generated_at"),
                "hypothesis_count": len(hypotheses) if hypotheses else None,
                "cost_bps_per_side": 15.0,
                "benchmark": "65-session excess versus SPY",
                "window_note": "Development 2015-2019; 2020-2026 examined, not holdout.",
            }
        )
    cycle4 = _ok_data(loaded, "cycle4_ledger")
    if isinstance(cycle4, Mapping):
        rows.append(
            {
                "id": "edge_discovery_cycle4",
                "kind": "examined_run",
                "verdict": cycle4.get("verdict"),
                "promotion": False,
                "generated_at": cycle4.get("generated_at"),
                "label": "diagnostic_not_qualification",
                "window_note": cycle4.get("holdout"),
            }
        )
    return rows


def _data_blockers(loaded: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    prereg = _ok_data(loaded, "preregistration")
    if isinstance(prereg, Mapping):
        for item in prereg.get("missing_data_blockers") or []:
            rows.append({"id": str(item), "source": "preregistration", "status": "blocked"})
        hyps = prereg.get("hypotheses")
        if isinstance(hyps, Mapping):
            for hid, text in hyps.items():
                if isinstance(text, str) and text.startswith("BLOCKED"):
                    rows.append({"id": hid, "source": "preregistration", "status": "blocked", "reason": text})
    cycle4 = _ok_data(loaded, "cycle4_preregistration")
    if isinstance(cycle4, Mapping):
        for item in cycle4.get("missing_data_blockers") or []:
            rows.append({"id": str(item), "source": "cycle4_preregistration", "status": "blocked"})
    readiness = _ok_data(loaded, "data_readiness")
    if isinstance(readiness, Mapping):
        fields = readiness.get("required_fields")
        if isinstance(fields, Mapping):
            for field_id, spec in fields.items():
                if not isinstance(spec, Mapping):
                    continue
                rows.append(
                    {
                        "id": str(field_id),
                        "source": "data_readiness",
                        "status": spec.get("status") or spec.get("historical"),
                        "reason": spec.get("reason"),
                    }
                )
        if readiness.get("genuine_surprise_observable") is False:
            rows.append(
                {
                    "id": "genuine_surprise_observable",
                    "source": "data_readiness",
                    "status": readiness.get("genuine_surprise_status") or STATUS_UNMEASURED,
                    "reason": "Genuine surprise is not observable on stored historical caches.",
                }
            )
    cycle4_ledger = _ok_data(loaded, "cycle4_ledger")
    if isinstance(cycle4_ledger, Mapping):
        phase2 = cycle4_ledger.get("phase2")
        if isinstance(phase2, Mapping):
            rows.append(
                {
                    "id": "partial_pit_spell_filtered",
                    "source": "cycle4_ledger",
                    "status": phase2.get("classification"),
                    "reason": "Blank starts, missing bars, and GICS/SIC mix keep this from a PIT qualification study.",
                    "blank_start_rows": _finite_or_none(phase2.get("blank_start_rows")),
                    "missing_bars_ended_only": _finite_or_none(phase2.get("missing_bars_ended_only")),
                }
            )
    return rows


def _falsification(loaded: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    dossier = _ok_data(loaded, "dossier")
    if isinstance(dossier, Mapping):
        for item in dossier.get("invalidation") or []:
            rows.append(
                {
                    "id": f"cycle2:{item}",
                    "source": "dossier",
                    "condition": str(item),
                }
            )
        rows.append(
            {
                "id": "cycle2:examined_window_rule",
                "source": "preregistration",
                "condition": (
                    "A development survivor remains a candidate only if examined-window "
                    "mean net excess vs SPY is also > 0. Examined results cannot promote."
                ),
            }
        )
    cycle4 = _ok_data(loaded, "cycle4_preregistration")
    if isinstance(cycle4, Mapping):
        falsify = cycle4.get("falsification")
        if isinstance(falsify, Mapping):
            for key, text in falsify.items():
                if key in {"negative_controls_must_fail", "unmeasured_is_not_a_pass"}:
                    rows.append(
                        {
                            "id": f"cycle4:{key}",
                            "source": "cycle4_preregistration",
                            "condition": text if isinstance(text, str) else json.dumps(text, sort_keys=True),
                        }
                    )
                    continue
                rows.append(
                    {
                        "id": f"cycle4:{key}",
                        "source": "cycle4_preregistration",
                        "condition": str(text),
                    }
                )
    return rows


def _unmeasured(
    loaded: Mapping[str, Any],
    planned: Sequence[Mapping[str, Any]],
    hypotheses: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for item in planned:
        status = str(item.get("historical_status") or "")
        if status == STATUS_UNMEASURED or status.startswith("UNMEASURED"):
            rows.append(
                {
                    "id": item.get("id"),
                    "kind": "planned_experiment",
                    "status": STATUS_UNMEASURED,
                    "reason": item.get("historical_status_reason") or "Locked UNMEASURED at cycle-4 preregistration.",
                }
            )
    ledger = _ok_data(loaded, "experiment_ledger")
    if isinstance(ledger, Mapping):
        coverage = ledger.get("coverage")
        if isinstance(coverage, Mapping):
            funds = coverage.get("fundamentals")
            if isinstance(funds, Mapping):
                b3 = funds.get("B3_margin")
                if isinstance(b3, Mapping) and _finite_or_none(b3.get("missing")) not in (None, 0):
                    rows.append(
                        {
                            "id": "B3_margin_missing_rows",
                            "kind": "coverage_gap",
                            "status": STATUS_UNMEASURED,
                            "missing": _finite_or_none(b3.get("missing")),
                            "measured": _finite_or_none(b3.get("measured")),
                        }
                    )
    evidence = _evidence_ledger_summary(loaded)
    if evidence and evidence.get("event_count") == 0:
        rows.append(
            {
                "id": "prospective_e1_m1_events",
                "kind": "prospective",
                "status": STATUS_UNMEASURED,
                "reason": "Evidence ledger stores consensus snapshots and zero announced events.",
                "event_count": 0,
            }
        )
    gate = _ok_data(loaded, "phase1_gate")
    if isinstance(gate, Mapping):
        for item in _mapping_rows(gate.get("unranked_insufficient_sample")):
            rows.append(
                {
                    "id": f"phase1:{item.get('config_id')}",
                    "kind": "insufficient_sample",
                    "status": STATUS_UNMEASURED,
                    "reason": item.get("note") or "Empty-book placeholder PF is not a measurement.",
                }
            )
    _ = hypotheses
    return rows


def _ledger_quote(loaded: Mapping[str, Any]) -> dict[str, Any]:
    ledger = _ok_data(loaded, "signal_edge_ledger")
    gate = _ok_data(loaded, "phase1_gate")
    plugin_live = ledger.get("plugin_live") if isinstance(ledger, Mapping) else None
    floors = ledger.get("promotion_floors") if isinstance(ledger, Mapping) else None
    control = None
    if isinstance(gate, Mapping):
        for item in _mapping_rows(gate.get("ranking")):
            if item.get("config_id") == "control_legacy":
                control = {
                    "pf_mean": _finite_or_none(item.get("pf_mean_treatment")),
                    "worst_era_pf": _finite_or_none(item.get("worst_era_pf_treatment")),
                    "sample_status": item.get("sample_status"),
                }
                break
    return {
        "plugin_live": plugin_live,
        "promotion_floors": floors if isinstance(floors, Mapping) else None,
        "phase1_control_legacy": control,
    }


def _evidence_ledger_summary(loaded: Mapping[str, Any]) -> dict[str, Any] | None:
    data = _ok_data(loaded, "evidence_ledger")
    if not isinstance(data, Mapping):
        return None
    snapshots = data.get("consensus_snapshots")
    events = data.get("events")
    snapshot_count = len(snapshots) if isinstance(snapshots, list) else None
    event_count = len(events) if isinstance(events, list) else None
    stored_events = data.get("real_events_stored")
    return {
        "schema_id": data.get("schema_id"),
        "status": data.get("status"),
        "fixture": data.get("fixture") if isinstance(data.get("fixture"), bool) else None,
        "updated_at": data.get("updated_at"),
        "snapshot_count": snapshot_count,
        "event_count": event_count,
        "real_events_stored": _finite_or_none(stored_events) if not isinstance(stored_events, bool) else None,
        "paid_upgrade": data.get("paid_upgrade") if isinstance(data.get("paid_upgrade"), bool) else None,
        "note": (
            "Counts only. Snapshot rows, estimates, and tickers are omitted. "
            "Zero events is a stored count, not a return."
        ),
    }


def _quarantined_alpha_audit(loaded: Mapping[str, Any]) -> dict[str, Any] | None:
    audit = _ok_data(loaded, "cycle3_audit")
    dossier = _ok_data(loaded, "dossier")
    if not isinstance(audit, Mapping) and not isinstance(dossier, Mapping):
        return None
    development = None
    examined = None
    disappears = None
    if isinstance(audit, Mapping):
        # The stored audit nests C_dur_8_12 diagnostics; search conservatively.
        block = _find_cdur_block(audit)
        if isinstance(block, Mapping):
            development = block.get("development") if isinstance(block.get("development"), Mapping) else None
            examined = (
                block.get("examined_not_holdout") if isinstance(block.get("examined_not_holdout"), Mapping) else None
            )
            disappears = block.get("effect_disappears_when")
    matched = None
    top_share = None
    if isinstance(development, Mapping):
        peers = development.get("matched_peers")
        if isinstance(peers, Mapping):
            matched = _finite_or_none(peers.get("mean_minus_matched"))
        top_share = _finite_or_none(development.get("top_sector_share_of_excess_sum"))
    examined_mean = None
    if isinstance(examined, Mapping):
        examined_mean = _finite_or_none(examined.get("mean_excess_spy_15bps"))
    strongest = None
    verdict = None
    if isinstance(dossier, Mapping):
        strongest = dossier.get("strongest_candidate")
        verdict = dossier.get("verdict")
    return {
        "label": "quarantined_from_promotion",
        "kind": "diagnostic_not_confirmatory",
        "cycle2_verdict": verdict,
        "strongest_candidate": strongest,
        "candidate_quarantined": "C_dur_8_12",
        "development_matched_peer_excess": matched,
        "development_top_sector_share": top_share,
        "examined_mean_excess_spy_15bps": examined_mean,
        "effect_disappears_when": list(disappears) if isinstance(disappears, list) else None,
        "promotion": False,
        "note": (
            "Cycle-3 attacks on C_dur_8_12 were run after the development print. "
            "They are diagnostic. Examined-window failure keeps the name quarantined "
            "from candidate status."
        ),
    }


def _find_cdur_block(node: Any) -> Mapping[str, Any] | None:
    if isinstance(node, Mapping):
        if "effect_disappears_when" in node and ("development" in node or "examined_not_holdout" in node):
            return node
        for value in node.values():
            found = _find_cdur_block(value)
            if found is not None:
                return found
    elif isinstance(node, list):
        for item in node:
            found = _find_cdur_block(item)
            if found is not None:
                return found
    return None


def _ok_data(loaded: Mapping[str, Any], source_id: str) -> Any:
    row = loaded.get(source_id)
    if not isinstance(row, Mapping) or row.get("status") != STATUS_OK:
        return None
    return row.get("data")


def _runs_unknown(loaded: Mapping[str, Any]) -> bool:
    needed = (
        "phase1_gate",
        "three_minds",
        "invented_edge",
        "experiments_v2_analysis",
        "signal_edge_ledger",
    )
    return all(not isinstance(loaded.get(key), Mapping) or loaded[key].get("status") != STATUS_OK for key in needed)


def _len_or_unknown(rows: Sequence[Any], loaded: Mapping[str, Any], *source_ids: str) -> int | None:
    if any(
        isinstance(loaded.get(source_id), Mapping) and loaded[source_id].get("status") == STATUS_OK
        for source_id in source_ids
    ):
        return len(rows)
    return None


def _mapping_rows(value: Any) -> list[Mapping[str, Any]]:
    if not isinstance(value, list):
        return []
    return [row for row in value if isinstance(row, Mapping)]


def _finite_or_none(value: Any) -> float | int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            number = float(text)
        except ValueError:
            return None
        if not math.isfinite(number):
            return None
        if number.is_integer() and "." not in text and "e" not in text.lower():
            return int(number)
        return number
    return None


def _ci_or_none(value: Any) -> list[float] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    lo = _finite_or_none(value[0])
    hi = _finite_or_none(value[1])
    if lo is None or hi is None:
        return None
    return [float(lo), float(hi)]


def _count_or_none(counts: Any, key: str) -> int | None:
    if not isinstance(counts, Mapping):
        return None
    value = counts.get(key)
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    return None


def _source_haystack(row: Mapping[str, Any]) -> str:
    parts = [
        str(row.get("id") or ""),
        str(row.get("title") or ""),
        str(row.get("category") or ""),
        str(row.get("mechanism") or ""),
        str(row.get("limits") or ""),
        str(row.get("proposed_experiment") or ""),
        " ".join(str(a) for a in (row.get("authors") or [])),
        " ".join(str(a) for a in (row.get("local_sleeve_ids") or [])),
    ]
    return " ".join(parts).lower()


def _assert_no_secrets(payload: Any, path: str = "") -> None:
    if isinstance(payload, Mapping):
        for key, value in payload.items():
            key_text = str(key)
            if SECRET_KEY_RE.search(key_text):
                raise ValueError(f"secret-like key blocked at {path}.{key_text}")
            _assert_no_secrets(value, f"{path}.{key_text}")
    elif isinstance(payload, list):
        for index, item in enumerate(payload):
            _assert_no_secrets(item, f"{path}[{index}]")
    elif isinstance(payload, str):
        lowered = payload.lower()
        if "api_key=" in lowered or "bearer " in lowered:
            raise ValueError(f"secret-like value blocked at {path}")
