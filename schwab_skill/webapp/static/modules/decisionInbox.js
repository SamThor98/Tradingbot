/**
 * Decision inbox renderer. Human records only. Missing clocks stay Unknown.
 */

import { escapeHtml, htmlText, safeText } from "./format.js";
import { displayReason } from "./humanize.js";

function text(value, fallback = "Unknown") {
  const raw = safeText(value);
  return raw && raw !== "—" ? raw : fallback;
}

/** Observed nonnegative integer counts only. Unknown is not zero. */
function measuredCount(value) {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0 ? value : null;
}

function countLabel(value) {
  const number = measuredCount(value);
  return number == null ? "Unknown" : String(number);
}

function cappedLabel(value) {
  if (value === true) return "yes";
  if (value === false) return "no";
  return "Unknown";
}

/** Timezone-aware ISO clocks only. Date-only, naive, and malformed values stay Unknown. */
function awareClockLabel(value) {
  if (typeof value !== "string") return "Unknown";
  const raw = value.trim();
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d{1,9})?(?:Z|[+-]\d{2}:\d{2})$/.exec(raw);
  if (!match) return "Unknown";
  const [year, month, day, hour, minute, second] = match.slice(1).map(Number);
  const leap = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  if (!year || month < 1 || month > 12 || day < 1 || day > days[month - 1] || hour > 23 || minute > 59 || second > 59) return "Unknown";
  const stamp = Date.parse(raw);
  if (!Number.isFinite(stamp)) return "Unknown";
  return raw;
}

function asOfLabel(data) {
  const assessment = data.evidence_assessment && typeof data.evidence_assessment === "object" ? data.evidence_assessment : {};
  const provenance = data.provenance && typeof data.provenance === "object" ? data.provenance : {};
  const fromAssessment = assessment.as_of_valid === false ? "Unknown" : awareClockLabel(assessment.as_of);
  if (fromAssessment !== "Unknown") return fromAssessment;
  return awareClockLabel(provenance.as_of);
}

function storedInstruction(value) {
  if (value == null || value === "") return "none stored";
  if (typeof value !== "string" && typeof value !== "number") return "Unknown";
  const raw = String(value).trim();
  return raw ? raw : "none stored";
}

function missingInputsLabel(readiness) {
  if (!readiness || typeof readiness !== "object") return "Unknown";
  const missing = readiness.missing_fields;
  if (!Array.isArray(missing)) return "Unknown";
  if (!missing.length) return "none listed";
  return missing.map((field) => text(field)).join(", ");
}

function filingAvailabilityHtml(item, asOf) {
  const clock = awareClockLabel(item.filing_available_at);
  if (clock === "Unknown" || asOf === "Unknown" || Date.parse(clock) > Date.parse(asOf)) {
    return "";
  }
  return `<p class="muted decision-inbox-clock">Filing available ${htmlText(clock)}.</p>`;
}

function visibleFact(value) {
  const raw = safeText(value);
  if (!raw || raw === "Unknown" || raw === "—") return "";
  if (/^no sourced thesis yet\.?$/i.test(raw)) return "";
  return raw
    .replace(/\s*Confirm the holding thesis before any queue action\.?/gi, "")
    .replace(/Filing availability is Unknown\.\s*/gi, "")
    .replace(/Stored filing date is not a verified release clock\.\s*/gi, "")
    .trim();
}

function factHtml(label, value) {
  const shown = visibleFact(value);
  if (!shown) return "";
  return `<p class="decision-inbox-fact"><strong>${label}.</strong> ${htmlText(shown)}</p>`;
}

function clockLine(parts) {
  const shown = parts.filter(Boolean);
  if (!shown.length) return "";
  return `<p class="muted decision-inbox-clock">${shown.join(". ")}.</p>`;
}

function evidenceReadinessHtml(item) {
  const readiness = item.evidence_readiness && typeof item.evidence_readiness === "object" ? item.evidence_readiness : null;
  const status = readiness ? text(readiness.status) : "Unknown";
  const thesis = readiness ? text(readiness.thesis_status) : "Unknown";
  const missing = missingInputsLabel(readiness);
  const catalyst = storedInstruction(readiness ? readiness.catalyst : null);
  const conviction = storedInstruction(readiness ? readiness.conviction : null);
  const trade = storedInstruction(readiness ? readiness.trade_instruction : null);
  const bits = [];
  if (catalyst && catalyst !== "Unknown" && catalyst !== "none stored") bits.push(`Catalyst: ${htmlText(catalyst)}`);
  if (conviction && conviction !== "Unknown" && conviction !== "none stored") bits.push(`Conviction: ${htmlText(conviction)}`);
  if (trade && trade !== "Unknown" && trade !== "none stored") bits.push(`Trade: ${htmlText(trade)}`);
  if (!bits.length) return "";
  return `<div class="decision-inbox-readiness" data-inbox-readiness="1">
        <p class="muted">${bits.join(". ")}.</p>
      </div>`;
}

