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
  if (days === null || days === undefined) return "";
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

export function cleanEventText(evOrText, type) {
  const raw = typeof evOrText === "string" ? evOrText : String(evOrText?.event || "");
  const t = String(type || (typeof evOrText === "object" && evOrText ? evOrText.type : "") || "").toLowerCase();
  let s = raw
    .replace(/\s*\(\s*aggregator only\s*\)/gi, "")
    .replace(/\s*\(\s*unverified\s*\)/gi, "")
    .replace(/\s+/g, " ")
    .trim();
  const word = { pdufa: "PDUFA", earnings: "earnings", trim: "trim", eligibility: "eligibility" }[t];
  if (word) {
    s = s.replace(new RegExp("^" + word + "\\s+", "i"), "");
    s = s.replace(new RegExp("\\s+" + word + "\\b", "i"), "");
    if (t === "earnings") s = s.replace(/\bearnings\b\s*/i, "");
    if (t === "trim") s = s.replace(/^trim\s+/i, "");
  }
  return s.replace(/\s{2,}/g, " ").replace(/^[,:\-\s]+/, "").trim();
}

function eventAlreadyEstimated(ev) {
  const text = String(ev?.event || "") + " " + cleanEventText(ev);
  return /\(est\.?\)|\best\b/i.test(text);
}

function flags(ev) {
  if (!ev?.estimated || eventAlreadyEstimated(ev)) return "";
  return '<span class="cd-flag cd-est">EST</span>';
}

function titleOf(ev) {
  return [cleanEventText(ev), ev?.date || ""].filter(Boolean).join(" | ");
}

/** Compact chip for a bench row: "9d" with urgency glow, plus the event line. */
export function countdownChipHtml(ev, fallbackDays = null, fallbackText = "") {
  if (!ev) {
    const chip = fallbackDays !== null && fallbackDays !== undefined
      ? '<span class="cd-chip cd-' + urgencyForDays(fallbackDays) + '">' + escHtml(fallbackDays + "d") + "</span>"
      : "";
    const txt = fallbackText ? '<span class="cat-txt">' + escHtml(cleanEventText(fallbackText)) + "</span>" : "";
    return chip + txt;
  }
  const u = ev.urgency || urgencyForDays(ev.days_until);
  const days = daysLabel(ev.days_until);
  const chip = days ? '<span class="cd-chip cd-' + escHtml(u) + '" title="' + escHtml(titleOf(ev)) + '">' + escHtml(days) + "</span>" : "";
  return chip +
    '<span class="cat-txt cd-event" title="' + escHtml(titleOf(ev)) + '"><b class="cd-type">' + escHtml(typeLabel(ev)) + "</b> " +
    escHtml(cleanEventText(ev)) + (ev.date ? ' <span class="cd-date mono">' + escHtml(shortDate(ev.date)) + "</span>" : "") + flags(ev) + "</span>";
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
      '<span class="cd-next-event">' + escHtml(cleanEventText(ev)) + "</span>" +
      (ev.date ? '<span class="cd-next-date mono">' + escHtml(shortDate(ev.date)) + ", " + escHtml(String(ev.date).slice(0, 4)) + "</span>" : "") + "</span></button>";
  }).join("");
  return '<div class="cd-next-head"><span class="kicker">NEXT UP</span></div>' +
    '<div class="cd-next-rail">' + items + "</div>";
}

/** Timeline nodes for one ticker's dated events (conviction card / ticker page). */
export function eventTimelineHtml(events, sym) {
  return (events || []).map((ev) => {
    const u = ev.urgency || urgencyForDays(ev.days_until);
    const daysTxt = ev.days_until === null || ev.days_until === undefined ? "" : ev.days_until < 0 ? daysLabel(ev.days_until) : ev.days_until === 0 ? "TODAY" : "T-" + ev.days_until + "d";
    return '<div class="tl-node cd-node cd-' + escHtml(u) + (ev.tier === 1 ? " t1" : "") + (ev.ticker === sym ? " current" : "") + '" data-t="' + escHtml(ev.ticker) + '" title="' + escHtml(titleOf(ev)) + '">' +
      '<div class="tl-top"><strong class="mono">' + escHtml(ev.ticker) + '</strong>' + (daysTxt ? '<span class="tl-days cd-days cd-' + escHtml(u) + '">' + escHtml(daysTxt) + "</span>" : "") + "</div>" +
      '<span class="tl-desc"><b class="cd-type">' + escHtml(typeLabel(ev)) + "</b> " + escHtml(cleanEventText(ev)) + "</span>" +
      '<span class="tl-date mono">' + escHtml(ev.date || "") + (ev.tier ? " | T" + escHtml(ev.tier) : "") + " " + flags(ev) + "</span></div>";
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
