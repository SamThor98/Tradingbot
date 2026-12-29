/**
 * Schwab onboarding wizard panel.
 *
 * Surfaces the five-step "connect account → connect market → verify
 * tokens → test scan → paper order" sequence as a horizontal stepper
 * with a single "Connect Schwab" CTA and a card grid of past attempts.
 * Status is stored on
 * `state.onboarding`; `refreshOnboarding` pulls fresh data from
 * `/api/onboarding/status` and renders the connection meta line, the
 * stepper, the CTA, and the retrospective cards.
 *
 * `startOnboarding`, `runOnboardingStep`, and the new
 * `triggerSchwabOAuth` helper accept an injected `runLazyApi` so the
 * panel section is gated by the same lazy-load machinery in `app.js`.
 */

import { state } from "../modules/state.js";
import { api } from "../modules/api.js";
import {
  authActionLabel,
  createCookieAuthSession,
  ensureCookieAuthSession,
  getSupabaseClient,
  hasVerifiedEmailOnce,
  markEmailVerifiedOnce,
} from "../modules/auth.js";
import { safeText, htmlText, safeHttpUrl } from "../modules/format.js";
import { logEvent, updateActionCenter } from "../modules/logger.js";
import { showToast } from "../modules/notifications.js";
import {
  attachVerifyCooldownButton,
  renderAuthState,
  requestVerificationEmail,
} from "../modules/authPresentation.js";

let _authUiWired = false;

const STEP_NAMES = {
  connect: "Link Schwab",
  verify_token_health: "Verify Tokens",
  test_scan: "Test Scan",
  test_paper_order: "Paper Order",
};
const STEP_DESCS = {
  connect: "Token files exist for market & account sessions.",
  verify_token_health: "Live API check: market token, account token, and quote probe.",
  test_scan: "Run the signal scanner and confirm no fatal errors.",
  test_paper_order: "Shadow-mode order to verify execution path.",
};

/** Ordered list of steps shown in the visual stepper. */
const STEPPER_ORDER = [
  "account",
  "market",
  "verify_token_health",
  "test_scan",
  "test_paper_order",
];

function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function copyTextToClipboard(text) {
  const value = String(text || "");
  if (!value) return false;
  if (navigator?.clipboard?.writeText) {
    await navigator.clipboard.writeText(value);
    return true;
  }
  const ta = document.createElement("textarea");
  ta.value = value;
  ta.setAttribute("readonly", "");
  ta.style.position = "absolute";
  ta.style.left = "-9999px";
  document.body.appendChild(ta);
  ta.select();
  const ok = document.execCommand("copy");
  document.body.removeChild(ta);
  return ok;
}

function keyRowHtml(label, value) {
  const v = String(value || "");
  const disabled = v ? "" : "disabled";
  return `<div class="inline-form compact" style="margin-top:6px;">
    <label class="field-label">${esc(label)}</label>
    <input type="text" readonly value="${esc(v)}" />
    <button type="button" class="btn small secondary onboarding-copy-btn" data-copy-value="${esc(v)}" ${disabled}>Copy</button>
  </div>`;
}