function inboxLink(href, kind, ticker) {
  const companyRoute = "/?screen=research&section=company&ticker=";
  const pendingRoute = "/?screen=operations&section=pending";
  if (kind === "company" && typeof ticker === "string" && /^[A-Za-z0-9._-]{1,20}$/.test(ticker) && href === companyRoute + ticker) {
    return `<a href="${escapeHtml(companyRoute + ticker)}">Open company file</a>`;
  }
  if (kind === "pending" && href === pendingRoute) {
    return `<a href="${escapeHtml(pendingRoute)}">Open pending queue</a>`;
  }
  return "";
}

function readableLimitation(value) {
  const raw = safeText(value);
  if (raw === "Item rows are capped for display. item_count and review_due_count report totals.") {
    return "Item rows are capped for display. Totals still include every item.";
  }
  return raw.replace(/\b[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b/g, (token) => displayReason(token) || token);
}

function countsHtml(data) {
  const total = measuredCount(data.item_count);
  const shown = measuredCount(data.items_shown);
  const due = measuredCount(data.review_due_count);
  const dueShown = measuredCount(data.review_due_count_shown);
  const bits = [];
  if (total != null) bits.push(`${total} total`);
  if (shown != null) bits.push(`${shown} shown`);
  if (data.items_capped === true) bits.push("capped");
  if (due != null) bits.push(`${due} review due`);
  if (dueShown != null && dueShown !== due) bits.push(`${dueShown} due shown`);
  if (!bits.length) return "";
  return `<p class="muted decision-inbox-counts">${htmlText(bits.join(", "))}.</p>`;
}

export function decisionInboxHtml(payload = {}, selectedId = "") {
  const data = payload && typeof payload === "object" ? payload : {};
  const items = Array.isArray(data.items) ? data.items.filter((item) => item && typeof item === "object" && typeof item.id === "string" && item.id.trim()) : [];
  const asOf = asOfLabel(data);
  const selected = items.find((item) => item.id === selectedId) || items[0] || null;
  const list = items.length
    ? `<ol class="decision-inbox-list">${items
        .map((item) => {
          const due = item.review_due === true ? "review due" : item.review_due === false ? "recorded" : "";
          const kindDue = [displayReason(item.kind) || item.kind, due].filter(Boolean).join(" · ");
          return `<li>
            <button type="button" class="decision-inbox-item${selected && selected.id === item.id ? " active" : ""}" data-inbox-id="${escapeHtml(item.id)}"${selected && selected.id === item.id ? ' aria-current="true"' : ""}>
              <strong>${htmlText(item.ticker)}</strong>
              <span class="muted" data-inbox-due="${item.review_due === true ? "due" : item.review_due === false ? "recorded" : "unknown"}">${htmlText(kindDue)}</span>
            </button>
          </li>`;
        })
        .join("")}</ol>`
    : "";
  const detail = selected
    ? `<article class="decision-inbox-detail" data-inbox-detail="${escapeHtml(selected.id)}">
        <p class="cio-briefing-kicker">${htmlText(displayReason(selected.kind) || selected.kind)}</p>
        <h3>${htmlText(selected.ticker)}</h3>
        ${factHtml("Market change", selected.market_change)}
        ${factHtml("Thesis", selected.thesis)}
        ${factHtml("Evidence", selected.evidence)}
        ${factHtml("Risk challenge", selected.risk_challenge)}
        ${clockLine([
          visibleFact(selected.event_date) ? `Filing date ${htmlText(visibleFact(selected.event_date))}` : "",
        ])}
        ${evidenceReadinessHtml(selected)}
        <p class="decision-inbox-links">
          ${[inboxLink(selected.company_href, "company", selected.ticker), inboxLink(selected.pending_href, "pending", selected.ticker)].filter(Boolean).join(" · ")}
        </p>
        ${
          selected.last_decision
            ? `<p class="muted decision-inbox-last">Last decision: ${htmlText(displayReason(selected.last_decision.action) || selected.last_decision.action)} · ${htmlText(selected.last_decision.created_at)}</p>`
            : ""
        }
        <form class="decision-inbox-form" data-inbox-form="${escapeHtml(selected.id)}">
          <label>Action
            <select name="action">
              <option value="acknowledge">Acknowledge</option>
              <option value="defer">Defer</option>
              <option value="challenge">Challenge</option>
              <option value="watch">Watch</option>
              <option value="pass">Pass</option>
            </select>
          </label>
          <label>Human note
            <textarea name="note" rows="3" maxlength="4000" required minlength="3"></textarea>
          </label>
          <label>Risk challenge
            <input name="challenge" maxlength="400" />
          </label>
          <button type="submit" class="btn small">Record decision</button>
          
        </form>
      </article>`
    : "";
  const limits = Array.isArray(data.limitations) ? data.limitations : [];
  return `<p class="cio-briefing-kicker">Decision inbox</p>
    ${(() => {
      const raw = String(data.headline || "").trim();
      const m = raw.match(/^(\d+)\s+inbox items? need review\.?$/i);
      const headline = m ? `${m[1]} to review` : raw === "Decision inbox" ? "" : raw;
      return headline ? `<h2 class="cio-briefing-headline">${htmlText(headline)}</h2>` : "";
    })()}
    ${countsHtml(data)}
    <div class="decision-inbox-grid${selected ? "" : " decision-inbox-grid--empty"}">${list}${detail}</div>`;
}
