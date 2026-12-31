/**
 * Cold Research deep-link canonicalization.
 * Offline router contract only. No network, no dashboard reload, no app.js edits.
 */

import test from "node:test";
import assert from "node:assert/strict";

import {
  RESEARCH_CANONICAL_SECTION_IDS,
  SECTION_ALIASES,
  applyQuerySectionDeepLink,
  canonicalizeResearchDeepLink,
  handleRouteHash,
  installRouter,
  resolveResearchCanonicalId,
} from "../../webapp/static/modules/router.js";

const RESEARCH_HOSTS = [
  ["edge", "researchEdgeSection"],
  ["research-edge", "researchEdgeSection"],
  ["drivers", "researchDriverStudiesSection"],
  ["driver-studies", "researchDriverStudiesSection"],
  ["foundations", "researchFoundationsSection"],
  ["research-foundations", "researchFoundationsSection"],
  ["sources", "researchSourceCoverageSection"],
  ["data-sources", "researchSourceCoverageSection"],
  ["source-coverage", "researchSourceCoverageSection"],
  ["terrain", "researchMarketTerrainSection"],
  ["market-sandbox", "researchMarketTerrainSection"],
  ["research-terrain", "researchMarketTerrainSection"],
  ["valuation", "researchValuationWorkbookSection"],
  ["valuation-workbooks", "researchValuationWorkbookSection"],
  ["research-valuation", "researchValuationWorkbookSection"],
];

function classList(initial = []) {
  const set = new Set(initial);
  return {
    contains: (name) => set.has(name),
    add: (name) => set.add(name),
    remove: (name) => set.delete(name),
    toggle(name, force) {
      if (force === true) set.add(name);
      else if (force === false) set.delete(name);
      else if (set.has(name)) set.delete(name);
      else set.add(name);
    },
  };
}

function installWindow({
  href,
  ids,
  screenClass = "",
  shortcutSwitches = false,
  buttonResetsHash = false,
} = {}) {
  const originalWindow = globalThis.window;
  const originalDocument = globalThis.document;
  const originalLocalStorage = globalThis.localStorage;
  const listeners = new Map();
  const replaceStateCalls = [];
  const dispatched = [];
  const location = {
    href,
    pathname: "/",
    search: "",
    hash: "",
  };

  function syncFromHref() {
    const parsed = new URL(location.href);
    location.pathname = parsed.pathname;
    location.search = parsed.search;
    location.hash = parsed.hash;
  }
  syncFromHref();

  const elements = new Map(
    ids.map((id) => [
      id,
      {
        id,
        tagName: "SECTION",
        isConnected: true,
        parentElement: null,
        classList: classList(),
        querySelector: () => null,
        getBoundingClientRect: () => ({ top: 80 }),
        scrollIntoView() {},
      },
    ]),
  );

  const body = {
    classList: classList(screenClass ? [screenClass] : []),
    dataset: {},
  };

  const researchButton = {
    click() {
      dispatched.push("research-button");
      body.classList.add("ui-screen-research");
      body.classList.remove("ui-screen-operations");
      if (buttonResetsHash) {
        location.hash = "";
        location.href = new URL(`${location.pathname}${location.search}`, location.href).href;
        syncFromHref();
      }
    },
  };

  const document = {
    body,
    getElementById: (id) => elements.get(id) || null,
    querySelector: (sel) =>
      sel === '.screen-switch-btn[data-screen-mode="research"]' ? researchButton : null,
    querySelectorAll: () => [],
    dispatchEvent(event) {
      dispatched.push(event);
      if (shortcutSwitches && event?.key === "2" && event?.ctrlKey) {
        body.classList.remove("ui-screen-operations");
        body.classList.add("ui-screen-research");
      }
      return true;
    },
  };

  const window = {
    location,
    document,
    history: {
      state: {},
      replaceState(_state, _title, url) {
        replaceStateCalls.push(String(url));
        location.href = new URL(String(url), location.href).href;
        syncFromHref();
      },
    },
    addEventListener(type, fn) {
      const list = listeners.get(type) || [];
      list.push(fn);
      listeners.set(type, list);
    },
    removeEventListener(type, fn) {
      listeners.set(
        type,
        (listeners.get(type) || []).filter((item) => item !== fn),
      );
    },
    dispatchEvent(event) {
      dispatched.push(event);
      return true;
    },
    requestAnimationFrame: (cb) => cb(),
    setTimeout: (cb) => {
      cb();
      return 0;
    },
    matchMedia: () => ({ matches: true }),
    scrollTo() {},
    scrollY: 0,
  };

  globalThis.window = window;
  globalThis.document = document;
  globalThis.localStorage = {
    getItem: () => null,
    setItem() {},
  };

  return {
    window,
    document,
    location,
    replaceStateCalls,
    dispatched,
    restore() {
      globalThis.window = originalWindow;
      globalThis.document = originalDocument;
      globalThis.localStorage = originalLocalStorage;
    },
    fireHashChange() {
      for (const fn of listeners.get("hashchange") || []) fn();
    },
  };
}

