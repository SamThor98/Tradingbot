/**
 * Catalyst countdown component shared by Terminal Pro Home, the conviction card,
 * and the Ticker Hub catalysts section. Display only.
 * Urgency: <=7 days red, <=30 days amber, otherwise normal.
 */

export const RED_WITHIN_DAYS = 7;
export const AMBER_WITHIN_DAYS = 30;

export function escHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function todayIso(now = new Date()) {
  try {
    return new Intl.DateTimeFormat("en-CA", { timeZone: "America/Chicago", year: "numeric", month: "2-digit", day: "2-digit" }).format(now);
  } catch (e) {
    return now.toISOString().slice(0, 10);
  }
}

export function daysBetween(fromIso, toIso) {
  const a = Date.parse(String(fromIso).slice(0, 10) + "T00:00:00Z");
  const b = Date.parse(String(toIso).slice(0, 10) + "T00:00:00Z");
  if (Number.isNaN(a) || Number.isNaN(b)) return null;
  return Math.round((b - a) / 86400000);
}

export function urgencyForDays(days) {
  if (days === null || days === undefined || !Number.isFinite(Number(days))) return "none";
  const d = Number(days);
  if (d < 0) return "past";
  if (d <= RED_WITHIN_DAYS) return "red";
  if (d <= AMBER_WITHIN_DAYS) return "amber";
  return "normal";
}

export function daysLabel(days) {
  if (days === null || days === undefined) return "TBD";
  if (days === 0) return "TODAY";
  if (days < 0) return Math.abs(days) + "d ago";
  return days + "d";
}

