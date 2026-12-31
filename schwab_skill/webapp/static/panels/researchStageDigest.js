/**
 * Mounts the weekly stage view (Following tab) and the alpha digest (Edge tab).
 * Each mount appends one host to a tab body the Research Desk panel owns.
 */

import { api } from "../modules/api.js";
import { withDeskAsOf } from "../modules/deskAsOf.js";
import { ALPHA_DIGEST_PATH, alphaDigestHtml } from "../modules/researchAlphaDigest.js";
import {
  RESEARCH_STAGE_DIGEST_CSS_HREF,
  bindWeeklyStage,
  weeklyStageHtml,
  weeklyStagePath,
} from "../modules/researchWeeklyStage.js";

const OLD_BACKEND = "This dashboard backend does not serve this view yet. Restart it on the current code to load it.";

let _stageGen = 0;
let _stageView = null;
let _stageGroupKey = "";
let _stageDeskCutoff = "";
let _stageUi = { scope: "saved", asOf: "", filter: "all" };
let _digestGen = 0;

function ensureCss() {
  if (document.querySelector('link[data-research-stage-digest-css="1"]')) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = RESEARCH_STAGE_DIGEST_CSS_HREF;
  link.setAttribute("data-research-stage-digest-css", "1");
  document.head?.appendChild(link);
}

function ensureHost(body, id, position) {
  let hostEl = body.querySelector(`#${id}`);
  if (!hostEl) {
    body.insertAdjacentHTML(position, `<div id="${id}"></div>`);
    hostEl = body.querySelector(`#${id}`);
  }
  return hostEl;
}

/** Identifies the names a group view was loaded for. */
function groupKey(group) {
  return group ? JSON.stringify([group.name, group.tickers]) : "";
}

/** One GET, reduced to what the renderers show. */
async function readView(path) {
  let out;
  try {
    out = await api.get(path, { timeoutMs: 60000 });
  } catch {
    out = null;
  }
  if (out?.status === 404) return { error: OLD_BACKEND };
  if (!out?.ok) return { error: out?.user_message || out?.error || "Request failed." };
  return { payload: out.data };
}

/**
 * getGroup returns the selected browser group as { name, tickers }, or null.
 * bindTickers wires the ticker buttons to the Company tab.
 * deskCutoff is the desk as-of date. The view never reads past it.
 */
export function mountWeeklyStage(body, { deskCutoff = "", getGroup = () => null, bindTickers = () => {} } = {}) {
  if (!body) return null;
  ensureCss();
  if (deskCutoff !== _stageDeskCutoff) {
    _stageDeskCutoff = deskCutoff;
    _stageGen += 1;
    _stageView = null;
    _stageUi = { ..._stageUi, asOf: deskCutoff };
  }
  const paint = () => {
    const hostEl = ensureHost(body, "researchWeeklyStageHost", "beforeend");
    if (!hostEl) return;
    hostEl.innerHTML = weeklyStageHtml(_stageView || { loading: true }, { ..._stageUi, group: getGroup() });
    bindTickers(hostEl);
    bindWeeklyStage(hostEl, {
      onLoad({ scope, asOf }) {
        const pastCutoff = _stageDeskCutoff && (!asOf || asOf > _stageDeskCutoff);
        _stageUi = { ..._stageUi, scope, asOf: pastCutoff ? _stageDeskCutoff : asOf };
        void load();
      },
      onFilter(filter) {
        _stageUi = { ..._stageUi, filter };
        paint();
        hostEl.querySelector("[data-weekly-stage-filter]")?.focus();
      },
    });
  };
  const load = async () => {
    const gen = ++_stageGen;
    const group = _stageUi.scope === "group" ? getGroup() : null;
    if (!group) _stageUi = { ..._stageUi, scope: "saved" };
    _stageGroupKey = groupKey(group);
    const path = weeklyStagePath({ tickers: group ? group.tickers : null, asOf: _stageUi.asOf });
    _stageView = { loading: true };
    paint();
    const view = path ? await readView(path) : { error: "Enter a valid date and at least one valid ticker." };
    if (gen !== _stageGen) return;
    _stageView = view;
    paint();
  };
  // Following re-renders on its own timer. Weekly closes do not move that often,
  // so repaint what is loaded and leave rereading the cache to the Load button.
  // Rows loaded for another group must not appear under the group selected now.
  const sameNames = _stageUi.scope !== "group" || groupKey(getGroup()) === _stageGroupKey;
  if (_stageView && !_stageView.error && sameNames) {
    paint();
    return Promise.resolve();
  }
  return load();
}

export async function mountAlphaDigest(body, { deskCutoff = "" } = {}) {
  if (!body) return;
  ensureCss();
  const gen = ++_digestGen;
  const paint = (view) => {
    const hostEl = ensureHost(body, "researchAlphaDigestHost", "afterbegin");
    if (hostEl) hostEl.innerHTML = alphaDigestHtml(view);
  };
  paint({ loading: true });
  const view = await readView(withDeskAsOf(ALPHA_DIGEST_PATH, deskCutoff));
  if (gen !== _digestGen) return;
  const sealed = String(view.payload?.as_of || "");
  if (deskCutoff && sealed && sealed > deskCutoff) {
    paint({ error: `Withheld: this digest is dated ${sealed}, which is not on or before the selected as-of date ${deskCutoff}.` });
    return;
  }
  paint(view);
}