function renderAuthBootstrapSection(portalConfig) {
  const cfg = state.publicConfig || {};
  const authSetup = cfg.auth_setup && typeof cfg.auth_setup === "object" ? cfg.auth_setup : {};
  const missing = [];
  if (!cfg.schwab_oauth) missing.push("SCHWAB_ACCOUNT_APP_KEY + SCHWAB_ACCOUNT_APP_SECRET");
  if (!cfg.schwab_market_oauth) missing.push("SCHWAB_MARKET_APP_KEY + SCHWAB_MARKET_APP_SECRET");
  if (cfg.saas_mode && authSetup.jwt_verification_ready === false) {
    missing.push("SUPABASE_URL and/or SUPABASE_JWT_SECRET");
  }
  if (cfg.saas_mode && authSetup.supabase_sign_in_available === false) {
    missing.push("SUPABASE_URL + SUPABASE_ANON_KEY");
  }

  const authPill = missing.length
    ? '<span class="pill bad small">Auth setup incomplete</span>'
    : '<span class="pill good small">Auth setup ready</span>';
  const missingList = missing.length
    ? `<ul class="onboarding-help-list muted" style="margin: 8px 0 0;">
        ${missing.map((m) => `<li>${esc(m)}</li>`).join("")}
      </ul>`
    : '<p class="muted" style="margin:8px 0 0;">All required auth pieces are configured for this host.</p>';

  const supabaseUrl = cfg?.supabase?.url || "";
  const supabaseAnon = cfg?.supabase?.anon_key || "";
  const portal = portalConfig && typeof portalConfig === "object" ? portalConfig : {};

  const localConnectHint =
    !cfg.saas_mode && portal.account_callback_url
      ? `<div class="card onboarding-callback-hint" style="margin-top:10px;">
          <p style="margin:0 0 6px;"><strong>Local Schwab setup</strong></p>
          <p class="muted" style="margin:0 0 8px;">
            Open this dashboard at <strong>${esc(window?.location?.origin || "https://127.0.0.1:8182")}</strong>
            (HTTPS, not HTTP). Register the callback URL below on <em>both</em> Schwab Developer Portal apps before clicking Connect.
          </p>
          <p class="muted" style="margin:0;">Callback URL for account and market apps: <strong>${esc(portal.account_callback_url || portal.market_callback_url || "")}</strong></p>
        </div>`
      : "";

  const keyRows = [
    keyRowHtml("Supabase URL", supabaseUrl),
    keyRowHtml("Supabase anon key", supabaseAnon),
    keyRowHtml("Account callback URL", portal.account_callback_url || ""),
    keyRowHtml("Market callback URL", portal.market_callback_url || ""),
    keyRowHtml("Frontend return URL", portal.frontend_return_url || ""),
    keyRowHtml("Account authorize start URL", portal.account_authorize_start_url || ""),
    keyRowHtml("Market authorize start URL", portal.market_authorize_start_url || ""),
  ].join("");

  return `<section class="card" style="margin-bottom:10px;">
    <div class="section-title">
      <h3 style="margin:0;">Auth bootstrap</h3>
      ${authPill}
    </div>
    <p class="muted" style="margin: 6px 0 0;">
      Missing auth setup is listed first. Available keys/URLs are auto-populated below so you can copy them directly.
    </p>
    ${missingList}
    ${localConnectHint}
    <details class="onboarding-help" style="margin-top:10px;">
      <summary>Auto-populated keys and OAuth URLs</summary>
      <div class="onboarding-help-body">
        ${keyRows}
      </div>
    </details>
  </section>`;
}

function buildPortalConfigFallback() {
  const origin = window?.location?.origin || "";
  const cfg = state.publicConfig || {};
  const localRootCallback = origin ? `${origin}/` : "";
  const accountCallback =
    cfg.schwab_account_callback_url ||
    (cfg.saas_mode ? (origin ? `${origin}/api/oauth/schwab/callback` : "") : localRootCallback);
  const marketCallback =
    cfg.schwab_market_callback_url ||
    (cfg.saas_mode
      ? (origin ? `${origin}/api/oauth/schwab/market/callback` : "")
      : localRootCallback);
  return {
    frontend_return_url: origin ? `${origin}/?section=connect` : "",
    account_callback_url: accountCallback,
    market_callback_url: marketCallback,
    account_authorize_start_url: origin ? `${origin}/api/oauth/schwab/start` : "",
    market_authorize_start_url: origin ? `${origin}/api/oauth/schwab/market/start` : "",
  };
}

function schwabAuthorizeStartUrl(kind, portalConfig) {
  const portal = portalConfig && typeof portalConfig === "object" ? portalConfig : {};
  const key = kind === "market" ? "market_authorize_start_url" : "account_authorize_start_url";
  const fromPortal = String(portal[key] || "").trim();
  if (fromPortal) {
    const safe = safeHttpUrl(fromPortal);
    if (safe) return safe;
  }
  const path = kind === "market" ? "/api/oauth/schwab/market/start" : "/api/oauth/schwab/start";
  return `${window.location.origin}${path}`;
}

