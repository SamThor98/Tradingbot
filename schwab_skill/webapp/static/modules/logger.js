/**
 * Lightweight UI feedback layer used by every panel.
 *
 * Three concerns:
 *  - `logEvent` writes a row to the activity drawer (`#logList`) and
 *    updates the action centre at the same time.
 *  - `updateActionCenter` updates the persistent banner shown above the
 *    main scan results.
 *  - `updateActivityBadge` keeps the activity-drawer-toggle's unread
 *    counter in sync with the log list.
 *
 * The legacy `app.js` reassigned `logEvent` after declaration to chain
 * `updateActivityBadge`; here the chain is built into `logEvent` itself,
 * which is cleaner and module-friendly.
 *
 * `statusClass`, `sentimentTagClass`, `healthBadgeClass`, and `setStatusPill`
 * are tiny class-selectors used by panel renderers; they live here because
 * they're consumed by the same callers as `logEvent`/`updateActionCenter`.
 */

import { htmlText, safeText } from "./format.js";

/**
 * Optional intercept for action-center writes. The priority feed
 * (modules/priorityFeed.js, behind the `priority_feed` flag) installs a sink
 * so every legacy `updateActionCenter` caller lands in the ranked feed
 * without changing call sites. A sink returning truthy suppresses the
 * legacy single-banner DOM write.
 */
let actionCenterSink = null;

export function setActionCenterSink(fn) {
  actionCenterSink = typeof fn === "function" ? fn : null;
}

export function updateActionCenter({ title = "Next Action", message = "", severity = "info" } = {}) {
  if (actionCenterSink) {
    try {
      if (actionCenterSink({ title, message, severity })) return;
    } catch {
      /* sink failure must never block the legacy banner */
    }
  }
  const wrap = document.getElementById("actionCenter");
  const titleEl = document.getElementById("actionCenterTitle");
  const textEl = document.getElementById("actionCenterText");
  if (!wrap || !titleEl || !textEl) return;
  wrap.classList.remove("info", "success", "warn", "error");
  wrap.classList.add(["info", "success", "warn", "error"].includes(severity) ? severity : "info");
  titleEl.textContent = title;
  textEl.textContent = message || "Ready.";
}

export function updateActivityBadge() {
  const toggle = document.getElementById("activityDrawerToggle");
  const list = document.getElementById("logList");
  if (!toggle || !list) return;
  const count = list.children.length;
  let badge = toggle.querySelector(".activity-badge");
  if (count > 0) {
    if (!badge) {
      badge = document.createElement("span");
      badge.className = "activity-badge";
      toggle.appendChild(badge);
    }
    badge.textContent = count > 99 ? "99+" : String(count);
  } else if (badge) {
    badge.remove();
  }
}

export function logEvent({ message, kind = "system", severity = "info" } = {}) {
  const list = document.getElementById("logList");
  if (!list) {
    // No log list (e.g. simple page) — still surface to action centre.
    updateActionCenter({
      title: `${(kind || "system").toUpperCase()} Update`,
      message: safeText(message),
      severity: severity === "error" ? "error" : severity === "warn" ? "warn" : "info",
    });
    return;
  }
  const item = document.createElement("li");
  item.innerHTML = `
    <div class="log-item">
      <span class="log-kind ${htmlText(kind)} ${severity === "error" ? "error" : ""}">${htmlText(kind)}</span>
      <span class="${statusClass(severity)}">${htmlText(severity)}</span>
      <span>${new Date().toLocaleTimeString()} - ${htmlText(message)}</span>
    </div>
  `;
  list.prepend(item);
  while (list.children.length > 30) list.removeChild(list.lastChild);
  const mapped = severity === "error" ? "error" : severity === "warn" ? "warn" : "info";
  updateActionCenter({ title: `${kind.toUpperCase()} Update`, message: safeText(message), severity: mapped });
  updateActivityBadge();
}

export function statusClass(status) {
  const s = (status || "").toLowerCase();
  if (["executed", "approved", "connected", "ok"].includes(s)) return "pill good";
  if (["failed", "rejected", "expired", "disconnected", "fail", "reauth needed"].includes(s)) return "pill bad";
  if (["pending", "degraded", "warn"].includes(s)) return "pill warn";
  if (["info"].includes(s)) return "pill info";
  return "pill neutral";
}

export function sentimentTagClass(tag) {
  const t = String(tag || "").toUpperCase();
  if (t.includes("BULLISH")) return "pill good";
  if (t.includes("BEARISH")) return "pill bad";
  return "pill neutral";
}

