/** Pure renderer for the read-only forward catalyst calendar. XSS-safe. */

import { safeHttpUrl } from "./format.js";

export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const TIER_BADGE_LABELS = {
  1: "T1 Binary",
  2: "T2 Major",
};

export const CALENDAR_HEADER = "Tier 1 & 2 only · $0 public sources · Read-only";

export function pillar4LabelFromEnvelope(envelope) {
  const data = envelope?.data || envelope || {};
  const labels = data.pillar_labels && typeof data.pillar_labels === "object" ? data.pillar_labels : {};
  return String(data.pillar_4_label || labels.pillar_4 || "").trim();
}

export function pillar4BadgeHtml(label) {
  const text = String(label || "").trim();
  if (!text) return "";
  return `<p class="catalyst-pillar4-badge" data-pillar="4">${escapeHtml(text)}</p>`;
}

export function catalystTierBadgeHtml(event) {
  const tier = Number(event?.tier ?? event?.catalyst_tier);
  if (![1, 2].includes(tier)) {
    return "";
  }
  const label = event?.catalyst_tier_label || event?.short_label || TIER_BADGE_LABELS[tier];
  return `<span class="catalyst-tier-badge catalyst-tier-${tier}" data-catalyst-tier="${tier}">${escapeHtml(label)}</span>`;
}

export function catalystCalendarView(envelope) {
  if (!envelope?.ok) {
    return {
      state: "error",
      events: [],
      counts: {},
      sources: [],
      dropped: 0,
      asOf: "",
      cacheHit: false,
      note: envelope?.error || envelope?.user_message || "Catalyst calendar could not be loaded.",
      pillar4Label: pillar4LabelFromEnvelope(envelope),
    };
  }
  const data = envelope.data || {};
  const events = Array.isArray(data.events) ? data.events : [];
  return {
    state: events.length ? "ready" : "empty",
    events,
    counts: data.counts || {},
    sources: Array.isArray(data.sources) ? data.sources : [],
    dropped: Number(data.dropped_low_tier_count || 0),
    asOf: data.as_of || "",
    cacheHit: Boolean(data.cache_hit),
    note: data.blackout_note || data.note || "",
    pillar4Label: pillar4LabelFromEnvelope(envelope),
  };
}

function universeTagsHtml(tags) {
  const list = Array.isArray(tags) ? tags : [];
  if (!list.length) return "";
  return list
    .map((tag) => `<span class="catalyst-universe-tag" data-universe="${escapeHtml(tag)}">${escapeHtml(tag)}</span>`)
    .join(" ");
}

function sourceLinkHtml(event) {
  const href = safeHttpUrl(event?.source_url);
  const label = escapeHtml(event?.source || "source");
  if (!href) {
    return `${label} · as of ${escapeHtml(event?.as_of || "unknown")}`;
  }
  return `<a href="${escapeHtml(href)}" target="_blank" rel="noopener">${label}</a> · as of ${escapeHtml(event?.as_of || "unknown")}`;
}