function wireOnboardingCopyButtons(rootEl) {
  if (!rootEl) return;
  const copyButtons = rootEl.querySelectorAll(".onboarding-copy-btn");
  copyButtons.forEach((btn) => {
    btn.addEventListener("click", async () => {
      const value = btn.getAttribute("data-copy-value") || "";
      if (!value) return;
      try {
        const ok = await copyTextToClipboard(value);
        if (ok) {
          showToast("Copied to clipboard.", "success", 2200);
        } else {
          showToast("Copy was blocked by this browser.", "warn", 2800);
        }
      } catch {
        showToast("Copy failed.", "error", 3200);
      }
    });
  });
}

const STEPPER_COPY = {
  account: {
    title: "Connect your Schwab brokerage account",
    desc: "We will open Schwab so you can approve account access.",
  },
  market: {
    title: "Connect Schwab market data",
    desc: "We will open Schwab so you can approve market data access.",
  },
  verify_token_health: {
    title: "Verify your tokens are live",
    desc: "Quick API probe to confirm both Schwab tokens accept requests right now.",
  },
  test_scan: {
    title: "Run a test scan",
    desc: "Scans the universe end-to-end and confirms no fatal errors.",
  },
  test_paper_order: {
    title: "Place a paper order",
    desc: "Shadow-mode order so we know the execution path is wired correctly.",
  },
  done: {
    title: "Setup complete — you're cleared to scan and trade.",
    desc: "Your Schwab connection is ready. Optional health checks remain below.",
  },
};

/** Maps a derived current step → the action that completes it. */
function actionForStep(step, deps) {
  const { runLazyApi, runStep, triggerAccountConnect, triggerMarketConnect } = deps;
  switch (step) {
    case "account":
      return triggerAccountConnect;
    case "market":
      return triggerMarketConnect;
    case "verify_token_health":
    case "test_scan":
    case "test_paper_order":
      return () => runStep(step, { runLazyApi });
    case "done":
      return () => runStep("verify_token_health", { runLazyApi });
    default:
      return null;
  }
}

/**
 * Decide which step the user should tackle next.
 *
 * Account and market OAuth completion are derived from token presence.
 * We treat "connected" as complete once both OAuth links are done; deeper
 * verify/test checks remain available as optional diagnostics.
 */
function deriveCurrentStep(data) {
  const ah = data?.api_health || {};
  if (!ah.account_token_ok) return "account";
  if (!ah.market_token_ok) return "market";
  // Tokens can be present while a later probe failed. Do not call that "cleared".
  for (const step of ["verify_token_health", "test_scan", "test_paper_order"]) {
    if (stepStatus(step, data) === "failed") return step;
  }
  return "done";
}

// A connection is only "live-confirmed" when the deep probe actually reached
// Schwab (a quote came back). Token presence alone is NOT enough — a saved but
// revoked token still reports present. Prefer the server-rolled connection_state
// when available, otherwise derive it from the live probe fields.
function liveConnected(ah) {
  if (ah && typeof ah.connection_state === "string") return ah.connection_state === "connected";
  return Boolean(ah && ah.market_token_ok && ah.account_token_ok && ah.quote_ok);
}

function stepStatus(step, data) {
  const ah = data?.api_health || {};
  const steps = data?.steps || {};
  // account/market turn green only when the live probe confirms the API works.
  // Present-but-unconfirmed renders "verifying" (amber) so a once-verified token
  // that later breaks no longer shows a misleading permanent green.
  if (step === "account") {
    if (!ah.account_token_ok) return "pending";
    return liveConnected(ah) ? "done" : "verifying";
  }
  if (step === "market") {
    if (!ah.market_token_ok) return "pending";
    return liveConnected(ah) ? "done" : "verifying";
  }
  const s = steps[step] || {};
  if (s.ok) return "done";
  if (s.at) return "failed";
  return "pending";
}

