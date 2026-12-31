/**
 * Panel help, glossary, and first-run thesis tour.
 *
 * Content lives in /static/help/help_content.json. When the sibling
 * platformHelp.js module is present, glossary popovers for [data-help-key]
 * are delegated to it so the desk does not grow a second glossary renderer.
 * Research and display only. Never claims a proven edge.
 */

export const HELP_CONTENT_URL = "/static/help/help_content.json";
export const TOUR_STORAGE_KEY = "tradingbot.helpContent.tourDismissed";
export const HELP_POPOVER_CLASS = "help-content-popover";
export const HELP_BUTTON_CLASS = "help-content-btn";
export const GLOSSARY_PANEL_ID = "helpContentGlossaryPanel";
export const TOUR_ROOT_ID = "helpContentTour";
export const REQUIRED_HELP_FIELDS = Object.freeze([
  "title",
  "purpose",
  "thesis_use",
  "colors_and_scores",
  "source_as_of",
]);
export const REQUIRED_GLOSSARY_KEYS = Object.freeze([
  "four_pillars",
  "catalyst_tiers",
  "inflection",
  "stage_2",
  "accumulation",
  "level_absorption",
  "r_multiple",
  "profit_factor",
  "holdout",
  "multiple_testing",
  "iwm_gate",
]);

let popoverSeq = 0;
let activePopover = null;
let boundDocument = null;
let loadedContent = null;
let platformHelpModule = null;
let tourIndex = 0;
let tourSteps = [];
let tourReturnFocus = null;

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function doc() {
  return globalThis.document || null;
}

function storageOrNull(storage) {
  if (storage) return storage;
  try {
    return globalThis.localStorage || null;
  } catch {
    return null;
  }
}

function setAttr(el, name, value) {
  if (!el) return;
  if (typeof el.setAttribute === "function") el.setAttribute(name, value);
  else el[name] = value;
}

function getAttr(el, name) {
  if (!el) return "";
  if (typeof el.getAttribute === "function") return el.getAttribute(name) || "";
  return el[name] || "";
}

function queryAll(root, selector) {
  if (!root || typeof root.querySelectorAll !== "function") return [];
  return Array.from(root.querySelectorAll(selector));
}

function queryOne(root, selector) {
  if (!root) return null;
  if (typeof root.querySelector === "function") return root.querySelector(selector);
  const all = queryAll(root, selector);
  return all[0] || null;
}

export function validateHelpContent(payload) {
  if (!payload || typeof payload !== "object") {
    throw new Error("help content must be an object");
  }
  if (payload.schema_version !== 1) {
    throw new Error("help content schema_version must be 1");
  }
  if (!payload.entries || typeof payload.entries !== "object") {
    throw new Error("help content entries missing");
  }
  if (!payload.glossary || typeof payload.glossary !== "object") {
    throw new Error("help content glossary missing");
  }
  if (!payload.tour || !Array.isArray(payload.tour.steps)) {
    throw new Error("help content tour missing");
  }
  for (const [key, entry] of Object.entries(payload.entries)) {
    for (const field of REQUIRED_HELP_FIELDS) {
      if (!entry || typeof entry[field] !== "string" || !entry[field].trim()) {
        throw new Error(`help entry ${key} missing ${field}`);
      }
    }
  }
  for (const key of REQUIRED_GLOSSARY_KEYS) {
    const term = payload.glossary[key];
    if (!term || !term.term || !term.definition) {
      throw new Error(`glossary missing ${key}`);
    }
  }
  return payload;
}

export function lookupHelpEntry(content, key) {
  const payload = content || loadedContent;
  if (!payload || !key) return null;
  if (payload.entries[key]) return payload.entries[key];
  const mapped = payload.module_map?.[key];
  if (mapped && payload.entries[mapped]) return payload.entries[mapped];
  return null;
}

