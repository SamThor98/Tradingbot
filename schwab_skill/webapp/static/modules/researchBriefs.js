/**
 * Pure renderer for on-demand one-page research briefs.
 * Missing numbers stay Unmeasured. Display only.
 */

import { escapeHtml, htmlText, safeText } from "./format.js";
import { tickerHubAnchor } from "./tickerHub.js";

export const RESEARCH_BRIEF_TICKER_RE = /^[A-Z][A-Z0-9.-]{0,9}$/;
export const BENCH_TICKERS = Object.freeze(["NTCT", "KLIC", "PLAB", "STAA", "PEGA", "USLM"]);
export const CRITERIA_ORDER = Object.freeze([
  "sector_tailwind",
  "tech_level_and_moat",
  "fundamentals_vs_peers",
  "technical_alignment",
  "price_action",
]);
export const CRITERIA_TITLES = Object.freeze({
  sector_tailwind: "Sector Tailwind",
  tech_level_and_moat: "Tech Level & Moat",
  fundamentals_vs_peers: "Fundamentals vs Peers",
  technical_alignment: "Technical Alignment",
  price_action: "Price Action",
});
export const PILLAR4_IDS = Object.freeze(["business_about_to_inflect", "quality_growth_business", "pillar_4"]);
export const PILLAR_ORDER = Object.freeze([
  "capital_flows",
  "price_action_confirms",
  "catalyst_significance",
  "business_about_to_inflect",
]);
export const PILLAR_TITLES = Object.freeze({
  capital_flows: "Capital flows in",
  price_action_confirms: "Price action confirms",
  catalyst_significance: "Catalyst significance",
  business_about_to_inflect: "Business about to inflect",
  quality_growth_business: "Business about to inflect",
});
export function isPillar4Id(id) {
  return PILLAR4_IDS.includes(String(id || ""));
}

function usablePillar4Label(value) {
  const text = String(value || "").trim();
  if (!text || PILLAR4_IDS.includes(text)) return "";
  return text;
}

export function pillar4LabelFromBrief(brief) {
  const labels = brief?.pillar_labels && typeof brief.pillar_labels === "object" ? brief.pillar_labels : {};
  const fromPillar = Array.isArray(brief?.pillars)
    ? brief.pillars.find((row) => row && (isPillar4Id(row.id) || row.legacy_id === "quality_growth_business"))
    : null;
  return (
    usablePillar4Label(brief?.pillar_4_label) ||
    usablePillar4Label(labels.pillar_4) ||
    usablePillar4Label(labels.business_about_to_inflect) ||
    usablePillar4Label(fromPillar?.label) ||
    PILLAR_TITLES.business_about_to_inflect
  );
}

export function pillarTitle(id, brief) {
  if (isPillar4Id(id) || id === PILLAR_ORDER[3]) return pillar4LabelFromBrief(brief);
  return PILLAR_TITLES[id] || id;
}

export function findPillarRow(pillars, id) {
  const list = Array.isArray(pillars) ? pillars : [];
  const exact = list.find((item) => item && item.id === id);
  if (exact) return exact;
  if (isPillar4Id(id) || id === PILLAR_ORDER[3]) {
    return list.find((item) => item && (isPillar4Id(item.id) || item.legacy_id === "quality_growth_business")) || null;
  }
  return null;
}

export const PILLAR1_SUBITEM_ORDER = Object.freeze([
  "heavy_up_volume",
  "key_levels_eaten",
  "insider_form4",
  "stock_personality",
]);
export const PILLAR1_SUBITEM_TITLES = Object.freeze({
  heavy_up_volume: "Heavy up-day volume (primary)",
  key_levels_eaten: "Key levels eaten with ease",
  insider_form4: "Form 4 insider buying",
  stock_personality: "Stock personality",
});
export const VERDICT_LABELS = Object.freeze({
  INSTANT_PASS: "INSTANT PASS",
  ALL_FOUR_PASS_HIGH_CONFIDENCE: "All four pass with high confidence",
  NOT_ALL_FOUR_HIGH: "Not all four pass with high confidence",
});

function text(value, fallback = "Unmeasured") {
  const raw = safeText(value);
  return raw && raw !== "—" ? raw : fallback;
}

function num(value, digits = 2) {
  return typeof value === "number" && Number.isFinite(value) ? value.toFixed(digits) : "Unmeasured";
}

