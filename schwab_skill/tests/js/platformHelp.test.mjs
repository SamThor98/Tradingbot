import test from "node:test";
import assert from "node:assert/strict";

class FakeClassList {
  constructor(owner) {
    this.owner = owner;
    this.tokens = new Set();
  }
  add(name) {
    this.tokens.add(name);
    this.owner.className = [...this.tokens].join(" ");
  }
  remove(name) {
    this.tokens.delete(name);
    this.owner.className = [...this.tokens].join(" ");
  }
  contains(name) {
    return this.tokens.has(name);
  }
}

class FakeElement {
  constructor(tagName, doc) {
    this.tagName = String(tagName || "div").toUpperCase();
    this.ownerDocument = doc;
    this.children = [];
    this.parentNode = null;
    this.attributes = {};
    this.listeners = {};
    this.classList = new FakeClassList(this);
    this.className = "";
    this.hidden = false;
    this._id = "";
    this.innerHTML = "";
    this.tabIndex = this.tagName === "BUTTON" ? 0 : -1;
    this.style = {};
  }
  get id() {
    return this._id;
  }
  set id(value) {
    this._id = String(value || "");
    this.attributes.id = this._id;
    this.ownerDocument._indexId(this);
  }
  setAttribute(name, value) {
    this.attributes[name] = String(value);
    if (name === "id") this.id = String(value);
  }
  getAttribute(name) {
    if (name === "id") return this.id || this.attributes.id || null;
    return Object.prototype.hasOwnProperty.call(this.attributes, name) ? this.attributes[name] : null;
  }
  removeAttribute(name) {
    delete this.attributes[name];
  }
  appendChild(child) {
    child.parentNode = this;
    this.children.push(child);
    this.ownerDocument._indexTree(child);
    return child;
  }
  removeChild(child) {
    this.children = this.children.filter((node) => node !== child);
    child.parentNode = null;
    if (child.id) this.ownerDocument.ids.delete(child.id);
    return child;
  }
  remove() {
    this.parentNode?.removeChild(this);
  }
  addEventListener(type, handler) {
    (this.listeners[type] ||= []).push(handler);
  }
  removeEventListener(type, handler) {
    this.listeners[type] = (this.listeners[type] || []).filter((fn) => fn !== handler);
  }
  dispatchEvent(event) {
    const payload = event || {};
    payload.target = payload.target || this;
    payload.currentTarget = this;
    payload.preventDefault = payload.preventDefault || (() => {});
    for (const handler of this.listeners[payload.type] || []) handler(payload);
    if (payload.bubbles && this.parentNode) this.parentNode.dispatchEvent(payload);
    return true;
  }
  contains(node) {
    if (node === this) return true;
    return this.children.some((child) => child.contains(node));
  }
  focus() {
    this.ownerDocument.activeElement = this;
  }
  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }
  querySelectorAll(selector) {
    const out = [];
    const visit = (node) => {
      if (matches(node, selector)) out.push(node);
      for (const child of node.children) visit(child);
    };
    for (const child of this.children) visit(child);
    return out;
  }
}

function matches(node, selector) {
  if (selector === "[data-help-key]") return node.getAttribute("data-help-key") != null;
  if (selector === "[data-platform-help-dismiss]") return node.getAttribute("data-platform-help-dismiss") != null;
  if (selector === "[data-purpose-screen]") return node.getAttribute("data-purpose-screen") != null;
  if (selector.startsWith("#")) return node.id === selector.slice(1);
  return false;
}

class FakeDocument {
  constructor() {
    this.listeners = {};
    this.ids = new Map();
    this.body = new FakeElement("body", this);
    this.body.parentNode = this;
    this.activeElement = this.body;
  }
  createElement(tag) {
    return new FakeElement(tag, this);
  }
  getElementById(id) {
    return this.ids.get(id) || null;
  }
  addEventListener(type, handler) {
    (this.listeners[type] ||= []).push(handler);
  }
  removeEventListener(type, handler) {
    this.listeners[type] = (this.listeners[type] || []).filter((fn) => fn !== handler);
  }
  dispatch(type, event) {
    for (const handler of this.listeners[type] || []) handler(event);
  }
  querySelectorAll(selector) {
    return this.body.querySelectorAll(selector);
  }
  querySelector(selector) {
    return this.body.querySelector(selector);
  }
  _indexId(node) {
    if (node.id) this.ids.set(node.id, node);
  }
  _indexTree(node) {
    this._indexId(node);
    for (const child of node.children) this._indexTree(child);
  }
}

function installDom() {
  const document = new FakeDocument();
  const store = new Map();
  globalThis.document = document;
  globalThis.window = globalThis;
  globalThis.localStorage = {
    getItem: (key) => (store.has(key) ? store.get(key) : null),
    setItem: (key, value) => store.set(key, String(value)),
    removeItem: (key) => store.delete(key),
  };
  return { document, store };
}