function renderStepper(data, currentStep) {
  const stepper = document.getElementById("onboardingStepper");
  if (!stepper) return;
  for (const step of STEPPER_ORDER) {
    const li = stepper.querySelector(`li[data-step="${step}"]`);
    if (!li) continue;
    const status = stepStatus(step, data);
    const isCurrent = step === currentStep;
    li.dataset.status = status;
    li.classList.toggle("current", isCurrent && currentStep !== "done");
    li.classList.toggle("done", status === "done");
    li.classList.toggle("verifying", status === "verifying");
    li.classList.toggle("failed", status === "failed");
    const label = li.querySelector(".step-state");
    if (label) {
      label.textContent =
        status === "done"
          ? "done"
          : status === "verifying"
            ? "verifying"
            : status === "failed"
              ? "retry"
              : isCurrent
                ? "next"
                : "pending";
    }
  }
  // Mark "done" by adding `complete` to the whole stepper for styling.
  stepper.classList.toggle("complete", currentStep === "done");
}

function renderNextCta(data, currentStep, deps) {
  const titleEl = document.getElementById("onboardingNextTitle");
  const descEl = document.getElementById("onboardingNextDesc");
  const btn = document.getElementById("onboardingNextBtn");
  if (!titleEl || !descEl || !btn) return;
  const copy = STEPPER_COPY[currentStep] || STEPPER_COPY.account;
  titleEl.textContent = copy.title;
  descEl.textContent = copy.desc;
  const nextLabel = {
    account: "Connect account",
    market: "Connect market data",
    verify_token_health: "Verify tokens",
    test_scan: "Retry test scan",
    test_paper_order: "Retry paper check",
    done: "Connected",
  };
  btn.textContent = nextLabel[currentStep] || "Continue";

  const handler = actionForStep(currentStep, deps);
  // Replace listener (clone trick) so re-renders don't pile up listeners.
  const fresh = btn.cloneNode(true);
  btn.parentNode.replaceChild(fresh, btn);
  if (handler) {
    fresh.disabled = currentStep === "done";
    fresh.addEventListener("click", async (e) => {
      e.preventDefault();
      if (currentStep === "done") return;
      fresh.disabled = true;
      try {
        await handler();
      } finally {
        fresh.disabled = false;
      }
    });
  } else {
    fresh.disabled = true;
  }
}

export function renderOnboardingCards(data, { portalConfig = null } = {}) {
  const cards = document.getElementById("onboardingCards");
  if (!cards) return;
  if (!data) {
    cards.innerHTML = `${renderAuthBootstrapSection(portalConfig)}<p class="muted">Run the wizard or click individual steps above.</p>`;
    wireOnboardingCopyButtons(cards);
    return;
  }
  const steps = data.steps || {};
  let html = `${renderAuthBootstrapSection(portalConfig)}<div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 10px;">`;
  for (const [key, label] of Object.entries(STEP_NAMES)) {
    const step = steps[key] || {};
    const ok = Boolean(step.ok);
    const stepState = ok ? "ok" : step.at ? "fail" : "idle";
    const statusPill = ok
      ? '<span class="pill good small">Pass</span>'
      : step.at ? '<span class="pill bad small">Fail</span>' : '<span class="pill neutral small">Not run</span>';
    const fixPath = step.fix_path ? `<p class="muted" style="font-size: 0.78rem; margin: 6px 0 0;">${htmlText(step.fix_path)}</p>` : "";
    html += `<div class="onboarding-step-card" data-state="${stepState}" style="padding: 12px;">
      <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
        <strong style="font-size: 0.88rem;">${label}</strong>
        ${statusPill}
      </div>
      <p class="muted" style="font-size: 0.8rem; margin: 0;">${STEP_DESCS[key]}</p>
      ${fixPath}
    </div>`;
  }
  html += "</div>";
  const elapsed = data.elapsed_minutes;
  const done = data.completed_under_target;
  if (elapsed != null) {
    const mins = Number(elapsed);
    const elapsedLabel = !Number.isFinite(mins)
      ? String(elapsed)
      : mins >= 1440
        ? `${Math.round(mins / 1440)} days`
        : mins >= 120
          ? `${Math.round(mins / 60)} hours`
          : `${Math.round(mins)} min`;
    const fresh = Number.isFinite(mins) && mins < 1440;
    html += `<p class="muted" style="margin-top: 10px;">Elapsed: ${htmlText(elapsedLabel)}${done && fresh ? ' · <span class="pill good small">Under target</span>' : ""}</p>`;
  }
  cards.innerHTML = html;
  wireOnboardingCopyButtons(cards);
}