export function renderHelpPopoverHtml(entry) {
  if (!entry) {
    return (
      `<p class="help-content-kicker">Help</p>` +
      `<p>No plain-language note is stored for this panel.</p>`
    );
  }
  return (
    `<p class="help-content-kicker">What this tells you</p>` +
    `<h3>${escapeHtml(entry.title)}</h3>` +
    `<p>${escapeHtml(entry.purpose)}</p>` +
    `<p><strong>How to use it in a thesis.</strong> ${escapeHtml(entry.thesis_use)}</p>` +
    `<p><strong>Colors and scores.</strong> ${escapeHtml(entry.colors_and_scores)}</p>` +
    `<p class="help-content-muted"><strong>Source and as-of.</strong> ${escapeHtml(entry.source_as_of)}</p>`
  );
}

export function renderGlossaryHtml(content) {
  const payload = content || loadedContent;
  const glossary = payload?.glossary || {};
  const keys = payload?.required_glossary_keys || REQUIRED_GLOSSARY_KEYS;
  const items = keys
    .map((key) => {
      const entry = glossary[key];
      if (!entry) return "";
      return (
        `<dt id="glossary-${escapeHtml(key)}">${escapeHtml(entry.term)}</dt>` +
        `<dd>${escapeHtml(entry.definition)} ` +
        `<span class="help-content-muted">${escapeHtml(entry.why_it_matters || "")}</span></dd>`
      );
    })
    .join("");
  const disclaimer = escapeHtml(payload?.disclaimer || "");
  return (
    `<section class="help-content-glossary" aria-labelledby="helpContentGlossaryTitle">` +
    `<h2 id="helpContentGlossaryTitle">Glossary</h2>` +
    `<p>${disclaimer}</p>` +
    `<dl>${items}</dl>` +
    `</section>`
  );
}

export function resolveTourSteps(steps, root) {
  const host = root || doc();
  const resolved = [];
  for (const step of steps || []) {
    const selectors = step.selectors || (step.selector ? [step.selector] : []);
    let target = null;
    let matched = "";
    for (const selector of selectors) {
      target = queryOne(host, selector);
      if (target) {
        matched = selector;
        break;
      }
    }
    if (!selectors.length || target) {
      resolved.push({ ...step, matchedSelector: matched, target });
    }
  }
  return resolved;
}

export function shouldShowTour(storage) {
  const store = storageOrNull(storage);
  if (!store || typeof store.getItem !== "function") return true;
  try {
    return store.getItem(TOUR_STORAGE_KEY) !== "1";
  } catch {
    return true;
  }
}

export function dismissTour(storage) {
  const store = storageOrNull(storage);
  if (!store || typeof store.setItem !== "function") return;
  try {
    store.setItem(TOUR_STORAGE_KEY, "1");
  } catch {
    // Private-mode storage failures should not block dismiss for this page view.
  }
}

async function readJsonFromDisk() {
  try {
    const fs = await import("node:fs");
    const path = await import("node:path");
    const url = await import("node:url");
    const here = path.dirname(url.fileURLToPath(import.meta.url));
    const filePath = path.join(here, "..", "help", "help_content.json");
    return JSON.parse(fs.readFileSync(filePath, "utf8"));
  } catch {
    return null;
  }
}

export async function loadHelpContent(options = {}) {
  if (options.content) {
    loadedContent = validateHelpContent(options.content);
    return loadedContent;
  }
  if (options.jsonText) {
    loadedContent = validateHelpContent(JSON.parse(options.jsonText));
    return loadedContent;
  }
  const fetchImpl = options.fetchImpl || globalThis.fetch;
  if (typeof fetchImpl === "function" && options.preferDisk !== true) {
    try {
      const response = await fetchImpl(options.url || HELP_CONTENT_URL);
      if (response && response.ok) {
        loadedContent = validateHelpContent(await response.json());
        return loadedContent;
      }
    } catch {
      // Fall through to disk for Node tests.
    }
  }
  const fromDisk = await readJsonFromDisk();
  if (!fromDisk) throw new Error("help content could not be loaded");
  loadedContent = validateHelpContent(fromDisk);
  return loadedContent;
}