export function catalystCalendarHtml(view) {
  const header = `<p class="catalyst-calendar-kicker">${escapeHtml(CALENDAR_HEADER)}</p>`;
  const pillar = pillar4BadgeHtml(view?.pillar4Label);
  const stamp = view.asOf ? `<p class="muted">Snapshot as of ${escapeHtml(view.asOf)}${view.cacheHit ? " · cache" : ""}</p>` : "";
  const note = view.note ? `<p class="muted">${escapeHtml(view.note)}</p>` : "";
  if (view.state === "error") {
    return `${header}${pillar}${stamp}${note}<p class="error">${escapeHtml(view.note || "Catalyst calendar could not be loaded.")}</p>`;
  }
  if (view.state === "empty") {
    return `${header}${pillar}${stamp}${note}<p class="muted">No Tier 1 or Tier 2 upcoming catalysts in this window.</p>`;
  }
  const rows = view.events
    .map((event) => {
      const days = event.days_until;
      const daysLabel = Number.isFinite(Number(days)) ? `${Number(days)}d` : "—";
      return `<tr data-ticker="${escapeHtml(event.ticker)}" data-tier="${escapeHtml(event.tier)}">
        <td>${catalystTierBadgeHtml(event)}</td>
        <td>${escapeHtml(event.event_date || "—")}</td>
        <td>${escapeHtml(daysLabel)}</td>
        <td><strong>${escapeHtml(event.ticker)}</strong></td>
        <td>${escapeHtml(event.title || event.event_type || "—")}</td>
        <td>${universeTagsHtml(event.universe_sources)}</td>
        <td>${sourceLinkHtml(event)}</td>
      </tr>`;
    })
    .join("");
  const sourceBits = (view.sources || [])
    .map((row) => `${escapeHtml(row.source)} ${escapeHtml(row.status)} (${escapeHtml(row.event_count ?? 0)})`)
    .join(" · ");
  return `${header}${pillar}${stamp}${note}
    <p class="muted">Dropped Tier 3/4: ${escapeHtml(view.dropped)}${sourceBits ? ` · ${sourceBits}` : ""}</p>
    ${catalystTimelineRailHtml(view.events)}
    <table class="catalyst-calendar-table">
      <thead><tr><th>Tier</th><th>Date</th><th>Days</th><th>Ticker</th><th>Event</th><th>Universe</th><th>Source</th></tr></thead>
      <tbody>${rows}</tbody>
    </table>`;
}

export function catalystTimelineRailHtml(events, { maxDays = 366 } = {}) {
  const list = Array.isArray(events) ? events : [];
  if (!list.length) return "";
  const nodes = list
    .filter((event) => {
      const d = Number(event?.days_until);
      return !Number.isFinite(d) || d <= maxDays;
    })
    .map((event) => {
      const tier = Number(event?.tier ?? event?.catalyst_tier);
      const days = Number(event?.days_until);
      const daysLabel = Number.isFinite(days) ? `${days}d` : "—";
      const soon = Number.isFinite(days) && days <= 7;
      const t1 = tier === 1 ? " t1" : "";
      return `<article class="term-tl-node${t1}" data-ticker="${escapeHtml(event.ticker || "")}" tabindex="0">
        <div class="journal-tl-top"><strong class="mono">${escapeHtml(event.ticker || "—")}</strong>
          <span class="term-tl-days${soon ? " soon" : ""}">${escapeHtml(daysLabel)}</span></div>
        ${catalystTierBadgeHtml(event)}
        <span class="term-tl-desc">${escapeHtml(event.title || event.event_type || "—")}</span>
        <span class="term-tl-date">${escapeHtml(event.event_date || "—")}</span>
      </article>`;
    })
    .join("");
  return `<h3 class="journal-terminal-rail-title">Catalyst timeline</h3>
    <div class="term-timeline-rail catalyst-timeline-rail" role="list">${nodes}</div>`;
}

export function journalCalendarPaneHtml(view) {
  const stamp = view.asOf ? `<p class="muted">As of ${escapeHtml(view.asOf)}</p>` : "";
  if (view.state === "error") {
    return `${stamp}<p class="error">${escapeHtml(view.note || "Calendar unavailable.")}</p>`;
  }
  if (view.state === "empty") {
    return `${stamp}<p class="muted">No Tier 1 or Tier 2 catalysts in the next window.</p>`;
  }
  const rail = catalystTimelineRailHtml(view.events, { maxDays: 14 });
  const count14 = (view.events || []).filter((e) => Number(e?.days_until) <= 14).length;
  return `${stamp}<p class="muted">${escapeHtml(String(count14))} events within 14 days · Tier 1–2 only</p>${rail}`;
}

export function countUpcomingWithinDays(events, days = 14) {
  const list = Array.isArray(events) ? events : [];
  return list.filter((row) => {
    const d = Number(row?.days_until);
    return Number.isFinite(d) && d >= 0 && d <= days;
  }).length;
}