/**
 * Kick off the Schwab account OAuth flow. Exposed so the stepper CTA
 * and the legacy "Connect Schwab (account)" button share one path.
 */
function _flashOAuthError(title, message) {
  logEvent({ kind: "system", severity: "error", message });
  updateActionCenter({ title, message, severity: "error" });
  try { showToast(message, "error", 6000); } catch { /* ignore */ }
}

async function getSessionStatus() {
  try {
    const out = await fetch("/api/auth/session", {
      method: "GET",
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    });
    if (!out.ok) return { authenticated: false, email: "", emailVerified: false };
    const body = await out.json();
    const data = body?.data && typeof body.data === "object" ? body.data : {};
    const authenticated = Boolean(data.authenticated);
    // An authenticated session proves the email was verified — remember it so
    // we never re-prompt "Verify email" again on this browser.
    if (authenticated || data.email_verified) markEmailVerifiedOnce();
    return {
      authenticated,
      email: String(data.email || "").trim(),
      emailVerified: Boolean(data.email_verified) || authenticated,
    };
  } catch {
    return { authenticated: false, email: "", emailVerified: false };
  }
}

async function renderConnectAuthStatus() {
  const wrap = document.getElementById("connectAuthInline");
  const signedIn = document.getElementById("connectSignedInState");
  const signedOut = document.getElementById("connectSignedOutState");
  const who = document.getElementById("connectSignedInEmail");
  if (!wrap || !signedIn || !signedOut || !who) return;

  // Local / non-Supabase installs have no email step at all. Hide the whole
  // block so single-user users are never shown a confusing email prompt.
  if (!getSupabaseClient()) {
    wrap.classList.add("hidden");
    return;
  }
  wrap.classList.remove("hidden");

  const session = await getSessionStatus();
  renderAuthState(
    {
      signedOutEl: signedOut,
      signedInEl: signedIn,
      labelEl: who,
      statusEl: session.authenticated ? null : document.getElementById("connectVerifyStatus"),
    },
    {
      state: session.authenticated ? "signed-in" : "signed-out",
      email: session.email || "this session",
      verified: hasVerifiedEmailOnce(),
    },
  );
}

function _setVerifyStatusMessage(text) {
  const status = document.getElementById("connectVerifyStatus");
  if (!status) return;
  status.textContent = String(text || "").trim();
}

async function requestInlineEmailVerification() {
  const sb = getSupabaseClient();
  if (!sb) {
    _flashOAuthError(
      "Authentication required",
      "Email verification is required before connecting Schwab. Browser auth is not configured on this host.",
    );
    return false;
  }
  const input = document.getElementById("connectVerifyEmailInput");
  const cleanEmail = String(input?.value || "").trim();
  const result = await requestVerificationEmail({
    supabase: sb,
    email: cleanEmail,
    redirectTo: `${window.location.origin}/login`,
    verified: hasVerifiedEmailOnce(),
    onStatus: _setVerifyStatusMessage,
  });
  return result.ok;
}

