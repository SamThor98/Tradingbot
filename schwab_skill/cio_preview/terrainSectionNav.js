const GROUPS = [
  {
    label: "Macro rates",
    items: [
      { id: "researchMacroVerifiedStrip", label: "Verified macro prints" },
      { id: "researchMacroSourcesHost", label: "Rates, oil, and dollar" },
      { id: "researchTreasuryCurveHost", label: "Treasury yield curve" },
    ],
  },
  {
    label: "Labor",
    items: [
      { id: "researchLaborMacroHost", label: "BLS labor macro" },
      { id: "researchJoltsHost", label: "JOLTS openings, hires, quits" },
    ],
  },
  {
    label: "Inflation and consumption",
    items: [
      { id: "researchBeaPceHost", label: "BEA income, spending, PCE" },
      { id: "researchInflationCpiHost", label: "BLS CPI-U" },
      { id: "researchRetailSalesHost", label: "Census retail sales" },
      { id: "researchPpiMacroHost", label: "BLS PPI" },
    ],
  },
  {
    label: "Production and housing",
    items: [
      { id: "researchFedG17Host", label: "Fed G.17 production" },
      { id: "researchHousingRenderedHost", label: "Housing construction" },
    ],
  },
  {
    label: "Sector breadth",
    items: [{ id: "sector-breadth-card", label: "Current sector breadth" }],
  },
];

const SETTLE_MS = 2000;
let jumpGen = 0;
let jumpCleanup = null;

function terrainActive() {
  const tab = document.querySelector('[data-research-tab-btn="terrain"]');
  const section = document.getElementById("researchMarketTerrainSection");
  return tab?.getAttribute("aria-selected") === "true" && Boolean(section && !section.hidden);
}

function overlayOpen() {
  return Boolean(document.body.dataset.operatorOverlay);
}

function cancelJump() {
  jumpGen += 1;
  if (typeof jumpCleanup === "function") {
    jumpCleanup();
    jumpCleanup = null;
  }
}

function headingTarget(host) {
  if (!host) return null;
  const labelled = host.getAttribute("aria-labelledby");
  if (labelled) {
    const node = document.getElementById(labelled);
    if (node && host.contains(node)) return node;
  }
  return host.querySelector("h1, h2, h3") || host;
}

function jumpOffset(target) {
  const rect = target?.getBoundingClientRect?.();
  const sampleX = rect
    ? Math.min(window.innerWidth - 1, Math.max(0, rect.left + Math.min(24, Math.max(8, rect.width / 2))))
    : Math.min(window.innerWidth - 1, Math.max(0, window.innerWidth / 2));
  let offset = 0;
  const nodes = document.body ? document.body.querySelectorAll("*") : [];
  for (const el of nodes) {
    const position = getComputedStyle(el).position;
    if (position !== "sticky" && position !== "fixed") continue;
    const box = el.getBoundingClientRect();
    if (!(box.bottom > 0) || box.height <= 0 || box.width <= 0) continue;
    if (box.top >= window.innerHeight || box.bottom <= 0) continue;
    if (sampleX < box.left || sampleX > box.right) continue;
    if (box.top > 8) continue;
    offset = Math.max(offset, box.bottom);
  }
  return Math.ceil(offset + 16);
}

function maxScrollY() {
  return Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
}

function documentBottomConstrained(heading) {
  const headingDocTop = heading.getBoundingClientRect().top + window.scrollY;
  return headingDocTop - jumpOffset(heading) > maxScrollY() + 1;
}

function headingInUpperBand(heading) {
  const rect = heading.getBoundingClientRect();
  if (!(rect.height > 0)) return false;
  const topLimit = Math.max(jumpOffset(heading), 0);
  if (rect.top >= topLimit - 2 && rect.top <= topLimit + 28) return true;
  if (rect.top >= 0 && rect.top <= window.innerHeight * 0.42 && window.scrollY <= 1) return true;
  if (!documentBottomConstrained(heading)) return false;
  const atBottom = Math.abs(window.scrollY - maxScrollY()) <= 2;
  return atBottom && rect.top >= 0 && rect.bottom > 0 && rect.top < window.innerHeight;
}

let intendedScroll = null;

function scrollTarget(heading) {
  const top = Math.max(0, Math.round(heading.getBoundingClientRect().top + window.scrollY - jumpOffset(heading)));
  intendedScroll = top;
  window.scrollTo({ top, left: 0, behavior: "auto" });
}