function pct(value) {
  return typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(2)}%` : "Unmeasured";
}

export function normalizeBriefTicker(value) {
  const ticker = String(value || "")
    .trim()
    .toUpperCase();
  return RESEARCH_BRIEF_TICKER_RE.test(ticker) ? ticker : "";
}

export function normalizeSamConfidence(value) {
  if (value === null || value === undefined || value === "") return null;
  const raw = String(value).trim().toLowerCase();
  if (!raw || raw === "unset" || raw === "null") return null;
  if (raw === "low") return { raw: "low", numeric: 2, high: false };
  if (raw === "medium") return { raw: "medium", numeric: 3, high: false };
  if (raw === "high") return { raw: "high", numeric: 5, high: true };
  const numeric = Number(raw);
  if (Number.isInteger(numeric) && numeric >= 1 && numeric <= 5) {
    return { raw: numeric, numeric, high: numeric >= 4 };
  }
  return null;
}

function ruleLabel(rule) {
  const id = String(rule?.id || "");
  const status = String(rule?.status || "unmeasured");
  const detail = text(rule?.detail, status);
  return `${id}: ${status} — ${detail}`;
}

export function previewVerdict(brief, samConfidence) {
  const reasons = Array.isArray(brief?.instant_pass_reasons) ? brief.instant_pass_reasons : [];
  const rules = Array.isArray(brief?.instant_pass_rules) ? brief.instant_pass_rules : [];
  const triggered = rules.filter((rule) => rule && rule.triggered);
  if (brief?.verdict === "INSTANT_PASS" || triggered.length || reasons.length) {
    return {
      verdict: "INSTANT_PASS",
      label: VERDICT_LABELS.INSTANT_PASS,
      reason: reasons.length ? `Instant-pass rule triggered: ${reasons.join(", ")}` : "Instant-pass rule triggered",
      high_confidence: false,
    };
  }
  const pillars = Array.isArray(brief?.pillars) ? brief.pillars : [];
  const fourPass = PILLAR_ORDER.every((id) => {
    const row = findPillarRow(pillars, id);
    return row && typeof row.score === "number" && row.score >= 4;
  });
  const parsed = normalizeSamConfidence(samConfidence);
  const high = Boolean(parsed?.high);
  if (fourPass && high) {
    return {
      verdict: "ALL_FOUR_PASS_HIGH_CONFIDENCE",
      label: VERDICT_LABELS.ALL_FOUR_PASS_HIGH_CONFIDENCE,
      reason: "All four pillars scored >= 4 and Sam confidence is high.",
      high_confidence: true,
    };
  }
  const shortfalls = [];
  PILLAR_ORDER.forEach((id) => {
    const row = findPillarRow(pillars, id);
    const title = pillarTitle(id, brief);
    if (!row || row.score === null || row.score === undefined) shortfalls.push(`${title} is unmeasured`);
    else if (!(typeof row.score === "number" && row.score >= 4)) shortfalls.push(`${title} scored ${row.score}`);
  });
  if (!high) {
    shortfalls.push(parsed ? `Sam confidence is ${parsed.raw}` : "Sam confidence is unset");
  }
  return {
    verdict: "NOT_ALL_FOUR_HIGH",
    label: VERDICT_LABELS.NOT_ALL_FOUR_HIGH,
    reason: shortfalls.join("; ") || VERDICT_LABELS.NOT_ALL_FOUR_HIGH,
    high_confidence: high,
  };
}

export function instantPassBannerHtml(brief) {
  const reasons = Array.isArray(brief?.instant_pass_reasons) ? brief.instant_pass_reasons : [];
  const rules = Array.isArray(brief?.instant_pass_rules) ? brief.instant_pass_rules : [];
  const triggered = rules.filter((rule) => rule && rule.triggered);
  if (brief?.verdict === "INSTANT_PASS" || triggered.length) {
    const items = (triggered.length ? triggered : reasons.map((id) => ({ id, detail: id })))
      .map((rule) => `<li>${escapeHtml(ruleLabel(rule))}</li>`)
      .join("");
    return `<div class="rb-banner rb-banner--pass" role="status">
      <strong>INSTANT PASS</strong>
      <p>Triggered rules</p>
      <ul>${items}</ul>
    </div>`;
  }
  const exempted = rules.filter((rule) => rule && rule.exempted);
  const exemptNote = exempted.length
    ? `<p>${escapeHtml(exempted.map((rule) => rule.detail || "Exempted: Tier 1 catalyst pending").join("; "))}</p>`
    : `<p>Instant-pass checks are clear. Display only.</p>`;
  return `<div class="rb-banner rb-banner--clear" role="status">
    <strong>0 instant-pass flags</strong>
    ${exemptNote}
  </div>`;
}

export function verdictBannerHtml(brief, samConfidence = brief?.sam_confidence) {
  const preview = previewVerdict(brief, samConfidence);
  const tone =
    preview.verdict === "INSTANT_PASS"
      ? "pass"
      : preview.verdict === "ALL_FOUR_PASS_HIGH_CONFIDENCE"
        ? "clear"
        : "incomplete";
  return `<div class="rb-banner rb-banner--${tone} rb-verdict" role="status" data-verdict="${escapeHtml(preview.verdict)}">
    <strong>${escapeHtml(preview.label)}</strong>
    <p>${htmlText(preview.reason)}</p>
  </div>`;
}

function fieldRows(criterion) {
  const skip = new Set(["id", "order", "title", "status", "reason", "note", "filings", "events", "highlights", "peers"]);
  return Object.entries(criterion || {})
    .filter(([key, value]) => !skip.has(key) && (value === null || ["string", "number", "boolean"].includes(typeof value)))
    .map(([key, value]) => {
      const shown =
        value === null || value === undefined
          ? "Unmeasured"
          : typeof value === "number"
            ? num(value, 4)
            : String(value);
      return `<div class="rb-field"><span>${escapeHtml(key)}</span><strong>${escapeHtml(shown)}</strong></div>`;
    })
    .join("");
}

function evidenceRows(evidence) {
  if (!evidence || typeof evidence !== "object") return "";
  return Object.entries(evidence)
    .filter(([, value]) => value === null || ["string", "number", "boolean"].includes(typeof value))
    .map(([key, value]) => {
      const shown =
        value === null || value === undefined
          ? "Unmeasured"
          : typeof value === "number"
            ? num(value, 4)
            : String(value);
      return `<div class="rb-field"><span>${escapeHtml(key)}</span><strong>${escapeHtml(shown)}</strong></div>`;
    })
    .join("");
}

function moatHtml(criterion) {
  if (criterion?.status !== "measured") {
    return `<p class="rb-unmeasured">no filing intel yet</p>`;
  }
  const highlights = Array.isArray(criterion.highlights) ? criterion.highlights : [];
  if (!highlights.length) {
    const filings = Array.isArray(criterion.filings) ? criterion.filings : [];
    if (!filings.length) return `<p class="rb-unmeasured">no filing intel yet</p>`;
    return `<ul>${filings
      .map((row) => `<li>${htmlText(row.form)} · ${htmlText(row.filing_date)}</li>`)
      .join("")}</ul>`;
  }
  return `<ul>${highlights
    .map((row) => `<li>${htmlText(row.date)} · ${htmlText(row.change_type)} · ${htmlText(row.summary)}</li>`)
    .join("")}</ul>`;
}

export function criterionCardHtml(criterion, index) {
  const id = CRITERIA_ORDER[index] || criterion?.id || "";
  const title = CRITERIA_TITLES[id] || criterion?.title || id;
  const status = criterion?.status === "measured" ? "measured" : "unmeasured";
  const body =
    id === "tech_level_and_moat"
      ? moatHtml(criterion)
      : criterion?.status === "measured"
        ? fieldRows(criterion)
        : `<p class="rb-unmeasured">${htmlText(criterion?.reason || "Unmeasured")}</p>`;
  return `<article class="rb-card" data-criterion="${escapeHtml(id)}" data-order="${index + 1}">
    <p class="rb-kicker">${index + 1}. ${escapeHtml(title)}</p>
    <p class="rb-status">${escapeHtml(status)}</p>
    ${body}
    ${criterion?.note ? `<p class="rb-note">${htmlText(criterion.note)}</p>` : ""}
  </article>`;
}

function absorbedLevelsHtml(levels) {
  const rows = Array.isArray(levels) ? levels : [];
  if (!rows.length) return `<p class="rb-unmeasured">No absorbed resistance levels measured.</p>`;
  return `<ul class="rb-levels">${rows
    .map(
      (row) =>
        `<li>${htmlText(row.level)} · ${htmlText(row.breakout_date)} · vol ${num(row.breakout_volume_ratio, 2)} · pullback ${pct(
          row.pullback_depth_pct,
        )} · held ${htmlText(row.held_sessions)} · ${htmlText(row.ease_label)}</li>`,
    )
    .join("")}</ul>`;
}

function pillar1SubitemHtml(sub, id) {
  const title = PILLAR1_SUBITEM_TITLES[id] || sub?.label || id;
  const score = typeof sub?.score === "number" ? String(sub.score) : "Unmeasured";
  const evidence = sub?.evidence || {};
  let extra = "";
  if (id === "heavy_up_volume") {
    extra = `<p class="rb-note">Primary Pillar 1 signal. Up/down volume 20d ${num(
      evidence.up_down_vol_ratio_20d,
      2,
    )} · 50d ${num(evidence.up_down_vol_ratio_50d, 2)} · up vol vs 50d avg ${num(evidence.up_vol_vs_50d_avg, 2)}</p>`;
  }
  if (id === "key_levels_eaten") {
    extra = absorbedLevelsHtml(evidence.absorbed_levels);
  }
  if (id === "insider_form4") {
    extra = `<p class="rb-badge rb-badge--noise">usually noise · low weight</p>
      <p class="rb-note">Form 4 insider buying is labeled usually noise and carries low weight.</p>`;
  }
  if (id === "stock_personality") {
    const source = sub?.intraday_source || evidence.intraday_source || "daily_fallback";
    const todo = sub?.intraday_todo || "";
    const pull = evidence.pullback_20d && typeof evidence.pullback_20d === "object" ? evidence.pullback_20d : {};
    const gaps = evidence.gap_behavior_20d && typeof evidence.gap_behavior_20d === "object" ? evidence.gap_behavior_20d : {};
    extra = `<p class="rb-note">CLV 20d ${num(evidence.clv_mean_20d, 2)} · 50d ${num(evidence.clv_mean_50d, 2)} · top-quartile closes ${pct(
      evidence.pct_closes_top_quartile_20d,
    )}</p>
      <p class="rb-note">Range 20d ${pct(pull.avg_range_pct)} · pullback ${pct(pull.avg_pullback_from_swing_high_pct)} · ${htmlText(
        pull.pullback_class || "Unmeasured",
      )}</p>
      <p class="rb-note">Gap avg ${pct(gaps.avg_abs_gap_pct)} · max ${pct(gaps.max_abs_gap_pct)} · gap-and-go ${num(
        gaps.gap_and_go_rate,
        2,
      )} · gap-fade ${num(gaps.gap_fade_rate, 2)}</p>
      <p class="rb-badge rb-badge--todo">${htmlText(source)}</p>
      ${todo ? `<p class="rb-todo">${htmlText(todo)}</p>` : ""}`;
  }
  return `<article class="rb-subitem" data-pillar1="${escapeHtml(id)}">
    <p class="rb-kicker">${escapeHtml(title)}</p>
    <p class="rb-score">Score ${escapeHtml(score)}</p>
    ${extra}
    ${evidenceRows(evidence)}
  </article>`;
}

const TIER_BADGE_LABELS = Object.freeze({
  1: "T1 Binary",
  2: "T2 Major",
  3: "T3 Minor",
  4: "T4 Noise — dip buy banned",
});

export function catalystTierBadgeHtml(row) {
  const tier = Number(row?.catalyst_tier);
  if (![1, 2, 3, 4].includes(tier)) {
    return `<span class="rb-badge" data-catalyst-tier="">Unclassified</span>`;
  }
  const label = row?.catalyst_tier_label || TIER_BADGE_LABELS[tier];
  return `<span class="catalyst-tier-badge catalyst-tier-${tier}" data-catalyst-tier="${tier}">${escapeHtml(label)}</span>`;
}

function pillar3TierHtml(row) {
  const note = row?.rule_note || row?.pillar3_gate_note || row?.evidence?.rule_note || "Pillar 3 can only pass on Tier 1-2.";
  const banned = row?.dip_buy_banned
    ? `<p class="rb-badge rb-badge--noise">dip buy banned</p>`
    : "";
  return `<p class="rb-tier-row">${catalystTierBadgeHtml(row)}</p>
      <p class="rb-note">${htmlText(note)}</p>
      ${banned}`;
}

export function fourPillarScorecardHtml(brief) {
  const pillars = Array.isArray(brief?.pillars) ? brief.pillars : [];
  const cards = PILLAR_ORDER.map((id, index) => {
    const row = findPillarRow(pillars, id) || { id, score: null, evidence: {} };
    const score = typeof row.score === "number" ? String(row.score) : "Unmeasured";
    const passed = row.passed ? "pass" : "short";
    let body = evidenceRows(row.evidence);
    if (id === "capital_flows") {
      const sub = row.sub_items || {};
      body = PILLAR1_SUBITEM_ORDER.map((subId) => pillar1SubitemHtml(sub[subId] || { id: subId }, subId)).join("");
    }
    if (id === "catalyst_significance") {
      body = `${pillar3TierHtml(row)}${body}`;
    }
    if (id === "business_about_to_inflect") {
      const sub = row.sub_items || {};
      const subHtml = Object.keys(sub)
        .map((subId) => {
          const item = sub[subId] || {};
          const subScore = typeof item.score === "number" ? String(item.score) : "Unmeasured";
          return `<p class="rb-note">${escapeHtml(item.label || subId)}: ${escapeHtml(subScore)}</p>`;
        })
        .join("");
      body = `${subHtml}${body}`;
    }
    return `<article class="rb-card rb-pillar" data-pillar="${escapeHtml(id)}" data-passed="${passed}">
      <p class="rb-kicker">Pillar ${index + 1}. ${escapeHtml(pillarTitle(id, brief))}</p>
      <p class="rb-score">Score ${escapeHtml(score)} / 5 · ${row.passed ? "passed" : "not passed"}</p>
      ${body}
    </article>`;
  });
  return `<section class="rb-scorecard" aria-label="Four-pillar edge scorecard">
    <p class="rb-kicker">Four-pillar edge scorecard</p>
    <h3>Pillars 1–4</h3>
    <div class="rb-cards">${cards.join("")}</div>
  </section>`;
}

export function samConfidenceSelectorHtml(selected = "") {
  const current = selected === null || selected === undefined ? "" : String(selected);
  const options = ["", "1", "2", "3", "4", "5"]
    .map((value) => {
      const label = value ? value : "Unset";
      const isSelected = current === value || (value && current === String(Number(value))) ? " selected" : "";
      return `<option value="${value}"${isSelected}>${label}</option>`;
    })
    .join("");
  return `<label class="rb-confidence" for="researchBriefsConfidence">Sam confidence
    <select id="researchBriefsConfidence" aria-label="Sam confidence 1 to 5">${options}</select>
  </label>`;
}

export function stopAndSizingPlanHtml(plan) {
  if (!plan || typeof plan !== "object") {
    return `<section class="rb-stop-plan" aria-label="Stop and sizing plan">
      <p class="rb-kicker">Stop and sizing plan</p>
      <p class="rb-unmeasured">Unmeasured</p>
      <p class="rb-note">Display &amp; planning only — no order execution</p>
    </section>`;
  }
  const stop = typeof plan.hard_stop_pct === "number" ? `${plan.hard_stop_pct.toFixed(0)}%` : "Unmeasured";
  const scale = typeof plan.size_scale_vs_normal === "number" ? `${plan.size_scale_vs_normal.toFixed(2)}x` : "Unmeasured";
  const starter =
    typeof plan.starter_fraction_adjusted === "number" ? plan.starter_fraction_adjusted.toFixed(2) : "Unmeasured";
  return `<section class="rb-stop-plan" aria-label="Stop and sizing plan">
    <p class="rb-kicker">Stop and sizing plan</p>
    <p class="rb-note">${htmlText(plan.label || "Display & planning only — no order execution")}</p>
    <div class="rb-field"><span>Hard stop</span><strong>${escapeHtml(stop)}</strong></div>
    <div class="rb-field"><span>Size vs normal starter</span><strong>${escapeHtml(scale)} normal starter</strong></div>
    <div class="rb-field"><span>Risk-adjusted starter fraction</span><strong>${escapeHtml(String(starter))}</strong></div>
    <div class="rb-field"><span>Risk rule</span><strong>${escapeHtml(
      typeof plan.risk_rule_pct === "number" ? `${plan.risk_rule_pct.toFixed(1)}%` : "2.0%",
    )}</strong></div>
    <p class="rb-note">${htmlText(plan.explanation || "")}</p>
  </section>`;
}

export function researchBriefHtml(brief, samConfidence = brief?.sam_confidence) {
  if (!brief || typeof brief !== "object") {
    return `<p class="muted">No brief yet.</p>`;
  }
  const preview = previewVerdict(brief, samConfidence);
  const criteria = Array.isArray(brief.criteria) ? brief.criteria : [];
  const ordered = CRITERIA_ORDER.map((id, index) => {
    const found = criteria.find((row) => row && row.id === id) || { id, status: "unmeasured", reason: "Unmeasured" };
    return criterionCardHtml(found, index);
  });
  return `<div class="rb-brief" data-ticker="${htmlText(brief.ticker)}" data-verdict="${htmlText(preview.verdict)}">
    <header class="rb-brief-head">
      <p class="rb-kicker">One-page research brief</p>
      <h3>${htmlText(brief.ticker)} · ${htmlText(preview.label)} ${tickerHubAnchor(brief.ticker, "Hub")}</h3>
      <p class="muted">As of ${htmlText(brief.as_of)} · LLM spend $${num(brief.llm_spend_usd ?? 0, 2)} · display only</p>
    </header>
    ${verdictBannerHtml(brief, samConfidence)}
    ${instantPassBannerHtml(brief)}
    ${fourPillarScorecardHtml(brief)}
    ${stopAndSizingPlanHtml(brief.stop_and_sizing_plan)}
    <div class="rb-cards">${ordered.join("")}</div>
  </div>`;
}

export function researchBriefMarkdown(brief, samConfidence = brief?.sam_confidence) {
  if (!brief || typeof brief !== "object") return "";
  const preview = previewVerdict(brief, samConfidence);
  const lines = [
    `# ${text(brief.ticker, "TICKER")} one-page research brief`,
    "",
    `Verdict: ${text(preview.label)}`,
    `Reason: ${text(preview.reason)}`,
    `Sam confidence: ${samConfidence === null || samConfidence === undefined || samConfidence === "" ? "Unset" : samConfidence}`,
    `As of: ${text(brief.as_of)}`,
    `LLM spend USD: ${typeof brief.llm_spend_usd === "number" ? brief.llm_spend_usd : 0}`,
    "Display only. Execution disabled.",
    "",
  ];
  const reasons = Array.isArray(brief.instant_pass_reasons) ? brief.instant_pass_reasons : [];
  lines.push(reasons.length ? `Instant-pass: ${reasons.join(", ")}` : "Instant-pass flags: 0");
  lines.push("");
  lines.push("## Four-pillar edge scorecard");
  const pillars = Array.isArray(brief.pillars) ? brief.pillars : [];
  PILLAR_ORDER.forEach((id, index) => {
    const row = findPillarRow(pillars, id) || {};
    lines.push(`### Pillar ${index + 1}. ${pillarTitle(id, brief)}`);
    lines.push(`Score: ${typeof row.score === "number" ? row.score : "Unmeasured"}`);
    if (id === "catalyst_significance") {
      lines.push(`Catalyst tier: ${row.catalyst_tier_label || "Unclassified"}`);
      if (row.rule_note) lines.push(`Rule: ${row.rule_note}`);
      if (row.dip_buy_banned) lines.push("Dip buy banned.");
    }
    if (id === "capital_flows") {
      const sub = row.sub_items || {};
      PILLAR1_SUBITEM_ORDER.forEach((subId) => {
        const item = sub[subId] || {};
        lines.push(`- ${PILLAR1_SUBITEM_TITLES[subId]}: ${typeof item.score === "number" ? item.score : "Unmeasured"}`);
        if (subId === "insider_form4") lines.push("  - usually noise (low weight)");
        if (subId === "stock_personality") {
          const evidence = item.evidence && typeof item.evidence === "object" ? item.evidence : {};
          const pull = evidence.pullback_20d && typeof evidence.pullback_20d === "object" ? evidence.pullback_20d : {};
          const gaps = evidence.gap_behavior_20d && typeof evidence.gap_behavior_20d === "object" ? evidence.gap_behavior_20d : {};
          lines.push(
            `  - CLV 20d ${evidence.clv_mean_20d ?? "Unmeasured"} · range ${pull.avg_range_pct ?? "Unmeasured"} · gap avg ${gaps.avg_abs_gap_pct ?? "Unmeasured"}`,
          );
          if (item.intraday_todo || item.intraday_source === "daily_fallback") {
            lines.push(`  - ${item.intraday_todo || "TODO: wire read-only intraday/minute bar history when available"}`);
          }
        }
      });
    }
    lines.push("");
  });
  const plan = brief.stop_and_sizing_plan && typeof brief.stop_and_sizing_plan === "object" ? brief.stop_and_sizing_plan : {};
  lines.push("## Stop and sizing plan");
  lines.push("Display & planning only — no order execution");
  lines.push(`Hard stop: ${typeof plan.hard_stop_pct === "number" ? `${plan.hard_stop_pct}%` : "Unmeasured"}`);
  lines.push(
    `Size vs normal starter: ${typeof plan.size_scale_vs_normal === "number" ? `${plan.size_scale_vs_normal}x` : "Unmeasured"}`,
  );
  if (plan.explanation) lines.push(String(plan.explanation));
  lines.push("");
  const criteria = Array.isArray(brief.criteria) ? brief.criteria : [];
  CRITERIA_ORDER.forEach((id, index) => {
    const row = criteria.find((item) => item && item.id === id) || {};
    lines.push(`## ${index + 1}. ${CRITERIA_TITLES[id]}`);
    lines.push(`Status: ${text(row.status)}`);
    if (row.reason) lines.push(`Reason: ${row.reason}`);
    Object.entries(row).forEach(([key, value]) => {
      if (["id", "order", "title", "status", "reason", "note", "filings", "events", "highlights", "peers"].includes(key)) {
        return;
      }
      if (value === null || ["string", "number", "boolean"].includes(typeof value)) {
        lines.push(`- ${key}: ${value === null ? "Unmeasured" : value}`);
      }
    });
    lines.push("");
  });
  return lines.join("\n");
}