function wireInlineAuthUi() {
  if (_authUiWired) return;
  _authUiWired = true;
  const verifyBtn = document.getElementById("connectVerifyEmailBtn");
  verifyBtn?.addEventListener("click", async () => {
    const ok = await requestInlineEmailVerification();
    if (ok) {
      showToast(hasVerifiedEmailOnce() ? "Sign-in link sent." : "Verification email sent.", "info", 4000);
    }
  });
  const accountBtn = document.getElementById("connectAccountBtn");
  accountBtn?.addEventListener("click", async () => {
    accountBtn.disabled = true;
    try {
      await triggerSchwabAccountOAuth();
    } finally {
      accountBtn.disabled = false;
    }
  });
  const marketBtn = document.getElementById("connectMarketBtn");
  marketBtn?.addEventListener("click", async () => {
    marketBtn.disabled = true;
    try {
      await triggerSchwabMarketOAuth();
    } finally {
      marketBtn.disabled = false;
    }
  });
  attachVerifyCooldownButton(verifyBtn, { label: authActionLabel });
}

async function ensureSessionForSchwabConnect() {
  // Local single-user installs authenticate Schwab OAuth via API key / loopback.
  if (!state.publicConfig?.saas_mode) {
    return true;
  }

  if (await ensureCookieAuthSession()) {
    await renderConnectAuthStatus();
    return true;
  }

  const sb = getSupabaseClient();
  if (!sb) {
    _flashOAuthError(
      "Authentication required",
      "Email verification is required before connecting Schwab. Browser auth is not configured on this host.",
    );
    return false;
  }

  try {
    const {
      data: { session },
    } = await sb.auth.getSession();
    if (session?.access_token) {
      // Treat an existing Supabase session as already-verified auth. We still
      // attempt to refresh the HttpOnly cookie bridge, but we don't block the
      // user on that probe because OAuth authorize-url calls can use Bearer.
      await createCookieAuthSession(session.access_token);
      await renderConnectAuthStatus();
      return true;
    }
  } catch {
    // fall through to OTP flow
  }

  await renderConnectAuthStatus();
  const signedOut = document.getElementById("connectSignedOutState");
  signedOut?.classList.remove("hidden");
  const input = document.getElementById("connectVerifyEmailInput");
  input?.focus();
  const returning = hasVerifiedEmailOnce();
  updateActionCenter({
    title: returning ? "Sign in required" : "Email verification required",
    message: returning
      ? "Sign in with the inline email form in Connect Schwab, then click Connect again."
      : "Verify with the inline email form in Connect Schwab, then click Connect again.",
    severity: "warn",
  });
  showToast(
    returning ? "Sign in via the Connect panel first." : "Verify your email in the Connect panel first.",
    "warn",
    4500,
  );
  return false;
}

export async function triggerSchwabAccountOAuth() {
  if (!(await ensureSessionForSchwabConnect())) return;
  if (!state.publicConfig?.schwab_oauth) {
    _flashOAuthError(
      "Schwab account OAuth not configured",
      "The server is missing SCHWAB_ACCOUNT_APP_KEY / SCHWAB_ACCOUNT_APP_SECRET. Set them in your hosting env and redeploy.",
    );
    return;
  }
  window.location.href = schwabAuthorizeStartUrl("account");
}

export async function triggerSchwabMarketOAuth() {
  if (!(await ensureSessionForSchwabConnect())) return;
  if (!state.publicConfig?.schwab_market_oauth) {
    _flashOAuthError(
      "Schwab market OAuth not configured",
      "The server is missing SCHWAB_MARKET_APP_KEY / SCHWAB_MARKET_APP_SECRET. Set them in your hosting env and redeploy.",
    );
    return;
  }
  window.location.href = schwabAuthorizeStartUrl("market");
}

