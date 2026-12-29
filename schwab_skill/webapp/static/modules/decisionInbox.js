/**
 * Decision inbox renderer. Human records only. Missing clocks stay Unknown.
 */

import { escapeHtml, htmlText, safeText } from "./format.js";

function text(value, fallback = "Unknown") {
  const raw = safeText(value);
  return raw && raw !== "—" ? raw : fallback;
}

export function decisionInboxHtml(payload = {}, selectedId = "") {
  const data = payload && typeof payload === "object" ? payload : {};
  const items = Array.isArray(data.items) ? data.items : [];
  const selected = items.find((item) => item.id === selectedId) || items[0] || null;
  const list = items.length
    ? `<ol class="decision-inbox-list">${items
        .map((item) => {
          const due = item.review_due ? "review due" : "recorded";
          return `<li>
            <button type="button" class="decision-inbox-item${selected && selected.id === item.id ? " active" : ""}" data-inbox-id="${escapeHtml(item.id)}">
              <strong>${htmlText(item.ticker)}</strong>
              <span class="muted">${htmlText(item.kind)} · ${htmlText(due)}</span>
            </button>
          </li>`;
        })
        .join("")}</ol>`
    : `<p class="muted">No measured inbox items are stored.</p>`;
  const detail = selected
    ? `<article class="decision-inbox-detail" data-inbox-detail="${escapeHtml(selected.id)}">
        <p class="cio-briefing-kicker">${htmlText(selected.kind)}</p>
        <h3>${htmlText(selected.ticker)}</h3>
        <p><strong>Market change.</strong> ${htmlText(selected.market_change)}</p>
        <p><strong>Thesis.</strong> ${htmlText(selected.thesis)}</p>
        <p><strong>Evidence.</strong> ${htmlText(selected.evidence)}</p>
        <p><strong>Risk challenge.</strong> ${htmlText(selected.risk_challenge)}</p>
        <p class="muted">Scan clock ${htmlText(text(selected.scan_at))}. Filing date ${htmlText(text(selected.event_date))}.</p>
        <p>
          <a href="${escapeHtml(selected.company_href)}">Open company file</a>
          · <a href="${escapeHtml(selected.pending_href)}">Open pending queue</a>
        </p>
        <p class="muted">Last decision: ${
          selected.last_decision
            ? `${htmlText(selected.last_decision.action)} · ${htmlText(selected.last_decision.created_at)}`
            : "none stored"
        }</p>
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
          <p class="muted">This stores a human record. It does not approve or place an order.</p>
        </form>
      </article>`
    : "";
  const limits = Array.isArray(data.limitations) ? data.limitations : [];
  return `<p class="cio-briefing-kicker">Decision inbox</p>
    <h2 class="cio-briefing-headline">${htmlText(data.headline || "Loading the decision inbox.")}</h2>
    <p class="muted">Scan clock ${htmlText(text(data.scan_at))}. Review due: ${htmlText(data.review_due_count ?? "Unknown")}.</p>
    <div class="decision-inbox-grid">${list}${detail}</div>
    ${limits.length ? `<ul class="muted">${limits.map((item) => `<li>${htmlText(item)}</li>`).join("")}</ul>` : ""}`;
}