function briefThesis(row) {
  if (row?.thesis) return String(row.thesis);
  if (row?.headline) return String(row.headline);
  if (row?.verdict === "INSTANT_PASS") return "Instant-pass rule triggered";
  if (row?.verdict === "ALL_FOUR_PASS_HIGH_CONFIDENCE") return "All four pass with high confidence";
  if (row?.verdict === "NOT_ALL_FOUR_HIGH") return "Not all four pass with high confidence";
  return row?.verdict ? String(row.verdict) : "Unmeasured";
}

function briefCatalyst(row) {
  if (row?.next_catalyst) return String(row.next_catalyst);
  if (row?.catalyst) return String(row.catalyst);
  const pillars = Array.isArray(row?.pillars) ? row.pillars : [];
  const catalyst = findPillarRow(pillars, "catalyst_significance");
  if (catalyst?.catalyst_tier_label) return String(catalyst.catalyst_tier_label);
  if (row?.as_of) return `As of ${row.as_of}`;
  return "Unmeasured";
}

function briefPillarBadges(row) {
  const pillars = Array.isArray(row?.pillars) ? row.pillars : [];
  return PILLAR_ORDER.map((id, index) => {
    const found = findPillarRow(pillars, id);
    const passed = found && (found.passed === true || (typeof found.score === "number" && found.score >= 4));
    const state = !found || found.score == null ? "unmeasured" : passed ? "pass" : "fail";
    const label = typeof found?.score === "number" ? String(found.score) : "—";
    return `<span class="term-badge pled ${state}" data-pillar="${escapeHtml(id)}" title="${escapeHtml(pillarTitle(id, row))}">P${index + 1} ${escapeHtml(label)}</span>`;
  }).join("");
}