export async function refreshOnboarding({ runLazyApi = async () => {} } = {}) {
  wireInlineAuthUi();
  await renderConnectAuthStatus();
  const meta = document.getElementById("onboardingMeta");
  if (meta) meta.textContent = "Loading onboarding status...";
  const out = await api.get("/api/onboarding/status");
  let portalConfig = null;
  try {
    const portalOut = await api.get("/api/oauth/schwab/portal-config");
    if (portalOut?.ok && portalOut?.data && typeof portalOut.data === "object") {
      portalConfig = portalOut.data;
    }
  } catch {
    portalConfig = null;
  }
  if (!portalConfig) {
    portalConfig = buildPortalConfigFallback();
  }
  const section = document.getElementById("onboardingSection");
  if (!meta) return;
  if (!out.ok) {
    renderOnboardingCards(null, { portalConfig });
    renderStepper({}, "account");
    renderNextCta({}, "account", {
      runLazyApi,
      runStep: runOnboardingStep,
      triggerAccountConnect: triggerSchwabAccountOAuth,
      triggerMarketConnect: triggerSchwabMarketOAuth,
    });
    meta.textContent = `Onboarding status failed: ${out.user_message || out.error}`;
    if (!meta.parentElement?.querySelector("[data-onboarding-retry]")) {
      const retryBtn = document.createElement("button");
      retryBtn.type = "button";
      retryBtn.className = "btn small secondary";
      retryBtn.setAttribute("data-onboarding-retry", "");
      retryBtn.style.marginLeft = "0.5rem";
      retryBtn.textContent = "Retry";
      retryBtn.addEventListener("click", () => void refreshOnboarding({ runLazyApi }));
      meta.insertAdjacentElement("afterend", retryBtn);
    }
    return;
  }
  document.querySelector("[data-onboarding-retry]")?.remove();
  state.onboarding = out.data;
  if (section) section.style.display = "block";
  const conn = out.data?.connection_status || (out.data?.schwab_linked ? "connected" : "disconnected");
  const ah = out.data?.api_health || {};
  const apiLine = ah.schwab_linked
    ? `API: market ${ah.market_token_ok ? "ok" : "—"} · account ${ah.account_token_ok ? "ok" : "—"} · quotes ${ah.quote_ok ? "ok" : "—"}`
    : "API: connect Schwab to probe tokens and quotes.";
  const haltLine = state.publicConfig.platform_live_trading_kill_switch ? " · Global operator halt: ON" : "";
  meta.textContent = `Connection: ${conn} · ${apiLine}${haltLine}`;

  // Reflect per-link status on the explicit direct-connect buttons so the
  // market step is obvious even after the account link completes.
  const accountBtn = document.getElementById("connectAccountBtn");
  if (accountBtn) accountBtn.textContent = ah.account_token_ok ? "Reconnect Account ✓" : "Connect Account";
  const marketBtn = document.getElementById("connectMarketBtn");
  if (marketBtn) marketBtn.textContent = ah.market_token_ok ? "Reconnect Market Data ✓" : "Connect Market Data";

  const currentStep = deriveCurrentStep(out.data);
  renderStepper(out.data, currentStep);
  renderNextCta(out.data, currentStep, {
    runLazyApi,
    runStep: runOnboardingStep,
    triggerAccountConnect: triggerSchwabAccountOAuth,
    triggerMarketConnect: triggerSchwabMarketOAuth,
  });
  renderOnboardingCards(out.data, { portalConfig });
}

export async function startOnboarding({ runLazyApi = async () => {} } = {}) {
  await runLazyApi("onboarding");
  const out = await api.post("/api/onboarding/start", {});
  if (!out.ok) {
    logEvent({ kind: "system", severity: "error", message: `Onboarding start failed: ${out.error}` });
    renderOnboardingCards(null);
    updateActionCenter({ title: "Schwab setup", message: out.error || "Could not start onboarding.", severity: "error" });
    return;
  }
  logEvent({ kind: "system", severity: "info", message: "Setup wizard started." });
  await refreshOnboarding({ runLazyApi });
}

export async function runOnboardingStep(step, { runLazyApi = async () => {} } = {}) {
  await runLazyApi("onboarding");
  const out = await api.post(`/api/onboarding/step/${step}`, {});
  if (!out.ok) {
    logEvent({ kind: "system", severity: "error", message: `Onboarding step failed: ${out.error}` });
    updateActionCenter({ title: "Schwab setup", message: out.error || `Step ${step} failed.`, severity: "error" });
    return;
  }
  logEvent({ kind: "system", severity: "info", message: `Onboarding step complete: ${step}.` });
  await refreshOnboarding({ runLazyApi });
}