test("explicit Research aliases resolve only through the canonical map", () => {
  for (const [alias, id] of RESEARCH_HOSTS) {
    assert.equal(SECTION_ALIASES[alias], id, alias);
    assert.equal(resolveResearchCanonicalId(alias), id, alias);
    assert.equal(resolveResearchCanonicalId(id), id, id);
  }
  assert.equal(resolveResearchCanonicalId("scan"), "");
  assert.equal(resolveResearchCanonicalId("pendingSection"), "");
  assert.equal(resolveResearchCanonicalId("library"), "");
  assert.equal(RESEARCH_CANONICAL_SECTION_IDS.includes("researchEdgeSection"), true);
  assert.equal(RESEARCH_CANONICAL_SECTION_IDS.includes("researchDriverStudiesSection"), true);
  assert.equal(RESEARCH_CANONICAL_SECTION_IDS.includes("researchFoundationsSection"), true);
  assert.equal(RESEARCH_CANONICAL_SECTION_IDS.includes("researchSourceCoverageSection"), true);
  assert.equal(RESEARCH_CANONICAL_SECTION_IDS.includes("researchMarketTerrainSection"), true);
  assert.equal(RESEARCH_CANONICAL_SECTION_IDS.includes("researchValuationWorkbookSection"), true);
});

test("cold ?section= Research aliases canonicalize to ?screen=research and keep other params", () => {
  for (const [alias, id] of RESEARCH_HOSTS) {
    const env = installWindow({
      href: `https://app.example/?ticker=AAPL&section=${alias}&lane=ready`,
      ids: [id],
    });
    try {
      const resolved = canonicalizeResearchDeepLink();
      assert.equal(resolved, id, alias);
      assert.equal(env.location.search.includes("screen=research"), true, alias);
      assert.equal(env.location.search.includes("ticker=AAPL"), true, alias);
      assert.equal(env.location.search.includes("lane=ready"), true, alias);
      assert.equal(env.location.search.includes("section="), false, alias);
      assert.equal(env.location.hash, `#${id}`, alias);
    } finally {
      env.restore();
    }
  }
});

test("cold Research hashes canonicalize before screen inference", () => {
  const env = installWindow({
    href: "https://app.example/#researchDriverStudiesSection",
    ids: ["researchDriverStudiesSection"],
  });
  try {
    assert.equal(canonicalizeResearchDeepLink(), "researchDriverStudiesSection");
    assert.equal(env.location.search, "?screen=research");
    assert.equal(env.location.hash, "#researchDriverStudiesSection");
    const again = canonicalizeResearchDeepLink();
    assert.equal(again, "researchDriverStudiesSection");
    assert.equal(env.replaceStateCalls.length, 1);
  } finally {
    env.restore();
  }
});