export function researchBriefsShellHtml() {
  const chips = BENCH_TICKERS.map(
    (ticker) =>
      `<button type="button" class="rb-chip term-pill" data-brief-ticker="${ticker}">${ticker}</button>`,
  ).join("");
  return `<div class="rb-shell">
    <p class="rb-kicker">Research briefs</p>
    <h2>One-page briefs for bench and scanner names</h2>
    <p class="muted">Deterministic synthesis from cached Filing Intel, fundamentals, and bars. Missing inputs stay unmeasured. $0 default spend. Display only.</p>
    <p><a href="#catalystJournalEntrySection">Log Call</a></p>
    <form id="researchBriefsForm" class="rb-form">
      <label for="researchBriefsTicker">Ticker</label>
      <input id="researchBriefsTicker" maxlength="10" autocomplete="off" spellcheck="false" placeholder="NTCT" />
      ${samConfidenceSelectorHtml("")}
      <button type="submit" class="btn" id="researchBriefsGenerate">Generate 1-Page Brief</button>
      <button type="button" class="btn secondary" id="researchBriefsExport">Print / Copy Markdown</button>
    </form>
    <div class="rb-chips" role="group" aria-label="Bench names">${chips}</div>
    <div class="rb-filter-pills" role="group" aria-label="Brief filters">
      <button type="button" class="term-pill active" data-brief-filter="all" aria-pressed="true">All</button>
      <button type="button" class="term-pill" data-brief-filter="instant" aria-pressed="false">Instant pass</button>
      <button type="button" class="term-pill" data-brief-filter="bench" aria-pressed="false">Bench</button>
    </div>
    <div id="researchBriefsList" class="rb-list" aria-live="polite"></div>
    <div id="researchBriefsResult" class="rb-result term-card" aria-live="polite">
      <p class="muted">Pick a bench name or enter a ticker, then generate the brief.</p>
    </div>
  </div>`;
}

