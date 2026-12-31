"""Wave V XSS sink contract: HTML interpolations must not use unescaped safeText."""

from __future__ import annotations

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "webapp" / "static"
SAFE_INTERP = re.compile(r"\$\{safeText\(")

# Remaining interpolations are later escaped, assigned to textContent, or kept
# as plain-text notes. They are not raw HTML sinks.
ALLOW_SUBSTRINGS = (
    "textContent",
    "message:",
    "logEvent",
    "setStatus(",
    "detail:",
    "buildScanBriefNoteText",
    "Grade ${safeText(grade.qual_letter)}",
    "safeText(sections.",
    "`- ${safeText(x)}`",
    "safeText(e.claim)",
    "Reference ETF ${safeText",
    "Member ${safeText",
    "filings.map((f)",
    "last override:",
    "safeText(side?.form",
    "Compare confidence:",
    "queue_position",
    "sum.total_trades",
    "row.from_label",
    "Data quality: ${safeText",
    "setBtMetaMessage",
    "container.textContent",
    "decisionStrategyLead",
    "Completed with fallback source:",
    "Risk dashboard ready",
    "parts.push(`${safeText(top.source)",
    "Tracking task ${safeText(taskId)",
    "safeText(strategy.dominant_strategy)",
    "Trades ${safeText(tt)}",
    "safeText(spec.start_date)",
    "data ${safeText(strategy.data_quality",
    "safeText(latestDecision.target",
    "safeText(movers.as_of",
    "safeText(row.ticker)} close ${safeText(row.close_date)}",
    "safeText(row.ticker)} ${safeText(prov.relpath)} sha256",
)


def test_html_templates_do_not_interpolate_unescaped_safe_text() -> None:
    leftovers: list[str] = []
    for path in STATIC.rglob("*.js"):
        if path.name in {"agentMonitor.js", "threeMindsPaper.js", "weeklyHoldings.js"}:
            continue
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not SAFE_INTERP.search(line):
                continue
            if any(token in line for token in ALLOW_SUBSTRINGS):
                continue
            leftovers.append(f"{path.relative_to(STATIC)}:{i}:{line.strip()}")
    assert leftovers == [], "unescaped safeText interpolations remain:\n" + "\n".join(leftovers)


def test_known_assigned_safe_text_html_sinks_are_escaped() -> None:
    checks = {
        STATIC / "panels" / "performance.js": [
            'htmlText(sg.message)',
            "<td>${label}</td><td>${value}</td>",
        ],
        STATIC / "panels" / "profile.js": [
            "Profile: ${htmlText(profile)}",
            "Mode: ${htmlText(mode)}",
        ],
        STATIC / "panels" / "sec.js": [
            "htmlText(band.toUpperCase())",
            "htmlText(humanizeAnalysisMode(safeText(data.mode || compare.mode || \"N/A\")))",
        ],
        STATIC / "panels" / "cockpit.js": [
            "map((s) => htmlText(s))",
            'title="${htmlText((d.new_tickers || []).join(\', \'))}"',
        ],
        STATIC / "panels" / "portfolioRisk.js": [
            "const sym = htmlText(String(p.symbol || \"\").toUpperCase());",
            "(dq.missing_tickers || []).map(htmlText).join",
        ],
        STATIC / "panels" / "osTools.js": [
            "safeHttpUrl(data.reauth_url)",
        ],
        STATIC / "panels" / "report.js": [
            'href="${escapeHtml(safe)}"',
        ],
        STATIC / "app.js": [
            "safeHttpUrl(out.data?.url || \"\")",
            "safeHttpUrl(href)",
            "safeHttpUrl(publicCfg?.implementation_guide_url || \"\")",
        ],
        STATIC / "panels" / "scanTable.js": [
            "${htmlText(emptyTitle)}",
            "${htmlText(emptySub)}",
        ],
        STATIC / "panels" / "tabAgents.js": [
            "n=${escapeHtml(row.n ?? \"—\")}",
        ],
        STATIC / "modules" / "researchRelationshipStudy.js": [
            "${html(freshnessLine(leftSeries, benchmarkDate))}",
            "${html(freshnessLine(rightSeries, benchmarkDate))}",
            "${html(freshness)}",
            "${html(sources)}",
        ],
        STATIC / "modules" / "priorityFeed.js": [
            "const href = safeHttpUrl(item.href);",
        ],
        STATIC / "panels" / "cockpit.js": [
            "policy eval <b>${htmlText(pe.evaluated || 0)}</b>",
        ],
        STATIC / "panels" / "scanDiagnostics.js": [
            "${escapeHtml(b.value)}",
        ],
        STATIC / "panels" / "onboarding.js": [
            "const safe = safeHttpUrl(fromPortal);",
        ],
        STATIC / "panels" / "positionIntel.js": [
            "htmlText(dteLabel(r.dte))",
        ],
        STATIC / "panels" / "shadowScoreboard.js": [
            "safeNum(data.execution_window_days, 0)",
            "safeNum(data.execution_days_present, 0)",
        ],
        STATIC / "panels" / "threeMindsPaper.js": [
            'escapeHtml(data.n_closed ?? "—")',
            'escapeHtml(data.signals ?? "—")',
        ],
    }
    for path, needles in checks.items():
        text = path.read_text(encoding="utf-8")
        for needle in needles:
            assert needle in text, f"{path.name} missing escaped sink {needle}"
    perf = (STATIC / "panels" / "performance.js").read_text(encoding="utf-8")
    assert 'safeText(sg.message)' not in perf
    assert "<td>${label}</td><td>${value}</td>" in perf
    assert "const label = htmlText(" in perf