export async function loadPlatformHelp() {
  if (platformHelpModule) return platformHelpModule;
  try {
    platformHelpModule = await import("./platformHelp.js" + new URL(import.meta.url).search);
    return platformHelpModule;
  } catch {
    platformHelpModule = null;
    return null;
  }
}

function closeActivePopover({ restoreFocus = false } = {}) {
  if (!activePopover) return;
  const { popover, trigger } = activePopover;
  if (popover && typeof popover.remove === "function") popover.remove();
  else if (popover?.parentNode?.removeChild) popover.parentNode.removeChild(popover);
  if (trigger) {
    setAttr(trigger, "aria-expanded", "false");
    if (typeof trigger.removeAttribute === "function") trigger.removeAttribute("aria-describedby");
  }
  activePopover = null;
  if (restoreFocus && trigger && typeof trigger.focus === "function") trigger.focus();
}

function onDocumentKeydown(event) {
  if (!event) return;
  if (event.key === "Escape") {
    if (activePopover) {
      event.preventDefault?.();
      closeActivePopover({ restoreFocus: true });
      return;
    }
    const tour = doc()?.getElementById?.(TOUR_ROOT_ID);
    if (tour && !tour.hidden) {
      event.preventDefault?.();
      closeHelpTour({ persist: false });
    }
  }
}

function onDocumentClick(event) {
  if (!activePopover || !event) return;
  const target = event.target;
  const { popover, trigger } = activePopover;
  if (trigger && (target === trigger || trigger.contains?.(target))) return;
  if (popover && (target === popover || popover.contains?.(target))) return;
  closeActivePopover({ restoreFocus: false });
}

function ensureDocumentListeners() {
  const documentRef = doc();
  if (!documentRef) return;
  if (boundDocument === documentRef) return;
  if (boundDocument && typeof boundDocument.removeEventListener === "function") {
    boundDocument.removeEventListener("keydown", onDocumentKeydown);
    boundDocument.removeEventListener("click", onDocumentClick, true);
  }
  boundDocument = documentRef;
  documentRef.addEventListener("keydown", onDocumentKeydown);
  documentRef.addEventListener("click", onDocumentClick, true);
}

function openPanelPopover(trigger) {
  const documentRef = doc();
  if (!documentRef || !trigger) return;
  if (activePopover && activePopover.trigger === trigger) {
    closeActivePopover({ restoreFocus: true });
    return;
  }
  closeActivePopover();
  const key = getAttr(trigger, "data-help-panel") || getAttr(trigger, "data-help-key");
  const entry = lookupHelpEntry(loadedContent, key);
  popoverSeq += 1;
  const popover = documentRef.createElement("div");
  const popoverId = `helpContentPopover${popoverSeq}`;
  popover.id = popoverId;
  popover.className = HELP_POPOVER_CLASS;
  setAttr(popover, "role", "tooltip");
  popover.innerHTML = renderHelpPopoverHtml(entry);
  const host = trigger.parentNode || documentRef.body;
  host.appendChild(popover);
  setAttr(trigger, "aria-expanded", "true");
  setAttr(trigger, "aria-describedby", popoverId);
  if (!getAttr(trigger, "aria-controls")) setAttr(trigger, "aria-controls", popoverId);
  activePopover = { popover, trigger };
}

function onTriggerClick(event) {
  const trigger = event?.currentTarget || event?.target;
  if (!trigger) return;
  event.preventDefault?.();
  openPanelPopover(trigger);
}

function onTriggerKeydown(event) {
  if (!event) return;
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault?.();
    openPanelPopover(event.currentTarget || event.target);
  }
}

