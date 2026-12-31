/**
 * Alpha disposition host inside Research > Foundations.
 *
 * Mounting never fetches: the operator loads the evidence with the button. The
 * host is not mounted for SaaS tenants, because they have no such route.
 */

import { api } from "../modules/api.js";
import { deskAsOf } from "../modules/deskAsOf.js";
import { state } from "../modules/state.js";
import {
  ALPHA_DISPOSITION_CSS_HREF,
  alphaDispositionPath,
  alphaDispositionUnavailableHtml,
  classifyAlphaDispositionPayload,
  researchAlphaDispositionHtml,
} from "../modules/researchAlphaDisposition.js";

const SECTION_ID = "researchFoundationsSection";
const HOST_ID = "researchAlphaDispositionHost";
const BODY_ID = "researchAlphaDispositionBody";
const LOAD_ID = "researchAlphaDispositionLoad";

const INTRO_HTML = `<p class="muted">See which alpha candidates were rejected, blocked, or never measured, and why.</p>`;

let _gen = 0;
let _shownAsOf = "";

function ensureCss() {
  if (document.querySelector('link[data-research-alpha-disposition-css="1"]')) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = ALPHA_DISPOSITION_CSS_HREF;
  link.setAttribute("data-research-alpha-disposition-css", "1");
  document.head?.appendChild(link);
}

/** Add the host once, beside the Foundations body so its re-renders keep it. */
export function mountAlphaDispositionHost() {
  if (state.publicConfig?.saas_mode) return;
  const section = document.getElementById(SECTION_ID);
  if (!section) return;
  if (document.getElementById(HOST_ID)) {
    if (_shownAsOf !== deskAsOf()) resetForNewCutoff();
    return;
  }
  ensureCss();
  section.insertAdjacentHTML(
    "beforeend",
    `<section id="${HOST_ID}" class="rad-host" aria-labelledby="researchAlphaDispositionHeading">
      <header>
        <h3 id="researchAlphaDispositionHeading">Alpha candidate dispositions</h3>
        <button type="button" class="btn small secondary" id="${LOAD_ID}">Load evidence</button>
      </header>
      <div id="${BODY_ID}" aria-live="polite">${INTRO_HTML}</div>
    </section>`,
  );
  document.getElementById(LOAD_ID)?.addEventListener("click", () => {
    void loadAlphaDisposition();
  });
}

/** Evidence loaded under another cutoff must not stay on screen. */
function resetForNewCutoff() {
  _gen += 1;
  _shownAsOf = deskAsOf();
  const body = document.getElementById(BODY_ID);
  if (body) body.innerHTML = INTRO_HTML;
}

export async function loadAlphaDisposition() {
  const body = document.getElementById(BODY_ID);
  if (!body) return null;
  const gen = ++_gen;
  _shownAsOf = deskAsOf();
  body.innerHTML = `<p class="muted" role="status">Loading candidate dispositions.</p>`;
  let out;
  try {
    out = await api.get(alphaDispositionPath(_shownAsOf), { timeoutMs: 60000 });
  } catch {
    out = { ok: false, error: "Request failed." };
  }
  if (gen !== _gen) return null;
  const button = document.getElementById(LOAD_ID);
  if (button) button.textContent = "Reload evidence";
  if (!out?.ok) {
    const reason =
      out?.status === 404
        ? "This dashboard backend does not serve candidate dispositions."
        : out?.user_message || out?.error || "Request failed.";
    body.innerHTML = alphaDispositionUnavailableHtml(reason);
    return null;
  }
  body.innerHTML = researchAlphaDispositionHtml(out.data);
  return classifyAlphaDispositionPayload(out.data).ok ? out.data : null;
}
