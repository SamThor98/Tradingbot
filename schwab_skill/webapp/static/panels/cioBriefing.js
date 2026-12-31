/**
 * Loads the Today CIO briefing from existing summary endpoints.
 */

import { api } from "../modules/api.js";
import {
  CIO_PROSPECTIVE_TIMEOUT_MS,
  CIO_USER_RETRY_LIMIT,
  buildCioBriefing,
  cioBriefingHtml,
  cioBriefingLoadingHtml,
  shouldApplyCioBriefingGen,
  summarizeCioProspectiveReadiness,
} from "../modules/cioBriefing.js";
import { captureFocus, restoreFocus } from "../modules/focusKeeper.js";

let _cioBriefingGen = 0;
let _cioUserRetries = 0;

function host() {
  return document.getElementById("cioBriefingBody");
}

function feedResult(result) {
  return {
    ok: Boolean(result?.ok),
    error: result?.user_message || result?.error || "failed",
  };
}

function wireRetry(body) {
  body.querySelector("[data-cio-retry]")?.addEventListener("click", () => {
    void refreshCioBriefing({ userRetry: true });
  });
}

function paintBriefing(body, section, brief, { state, retry, retryDisabled, readiness }) {
  const focus = captureFocus(body);
  body.innerHTML = cioBriefingHtml(brief, {
    state,
    retry,
    retryDisabled,
    readiness,
  });
  body.removeAttribute("aria-busy");
  if (section) section.dataset.state = state;
  wireRetry(body);
  restoreFocus(body, focus);
}

async function loadProspectiveEvidence() {
  try {
    return await api.get("/api/research-desk/prospective-evidence", { timeoutMs: CIO_PROSPECTIVE_TIMEOUT_MS });
  } catch (err) {
    return { ok: false, error: err?.message || "Prospective evidence request failed." };
  }
}

export async function refreshCioBriefing({ userRetry = false } = {}) {
  const body = host();
  if (!body) return;
  if (userRetry && _cioUserRetries >= CIO_USER_RETRY_LIMIT) {
    body.querySelector("[data-cio-retry]")?.setAttribute("disabled", "disabled");
    return;
  }
  if (userRetry) _cioUserRetries += 1;

  const gen = ++_cioBriefingGen;
  body.setAttribute("aria-busy", "true");
  const section = document.getElementById("cioBriefingSection");
  if (section) section.dataset.state = "loading";
  if (!String(body.innerHTML || "").trim()) {
    body.innerHTML = cioBriefingLoadingHtml();
  }

  const [scan, portfolio, pending, health, validation] = await Promise.all([
    api.get("/api/scan/status?view=summary", { timeoutMs: 20000 }),
    api.get("/api/portfolio", { timeoutMs: 20000 }),
    api.get("/api/pending-trades", { timeoutMs: 20000 }),
    api.get("/api/health/deep", { timeoutMs: 20000 }),
    api.get("/api/validation/status", { timeoutMs: 20000 }),
  ]);
  if (!shouldApplyCioBriefingGen(gen, _cioBriefingGen)) return;

  const feeds = {
    scan: feedResult(scan),
    portfolio: feedResult(portfolio),
    pending: feedResult(pending),
    health: feedResult(health),
    validation: feedResult(validation),
  };
  const brief = buildCioBriefing({
    scan: scan.ok ? scan.data : null,
    portfolio: portfolio.ok ? portfolio.data : null,
    pending: pending.ok ? pending.data : null,
    health: health.ok ? health.data : null,
    validation: validation.ok ? validation.data : null,
    feeds,
  });
  const failed = [
    scan.ok ? "" : `Scan summary: ${scan.user_message || scan.error || "failed"}.`,
    portfolio.ok ? "" : `Portfolio: ${portfolio.user_message || portfolio.error || "failed"}.`,
    pending.ok ? "" : `Pending queue: ${pending.user_message || pending.error || "failed"}.`,
    health.ok ? "" : `Health: ${health.user_message || health.error || "failed"}.`,
    validation.ok ? "" : `Validation: ${validation.user_message || validation.error || "failed"}.`,
  ].filter(Boolean);
  if (failed.length) {
    brief.items.unshift({
      id: "load",
      question: "Which briefing feeds failed?",
      answer: failed.join(" "),
      href: "/?screen=diagnostics&section=health",
      hrefLabel: "Open health",
    });
  }
  const failedCount = failed.length;
  const state = failedCount === 5 ? "error" : failedCount > 0 ? "partial" : "success";
  if (state === "success") _cioUserRetries = 0;
  const retryDisabled = state !== "success" && _cioUserRetries >= CIO_USER_RETRY_LIMIT;
  if (!shouldApplyCioBriefingGen(gen, _cioBriefingGen)) return;
  const paintOpts = {
    state,
    retry: state !== "success",
    retryDisabled,
  };
  paintBriefing(body, section, brief, {
    ...paintOpts,
    readiness: summarizeCioProspectiveReadiness(null, { checking: true }),
  });

  const prospective = await loadProspectiveEvidence();
  if (!shouldApplyCioBriefingGen(gen, _cioBriefingGen)) return;
  paintBriefing(body, section, brief, {
    ...paintOpts,
    readiness: summarizeCioProspectiveReadiness(prospective?.ok ? prospective.data : null, feedResult(prospective)),
  });
}

export function bootCioBriefing() {
  if (!document.getElementById("cioBriefingSection")) return;
  void refreshCioBriefing();
  document.getElementById("refreshBtn")?.addEventListener("click", () => {
    void refreshCioBriefing();
  });
  window.addEventListener("desk_data_change", () => {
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