const {
  PLATFORM_GLOSSARY,
  REQUIRED_GLOSSARY_KEYS,
  ONBOARDING_STEPS,
  SCREEN_PURPOSES,
  glossaryIsComplete,
  lookupGlossary,
  renderPurposeBanner,
  renderOnboardingGuideHtml,
  shouldShowOnboarding,
  dismissOnboarding,
  installHelpPopovers,
  openOnboardingGuide,
  closeOnboardingGuide,
  closeHelpPopovers,
} = await import("../../webapp/static/modules/platformHelp.js");

test("glossary covers every required thesis term with summary and why-it-matters", () => {
  assert.equal(glossaryIsComplete(), true);
  assert.equal(REQUIRED_GLOSSARY_KEYS.length, 15);
  for (const key of REQUIRED_GLOSSARY_KEYS) {
    const entry = PLATFORM_GLOSSARY[key];
    assert.ok(entry.summary.length > 20, key);
    assert.ok(entry.whyItMatters.length > 20, key);
    assert.doesNotMatch(`${entry.summary} ${entry.whyItMatters}`, /guaranteed edge/i);
  }
  assert.match(PLATFORM_GLOSSARY.catalyst_tiers.summary, /Tier 1 is binary/);
  assert.match(PLATFORM_GLOSSARY.catalyst_tiers.summary, /Tier 4 is noise/);
  assert.equal(lookupGlossary("Four Pillars")?.key, "four_pillars");
  assert.equal(lookupGlossary("PIT")?.key, "point_in_time");
  assert.equal(lookupGlossary("missing-term"), null);
});

test("purpose banners cover primary screens and escape text", () => {
  for (const key of ["operations", "research", "intel", "diagnostics", "backtest", "ticker", "signal-lab", "journal"]) {
    const html = renderPurposeBanner(key);
    assert.match(html, /What this tells you/);
    assert.match(html, /How to use it for a thesis/);
    assert.equal(html.includes("<script>"), false);
  }
  assert.equal(renderPurposeBanner("not-a-screen"), "");
  assert.ok(SCREEN_PURPOSES.research.purpose.length > 10);
});

test("onboarding copy walks the five thesis steps and never claims proven alpha", () => {
  assert.equal(ONBOARDING_STEPS.length, 5);
  const html = renderOnboardingGuideHtml();
  assert.match(html, /How to uncover alpha here \(3-minute thesis workflow\)/);
  assert.match(html, /IWM gate/);
  assert.match(html, /Ticker Hub/);
  assert.match(html, /Signal Lab/);
  assert.match(html, /four-pillar score/);
  assert.match(html, /Nothing here is proven live alpha/);
});

test("shouldShowOnboarding persists dismiss in localStorage", () => {
  installDom();
  assert.equal(shouldShowOnboarding(), true);
  dismissOnboarding();
  assert.equal(shouldShowOnboarding(), false);
});

test("help popovers open from click, set ARIA, and close on Escape or outside click", () => {
  const { document } = installDom();
  const host = document.createElement("div");
  const button = document.createElement("button");
  button.setAttribute("data-help-key", "four_pillars");
  host.appendChild(button);
  document.body.appendChild(host);

  const uninstall = installHelpPopovers(document);
  assert.equal(button.getAttribute("aria-expanded"), "false");

  button.dispatchEvent({ type: "click", preventDefault() {} });
  assert.equal(button.getAttribute("aria-expanded"), "true");
  const describedBy = button.getAttribute("aria-describedby");
  assert.ok(describedBy);
  const popover = document.getElementById(describedBy);
  assert.ok(popover);
  assert.match(popover.innerHTML, /Four Pillars/);
  assert.match(popover.innerHTML, /Why it matters for your thesis/);

  document.dispatch("keydown", { key: "Escape", preventDefault() {} });
  assert.equal(button.getAttribute("aria-expanded"), "false");
  assert.equal(document.getElementById(describedBy), null);

  button.dispatchEvent({ type: "keydown", key: "Enter", preventDefault() {} });
  assert.equal(button.getAttribute("aria-expanded"), "true");
  document.dispatch("click", { target: document.body });
  assert.equal(button.getAttribute("aria-expanded"), "false");

  uninstall();
  closeHelpPopovers();
});

test("unknown help keys fail closed with a stored-note message", () => {
  const { document } = installDom();
  const button = document.createElement("button");
  button.setAttribute("data-help-key", "not-a-real-key");
  document.body.appendChild(button);
  installHelpPopovers(document);
  button.dispatchEvent({ type: "click", preventDefault() {} });
  const popover = document.getElementById(button.getAttribute("aria-describedby"));
  assert.match(popover.innerHTML, /No plain-language note is stored/);
});

test("onboarding drawer is dismissible, labelled, and remembered", () => {
  const { document } = installDom();
  const drawer = openOnboardingGuide();
  assert.ok(drawer);
  assert.equal(drawer.hidden, false);
  assert.equal(drawer.getAttribute("role"), "dialog");
  assert.equal(drawer.getAttribute("aria-modal"), "true");
  assert.match(drawer.innerHTML, /Dismiss and remember/);
  closeOnboardingGuide({ persist: true });
  assert.equal(document.getElementById("platformHelpOnboardingDrawer").hidden, true);
  assert.equal(shouldShowOnboarding(), false);
});
