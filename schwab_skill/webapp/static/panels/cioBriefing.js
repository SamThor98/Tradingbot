/**
 * Loads the Today CIO briefing from existing summary endpoints.
 */

import { api } from "../modules/api.js";
import { buildCioBriefing, cioBriefingHtml } from "../modules/cioBriefing.js";

function host() {
  return document.getElementById("cioBriefingBody");
}

export async function refreshCioBriefing() {
  const body = host();
  if (!body) return;
  body.setAttribute("aria-busy", "true");
  const [scan, portfolio, pending, health, validation] = await Promise.all([
    api.get("/api/scan/status?view=summary", { timeoutMs: 20000 }),
    api.get("/api/portfolio", { timeoutMs: 20000 }),
    api.get("/api/pending-trades", { timeoutMs: 20000 }),
    api.get("/api/health/deep", { timeoutMs: 20000 }),
    api.get("/api/validation/status", { timeoutMs: 20000 }),
  ]);
  const brief = buildCioBriefing({
    scan: scan.ok ? scan.data : {},
    portfolio: portfolio.ok ? portfolio.data : {},
    pending: pending.ok ? pending.data : [],
    health: health.ok ? health.data : {},
    validation: validation.ok ? validation.data : {},
  });
  if (!scan.ok || !portfolio.ok || !pending.ok || !health.ok || !validation.ok) {
    brief.items.unshift({
      id: "load",
      question: "Which briefing feeds failed?",
      answer: [
        scan.ok ? "" : `Scan summary: ${scan.user_message || scan.error || "failed"}.`,
        portfolio.ok ? "" : `Portfolio: ${portfolio.user_message || portfolio.error || "failed"}.`,
        pending.ok ? "" : `Pending queue: ${pending.user_message || pending.error || "failed"}.`,
        health.ok ? "" : `Health: ${health.user_message || health.error || "failed"}.`,
        validation.ok ? "" : `Validation: ${validation.user_message || validation.error || "failed"}.`,
      ]
        .filter(Boolean)
        .join(" "),
      href: "/?screen=diagnostics&section=health",
      hrefLabel: "Open health",
    });
  }
  body.innerHTML = cioBriefingHtml(brief);
  body.removeAttribute("aria-busy");
  const section = document.getElementById("cioBriefingSection");
  if (section) {
    section.dataset.state =
      !scan.ok || !portfolio.ok || !pending.ok || !health.ok || !validation.ok ? "partial" : "success";
  }
  const lead = brief.lead;
  if (lead) {
    body.querySelector("[data-cio-item='opportunity'] a")?.setAttribute(
      "href",
      `/?screen=research&section=company&ticker=${encodeURIComponent(lead)}`,
    );
  }
}

export function bootCioBriefing() {
  if (!document.getElementById("cioBriefingSection")) return;
  void refreshCioBriefing();
  document.getElementById("refreshBtn")?.addEventListener("click", () => {
    void refreshCioBriefing();
  });
}

if (typeof document !== "undefined") {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootCioBriefing);
  } else {
    bootCioBriefing();
  }
}