function bindTrigger(trigger) {
  if (!trigger || getAttr(trigger, "data-help-content-bound") === "1") return;
  setAttr(trigger, "data-help-content-bound", "1");
  if (!getAttr(trigger, "aria-expanded")) setAttr(trigger, "aria-expanded", "false");
  if (trigger.tagName !== "BUTTON" && !getAttr(trigger, "role")) setAttr(trigger, "role", "button");
  if (trigger.tagName !== "BUTTON" && trigger.tabIndex < 0) trigger.tabIndex = 0;
  trigger.addEventListener("click", onTriggerClick);
  trigger.addEventListener("keydown", onTriggerKeydown);
}

function ensureHelpButton(host, panelId, title) {
  const documentRef = doc();
  if (!documentRef || !host) return null;
  const existing = queryOne(host, `[data-help-panel="${panelId}"]`);
  if (existing) {
    bindTrigger(existing);
    return existing;
  }
  const button = documentRef.createElement("button");
  button.type = "button";
  button.className = HELP_BUTTON_CLASS;
  button.textContent = "Help";
  setAttr(button, "data-help-panel", panelId);
  setAttr(button, "aria-expanded", "false");
  setAttr(button, "aria-label", `Help: ${title || panelId}`);
  const heading = queryOne(host, "h2") || queryOne(host, "h3") || host;
  if (heading && heading !== host && typeof heading.appendChild === "function") heading.appendChild(button);
  else host.appendChild(button);
  bindTrigger(button);
  return button;
}

export function installHelpTooltips(rootEl, content) {
  const documentRef = doc();
  const root = rootEl || documentRef;
  const payload = content || loadedContent;
  if (!root || !payload) return () => {};
  ensureDocumentListeners();
  const panelIds = Object.keys(payload.entries).filter((key) => {
    const kind = payload.entries[key]?.kind;
    return kind === "panel" || kind === "screen";
  });
  for (const panelId of panelIds) {
    const host = documentRef?.getElementById?.(panelId) || queryOne(root, `#${panelId}`);
    if (!host) continue;
    ensureHelpButton(host, panelId, payload.entries[panelId].title);
  }
  for (const trigger of queryAll(root, "[data-help-panel]")) {
    bindTrigger(trigger);
  }
  return function uninstallHelpTooltips() {
    closeActivePopover();
  };
}

export function mountGlossaryPanel(rootEl, content) {
  const documentRef = doc();
  const root = rootEl || documentRef;
  if (!documentRef || !root) return null;
  let host =
    documentRef.getElementById?.(GLOSSARY_PANEL_ID) ||
    queryOne(root, "[data-help-glossary-host]") ||
    queryOne(root, `#${GLOSSARY_PANEL_ID}`);
  if (!host) {
    host = documentRef.createElement("div");
    host.id = GLOSSARY_PANEL_ID;
    documentRef.body.appendChild(host);
  }
  host.innerHTML = renderGlossaryHtml(content || loadedContent);
  return host;
}

function clearTourHighlight() {
  const documentRef = doc();
  if (!documentRef) return;
  for (const node of queryAll(documentRef, ".help-content-tour-target")) {
    node.classList?.remove?.("help-content-tour-target");
  }
}

function ensureTourRoot() {
  const documentRef = doc();
  if (!documentRef) return null;
  let root = documentRef.getElementById(TOUR_ROOT_ID);
  if (!root) {
    root = documentRef.createElement("div");
    root.id = TOUR_ROOT_ID;
    root.className = "help-content-tour";
    setAttr(root, "role", "dialog");
    setAttr(root, "aria-modal", "false");
    setAttr(root, "aria-labelledby", "helpContentTourTitle");
    root.hidden = true;
    documentRef.body.appendChild(root);
  }
  return root;
}