export function researchBriefListHtml(payload) {
  const rows = Array.isArray(payload?.rows) ? payload.rows : [];
  if (!rows.length) return `<p class="muted">No bench or scanner names available.</p>`;
  const cards = rows
    .map((row) => {
      const reasons = Array.isArray(row.instant_pass_reasons) ? row.instant_pass_reasons.filter(Boolean) : [];
      const instant = row.verdict === "INSTANT_PASS" || reasons.length > 0;
      const badge = instant ? `INSTANT PASS${reasons.length ? `: ${reasons.join(", ")}` : ""}` : "0 instant-pass flags";
      const tone = instant ? "pass" : "clear";
      const ticker = htmlText(row.ticker);
      return `<article class="term-card rb-conv-card conv-card" data-lab-row="brief" data-brief-ticker="${ticker}" data-source="${htmlText(row.source || "")}" data-instant="${instant ? "1" : "0"}">
        <div class="rb-conv-top">
          <button type="button" class="rb-chip" data-brief-ticker="${ticker}">${ticker}</button>
          ${tickerHubAnchor(row.ticker, "Hub")}
          <span class="rb-badge rb-badge--${tone}">${htmlText(badge)}</span>
        </div>
        <p class="rb-conv-thesis">${htmlText(briefThesis(row))}</p>
        <div class="pillar-leds rb-conv-pillars">${briefPillarBadges(row)}</div>
        <p class="rb-conv-cat"><span class="cat-days">${htmlText(briefCatalyst(row))}</span></p>
      </article>`;
    })
    .join("");
  const tableRows = rows
    .map((row) => {
      const reasons = Array.isArray(row.instant_pass_reasons) ? row.instant_pass_reasons.filter(Boolean) : [];
      const instant = row.verdict === "INSTANT_PASS" || reasons.length > 0;
      const badge = instant ? `INSTANT PASS${reasons.length ? `: ${reasons.join(", ")}` : ""}` : "0 instant-pass flags";
      const tone = instant ? "pass" : "clear";
      const ticker = htmlText(row.ticker);
      return `<tr data-lab-row="brief" data-brief-ticker="${ticker}" data-source="${htmlText(row.source || "")}" data-instant="${instant ? "1" : "0"}">
        <td><button type="button" class="rb-chip" data-brief-ticker="${ticker}">${ticker}</button></td>
        <td>${htmlText(briefThesis(row))}</td>
        <td><div class="pillar-leds">${briefPillarBadges(row)}</div></td>
        <td>${htmlText(briefCatalyst(row))}</td>
        <td>${tickerHubAnchor(row.ticker, "Hub")}</td>
        <td><span class="rb-badge rb-badge--${tone}">${htmlText(badge)}</span></td>
      </tr>`;
    })
    .join("");
  return `<div class="rb-conv-grid">${cards}</div>
    <div class="rb-table-wrap term-card">
      <table class="term-table rb-sort-table" id="researchBriefsTable">
        <thead><tr>
          <th data-sort="ticker">Ticker</th>
          <th data-sort="thesis">Thesis</th>
          <th>4 pillars</th>
          <th data-sort="catalyst">Next catalyst</th>
          <th>Ticker Hub</th>
          <th>Flags</th>
        </tr></thead>
        <tbody>${tableRows}</tbody>
      </table>
    </div>
    <ul class="rb-badge-list">${rows
    .map((row) => {
      const reasons = Array.isArray(row.instant_pass_reasons) ? row.instant_pass_reasons.filter(Boolean) : [];
      const instant = row.verdict === "INSTANT_PASS" || reasons.length > 0;
      const badge = instant ? `INSTANT PASS${reasons.length ? `: ${reasons.join(", ")}` : ""}` : "0 instant-pass flags";
      const tone = instant ? "pass" : "clear";
      return `<li><button type="button" class="rb-chip" data-brief-ticker="${htmlText(row.ticker)}">${htmlText(
        row.ticker,
      )}</button> ${tickerHubAnchor(row.ticker, "Hub")} <span class="rb-badge rb-badge--${tone}">${htmlText(badge)}</span></li>`;
    })
    .join("")}</ul>`;
}