function settleJump(id) {
  cancelJump();
  const gen = jumpGen;
  const started = performance.now();
  let userInterrupted = false;
  let applying = false;
  let programmaticScroll = false;
  const onUserIntent = (event) => {
    if (applying || gen !== jumpGen) return;
    if (event.type === "keydown") {
      const keys = ["Tab", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "PageUp", "PageDown", "Home", "End", " ", "Escape"];
      if (!keys.includes(event.key)) return;
    }
    userInterrupted = true;
    cancelJump();
  };
  const onScroll = () => {
    if (programmaticScroll || applying || gen !== jumpGen) return;
    if (intendedScroll != null && Math.abs(window.scrollY - intendedScroll) <= 2) return;
    userInterrupted = true;
    cancelJump();
  };
  const interval = window.setInterval(() => recheck(), 100);
  const timeout = window.setTimeout(() => finish(), SETTLE_MS);
  window.addEventListener("wheel", onUserIntent, { passive: true });
  window.addEventListener("touchmove", onUserIntent, { passive: true });
  window.addEventListener("pointerdown", onUserIntent, true);
  window.addEventListener("keydown", onUserIntent, true);
  window.addEventListener("scroll", onScroll, { passive: true });
  function cleanup() {
    window.clearInterval(interval);
    window.clearTimeout(timeout);
    window.removeEventListener("wheel", onUserIntent);
    window.removeEventListener("touchmove", onUserIntent);
    window.removeEventListener("pointerdown", onUserIntent, true);
    window.removeEventListener("keydown", onUserIntent, true);
    window.removeEventListener("scroll", onScroll);
  }
  function finish() {
    if (gen !== jumpGen) return;
    cleanup();
    if (jumpCleanup === cleanup) jumpCleanup = null;
  }
  function recheck() {
    if (gen !== jumpGen || userInterrupted) return;
    if (!terrainActive() || overlayOpen()) {
      finish();
      return;
    }
    if (performance.now() - started > SETTLE_MS) {
      finish();
      return;
    }
    const host = document.getElementById(id);
    if (!host || !host.isConnected || host.closest("[hidden]")) return;
    const heading = headingTarget(host);
    if (!heading) return;
    applying = true;
    if (!heading.hasAttribute("tabindex")) heading.setAttribute("tabindex", "-1");
    if (document.activeElement !== heading) heading.focus?.({ preventScroll: true });
    if (!headingInUpperBand(heading)) {
      programmaticScroll = true;
      scrollTarget(heading);
      window.setTimeout(() => {
        if (gen === jumpGen) programmaticScroll = false;
      }, 120);
    }
    applying = false;
  }
  jumpCleanup = cleanup;
  recheck();
}

function contentsRoot() {
  return document.getElementById("cioTerrainContents");
}

let lastSignature = "";
let rendering = false;

function contentsSignature() {
  return `${terrainActive() ? "1" : "0"}:${GROUPS.flatMap((group) => group.items.map((item) => (document.getElementById(item.id) ? item.id : ""))).join(",")}`;
}

function renderContents() {
  if (rendering) return;
  const root = contentsRoot();
  if (!root) return;
  rendering = true;
  try {
    renderContentsNow(root);
  } finally {
    rendering = false;
  }
}

function renderContentsNow(root) {
  const show = terrainActive();
  root.hidden = !show;
  if (!show) {
    cancelJump();
    lastSignature = contentsSignature();
    return;
  }
  const signature = contentsSignature();
  if (signature === lastSignature && root.querySelector("[data-terrain-jump]")) return;
  lastSignature = signature;
  const groups = root.querySelector(".cio-terrain-contents-groups");
  if (!groups) return;
  groups.innerHTML = GROUPS.map((group) => {
    const items = group.items
      .map((item) => {
        const present = Boolean(document.getElementById(item.id));
        return `<li><button type="button" class="cio-terrain-contents-jump" data-terrain-jump="${item.id}" ${present ? "" : "disabled"}>${item.label}</button></li>`;
      })
      .join("");
    return `<section class="cio-terrain-contents-group"><h3>${group.label}</h3><ul>${items}</ul></section>`;
  }).join("");
}

function bindContents() {
  const root = contentsRoot();
  if (!root || root.dataset.bound === "1") return;
  root.dataset.bound = "1";
  root.addEventListener("click", (event) => {
    const button = event.target?.closest?.("[data-terrain-jump]");
    if (!button || button.disabled) return;
    if (!terrainActive() || overlayOpen()) return;
    settleJump(button.getAttribute("data-terrain-jump") || "");
  });
}

function start() {
  bindContents();
  renderContents();
  const observer = new MutationObserver(() => renderContents());
  const section = document.getElementById("researchMarketTerrainSection");
  if (section) observer.observe(section, { childList: true, subtree: true });
  const tab = document.getElementById("cioPreviewTabTerrain");
  if (tab) observer.observe(tab, { attributes: true, attributeFilter: ["aria-selected"] });
  document.getElementById("researchTabNav")?.addEventListener("click", () => {
    window.setTimeout(renderContents, 0);
  });
}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
else start();