export function healthBadgeClass(ok) {
  return ok ? "health-badge bg-green-900" : "health-badge bg-red-900";
}

// Tri-state badge class for the diagnostics ribbon. Keeps green honest:
// only an explicit "connected"/"good" maps to green; "unverified"/"warn"
// renders amber, everything else red.
export function healthBadgeStateClass(state) {
  const s = String(state || "").toLowerCase();
  if (s === "connected" || s === "good" || s === "ok") return "health-badge bg-green-900";
  if (s === "unverified" || s === "warn" || s === "verifying" || s === "pending") {
    return "health-badge bg-amber-900";
  }
  return "health-badge bg-red-900";
}

export function setStatusPill(el, label, title = "") {
  if (!el) return;
  const status = (label || "").toLowerCase();
  el.className = statusClass(status);
  // Order matters: check problem states before "connect" so labels like
  // "Reauth needed" / "Disconnected" don't match the "connect" substring and
  // render a misleading green dot.
  let dotClass = "warn";
  if (
    status.includes("reauth") ||
    status.includes("expired") ||
    status.includes("disconnect")
  ) {
    dotClass = "bad";
  } else if (status.includes("connect")) {
    dotClass = "good";
  }
  el.innerHTML = `<span class="status-dot ${dotClass}"></span>${htmlText(label)}`;
  // Optional hover tooltip explaining the state (e.g. why quotes are degraded).
  // Clear any stale tooltip when no title is supplied so it never lingers.
  if (title) {
    el.title = String(title);
  } else {
    el.removeAttribute("title");
  }
}

/** Diagnostics keys -> human labels. Used by `buildDiagnosticsSummary` and
 * the scan diagnostics panel; lives here because it's read alongside the
 * other UI feedback helpers. */
export const DIAG_LABELS = {
  watchlist_size: "Watchlist",
  stage2_fail: "Stage 2 failed",
  vcp_fail: "VCP failed",
  breakout_not_confirmed: "Breakout not confirmed",
  sector_not_winning: "Sector underperforming",
  too_few_candles: "Insufficient data",
  df_empty: "No price data",
  exceptions: "Processing errors",
  stage_a_pruned: "Shortlist trimmed",
  bars_stale: "Stale price bars",
  weak_mirofish_alignment: "Weak sentiment alignment",
  low_breakout_volume: "Low breakout volume",
  self_study_filtered: "Filtered by self-study",
  self_study_would_filter: "Self-study shadow would filter",
  self_study_would_filter_cached: "Self-study shadow would filter (cached Stage A)",
  self_study_mode: "Self-study mode",
  self_study_floor_reason: "Self-study floor reason",
  self_study_min_conviction: "Self-study min conviction",
  quality_gates_filtered: "Quality gate filtered",
  advisory_scored: "Advisory scored",
  advisory_high_confidence: "Advisory high-confidence",
  advisory_medium_confidence: "Advisory medium-confidence",
  advisory_low_confidence: "Advisory low-confidence",
  signal_edge_shadow_mode: "Signal-edge shadow mode",
  rank_filter_would_drop_composite: "Rank shadow (composite)",
  rank_filter_would_drop_rank_v2: "Rank shadow (rank v2)",
  rank_filter_would_drop_signal: "Rank shadow (signal score)",
  rank_filter_would_drop_any: "Rank shadow (any rule)",
  stage2_shadow_would_filter: "Stage 2 shadow would filter",
  entry_timing_recommendation: "Entry-timing shadow recommendation",
  entry_shadow_would_filter_any: "Entry shadow (any rule)",
  entry_shadow_would_filter_sma50_low: "Entry shadow (SMA50 low cushion)",
  entry_shadow_would_filter_sma50_high: "Entry shadow (SMA50 extended)",
  entry_shadow_would_filter_breakout_buffer: "Entry shadow (breakout buffer)",
  entry_timing_shadow_mode: "Entry-timing shadow mode",
  prob_rank_mode: "Prob-rank mode",
  prob_rank_scored: "Prob-rank scored",
  prob_rank_unscored: "Prob-rank unscored",
  prob_rank_would_keep: "Prob-rank would keep",
  prob_rank_would_drop: "Prob-rank would drop",
  prob_rank_top_n: "Prob-rank top-N",
  prob_rank_dropped: "Prob-rank dropped (live)",
  prob_rank_shadow_evidence: "Prob-rank shadow evidence",
};