export function shortDate(iso) {
  const d = new Date(String(iso || "").slice(0, 10) + "T00:00:00Z");
  if (Number.isNaN(d.getTime())) return String(iso || "");
  return d.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

export function typeLabel(ev) {
  const t = String(ev?.type || "").toLowerCase();
  if (t === "pdufa") return "PDUFA";
  if (t === "eligibility") return "ELIGIBILITY";
  if (t === "earnings") return "EARNINGS";
  if (t === "trim") return "TRIM";
  return t ? t.toUpperCase() : "CATALYST";
}

function flags(ev) {
  const out = [];
  if (ev?.verified === false && !ev?.estimated) out.push('<span class="cd-flag cd-unverified">UNVERIFIED</span>');
  if (ev?.estimated) out.push('<span class="cd-flag cd-est">EST</span>');
  return out.join("");
}

function titleOf(ev) {
  const bits = [ev?.event || "", ev?.date || ""];
  if (ev?.note) bits.push(ev.note);
  if (ev?.source_url) bits.push(ev.source_url);
  return bits.filter(Boolean).join(" · ");
}

/** Compact chip for a bench row: "9d" with urgency glow, plus the event line. */
export function countdownChipHtml(ev, fallbackDays = null, fallbackText = "") {
  if (!ev) {
    const u = urgencyForDays(fallbackDays);
    return '<span class="cd-chip cd-' + u + '">' + escHtml(fallbackDays !== null ? fallbackDays + "d" : "—") + "</span>" +
      '<span class="cat-txt" title="' + escHtml(fallbackText) + '">' + escHtml(fallbackText) + "</span>";
  }
  const u = ev.urgency || urgencyForDays(ev.days_until);
  return '<span class="cd-chip cd-' + escHtml(u) + '" title="' + escHtml(titleOf(ev)) + '">' + escHtml(daysLabel(ev.days_until)) + "</span>" +
    '<span class="cat-txt cd-event" title="' + escHtml(titleOf(ev)) + '"><b class="cd-type">' + escHtml(typeLabel(ev)) + "</b> " +
    escHtml(ev.event) + ' <span class="cd-date mono">' + escHtml(shortDate(ev.date)) + "</span>" + flags(ev) + "</span>";
}

/** Top "next up" strip: the soonest dated events across the bench. */
export function nextUpStripHtml(events, asOf) {
  const list = Array.isArray(events) ? events.slice(0, 6) : [];
  if (!list.length) return "";
  const items = list.map((ev) => {
    const u = ev.urgency || urgencyForDays(ev.days_until);
    return '<button type="button" class="cd-next-item cd-' + escHtml(u) + '" data-ticker="' + escHtml(ev.ticker) + '" title="' + escHtml(titleOf(ev)) + '">' +
      '<span class="cd-next-days mono">' + escHtml(daysLabel(ev.days_until)) + "</span>" +
      '<span class="cd-next-body"><span class="cd-next-top"><strong class="mono">' + escHtml(ev.ticker) + '</strong>' +
      '<span class="cd-type">' + escHtml(typeLabel(ev)) + "</span>" + (ev.tier ? '<span class="cd-tier">T' + escHtml(ev.tier) + "</span>" : "") + flags(ev) + "</span>" +
      '<span class="cd-next-event">' + escHtml(ev.event) + "</span>" +
      '<span class="cd-next-date mono">' + escHtml(shortDate(ev.date)) + ", " + escHtml(String(ev.date).slice(0, 4)) + "</span></span></button>";
  }).join("");
  return '<div class="cd-next-head"><span class="kicker">NEXT UP · CATALYST COUNTDOWN</span>' +
    '<span class="mono cd-next-asof">as of ' + escHtml(asOf || todayIso()) + " · red ≤7d · amber ≤30d</span></div>" +
    '<div class="cd-next-rail">' + items + "</div>";
}

/** Timeline nodes for one ticker's dated events (conviction card / ticker page). */
export function eventTimelineHtml(events, sym) {
  return (events || []).map((ev) => {
    const u = ev.urgency || urgencyForDays(ev.days_until);
    const unverified = ev.verified === false && !ev.estimated;
    const src = ev.source_url ? '<a class="cd-src" href="' + escHtml(ev.source_url) + '" target="_blank" rel="noopener noreferrer" onclick="event.stopPropagation()">source</a>' : "";
    return '<div class="tl-node cd-node cd-' + escHtml(u) + (ev.tier === 1 ? " t1" : "") + (ev.ticker === sym ? " current" : "") + (unverified ? " cd-is-unverified" : "") + '" data-t="' + escHtml(ev.ticker) + '" title="' + escHtml(titleOf(ev)) + '">' +
      '<div class="tl-top"><strong class="mono">' + escHtml(ev.ticker) + '</strong><span class="tl-days cd-days cd-' + escHtml(u) + '">' +
      escHtml(ev.days_until === null || ev.days_until === undefined ? "TBD" : ev.days_until < 0 ? daysLabel(ev.days_until) : ev.days_until === 0 ? "TODAY" : "T-" + ev.days_until + "d") + "</span></div>" +
      '<span class="tl-desc"><b class="cd-type">' + escHtml(typeLabel(ev)) + "</b> " + escHtml(ev.event) + "</span>" +
      '<span class="tl-date mono">' + escHtml(ev.date) + (ev.tier ? " • T" + escHtml(ev.tier) : "") + " " + flags(ev) + " " + src + "</span></div>";
  }).join("");
}

/** Recompute days client-side from the event date so a cached payload never shows a stale count. */
export function refreshDays(payload, asOf = todayIso()) {
  if (!payload || !Array.isArray(payload.events)) return payload;
  const fix = (ev) => {
    if (!ev || !ev.date) return ev;
    const d = daysBetween(asOf, ev.date);
    return { ...ev, days_until: d, urgency: urgencyForDays(d), past: d !== null && d < 0 };
  };
  const events = payload.events.map(fix);
  const next = {};
  for (const [k, v] of Object.entries(payload.next_by_ticker || {})) next[k] = fix(v);
  return { ...payload, events, next_by_ticker: next, next_up: (payload.next_up || []).map(fix), client_as_of: asOf };
}