test("applyQuerySectionDeepLink writes Research screen for new hosts and Edge", () => {
  const env = installWindow({
    href: "https://app.example/?section=foundations&ticker=MSFT",
    ids: ["researchFoundationsSection"],
  });
  try {
    assert.equal(applyQuerySectionDeepLink(), "researchFoundationsSection");
    assert.match(env.replaceStateCalls.at(-1), /screen=research/);
    assert.match(env.replaceStateCalls.at(-1), /ticker=MSFT/);
    assert.match(env.replaceStateCalls.at(-1), /#researchFoundationsSection$/);
  } finally {
    env.restore();
  }
});

test("unrelated section aliases keep their route semantics", () => {
  const env = installWindow({
    href: "https://app.example/?screen=operations&section=scan",
    ids: ["scanSection"],
  });
  try {
    assert.equal(canonicalizeResearchDeepLink(), "");
    assert.equal(applyQuerySectionDeepLink(), "scanSection");
    assert.equal(env.location.search.includes("screen=operations"), true);
    assert.equal(env.location.search.includes("screen=research"), false);
    assert.equal(env.location.hash, "#scanSection");
  } finally {
    env.restore();
  }
});

test("OAuth and magic-link hashes stay intact during Research canonicalization", () => {
  const env = installWindow({
    href: "https://app.example/?section=drivers#access_token=tok&type=magiclink",
    ids: ["researchDriverStudiesSection"],
  });
  try {
    assert.equal(canonicalizeResearchDeepLink(), "");
    assert.equal(applyQuerySectionDeepLink(), "");
    assert.equal(env.location.hash, "#access_token=tok&type=magiclink");
    assert.equal(env.location.search.includes("section="), false);
    assert.doesNotMatch(env.location.hash, /researchDriverStudiesSection/);
  } finally {
    env.restore();
  }
});

test("installRouter canonicalizes Research hashes before app screen inference", () => {
  const env = installWindow({
    href: "https://app.example/?section=data-sources",
    ids: ["researchSourceCoverageSection"],
  });
  try {
    const uninstall = installRouter();
    assert.equal(env.location.search.includes("screen=research"), true);
    assert.equal(env.location.hash, "#researchSourceCoverageSection");
    uninstall();
  } finally {
    env.restore();
  }
});

test("post-init Research hash uses the safe shortcut and keeps the canonical hash", () => {
  const env = installWindow({
    href: "https://app.example/?screen=operations#researchFoundationsSection",
    ids: ["researchFoundationsSection"],
    screenClass: "ui-screen-operations",
    shortcutSwitches: true,
  });
  try {
    handleRouteHash();
    assert.equal(env.document.body.classList.contains("ui-screen-research"), true);
    assert.equal(env.location.hash, "#researchFoundationsSection");
    assert.equal(env.location.search.includes("screen=research"), true);
    const clicks = env.dispatched.filter((item) => item === "research-button").length;
    handleRouteHash();
    assert.equal(env.dispatched.filter((item) => item === "research-button").length, clicks);
    assert.equal(env.location.hash, "#researchFoundationsSection");
  } finally {
    env.restore();
  }
});

test("Research tab button fallback restores the canonical hash after a reset click", () => {
  const env = installWindow({
    href: "https://app.example/?screen=operations#researchSourceCoverageSection",
    ids: ["researchSourceCoverageSection"],
    screenClass: "ui-screen-operations",
    shortcutSwitches: false,
    buttonResetsHash: true,
  });
  try {
    handleRouteHash();
    assert.equal(env.dispatched.includes("research-button"), true);
    assert.equal(env.document.body.classList.contains("ui-screen-research"), true);
    assert.equal(env.location.hash, "#researchSourceCoverageSection");
    assert.equal(env.location.search.includes("screen=research"), true);
    handleRouteHash();
    assert.equal(env.location.hash, "#researchSourceCoverageSection");
  } finally {
    env.restore();
  }
});