function paintTour() {
  const root = ensureTourRoot();
  if (!root) return null;
  const step = tourSteps[tourIndex];
  if (!step) {
    closeHelpTour({ persist: true });
    return null;
  }
  clearTourHighlight();
  if (step.target?.classList?.add) step.target.classList.add("help-content-tour-target");
  if (step.target && typeof step.target.scrollIntoView === "function") {
    step.target.scrollIntoView({ block: "nearest" });
  }
  const lead = loadedContent?.tour?.lead || "";
  root.innerHTML =
    `<div class="help-content-tour-card">` +
    `<p class="help-content-kicker">Step ${tourIndex + 1} of ${tourSteps.length}</p>` +
    `<h2 id="helpContentTourTitle">${escapeHtml(step.title)}</h2>` +
    `<p>${escapeHtml(step.body)}</p>` +
    `<p class="help-content-muted">${escapeHtml(lead)}</p>` +
    `<div class="help-content-tour-actions">` +
    `<button type="button" data-help-tour="back">Back</button>` +
    `<button type="button" data-help-tour="next">${tourIndex + 1 === tourSteps.length ? "Finish" : "Next"}</button>` +
    `<button type="button" data-help-tour="dismiss">Dismiss and remember</button>` +
    `</div></div>`;
  root.hidden = false;
  for (const button of queryAll(root, "[data-help-tour]")) {
    button.addEventListener("click", () => {
      const action = getAttr(button, "data-help-tour");
      if (action === "back") {
        tourIndex = Math.max(0, tourIndex - 1);
        paintTour();
      } else if (action === "next") {
        if (tourIndex + 1 >= tourSteps.length) closeHelpTour({ persist: true });
        else {
          tourIndex += 1;
          paintTour();
        }
      } else {
        closeHelpTour({ persist: true });
      }
    });
  }
  const nextBtn = queryOne(root, "[data-help-tour='next']") || queryAll(root, "[data-help-tour]")[1];
  if (nextBtn && typeof nextBtn.focus === "function") nextBtn.focus();
  return root;
}

export function startHelpTour(options = {}) {
  const documentRef = doc();
  if (!documentRef) return null;
  ensureDocumentListeners();
  const payload = options.content || loadedContent;
  const steps = resolveTourSteps(payload?.tour?.steps || [], options.root || documentRef);
  if (!steps.length) return null;
  tourSteps = steps;
  tourIndex = 0;
  tourReturnFocus = documentRef.activeElement || null;
  return paintTour();
}

export function closeHelpTour({ persist = true } = {}) {
  const documentRef = doc();
  const root = documentRef?.getElementById?.(TOUR_ROOT_ID);
  if (root) root.hidden = true;
  clearTourHighlight();
  if (persist) dismissTour();
  if (tourReturnFocus && typeof tourReturnFocus.focus === "function") tourReturnFocus.focus();
  tourReturnFocus = null;
}

export function closeHelpPopovers() {
  closeActivePopover({ restoreFocus: false });
}

/**
 * Install panel help, glossary, and (when platformHelp is absent) the tour.
 *
 * @param {ParentNode | Document | null | undefined} rootEl
 * @param {{ content?: object, startTour?: boolean, mountGlossary?: boolean }} [options]
 */
export async function installHelpContent(rootEl, options = {}) {
  const payload = options.content ? validateHelpContent(options.content) : await loadHelpContent(options);
  loadedContent = payload;
  const platformHelp = await loadPlatformHelp();
  if (platformHelp && typeof platformHelp.installHelpPopovers === "function") {
    platformHelp.installHelpPopovers(rootEl || doc());
  }
  installHelpTooltips(rootEl, payload);
  if (options.mountGlossary !== false) mountGlossaryPanel(rootEl, payload);
  const platformTourPresent = Boolean(platformHelp && typeof platformHelp.openOnboardingGuide === "function");
  const shouldStart =
    options.startTour === true || (options.startTour !== false && !platformTourPresent && shouldShowTour());
  if (shouldStart) startHelpTour({ content: payload, root: rootEl || doc() });
  return {
    content: payload,
    platformHelpPresent: Boolean(platformHelp),
    uninstall: () => {
      closeHelpPopovers();
      closeHelpTour({ persist: false });
    },
  };
}

export function getLoadedHelpContent() {
  return loadedContent;
}
