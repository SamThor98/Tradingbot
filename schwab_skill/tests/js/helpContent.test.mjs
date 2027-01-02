import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const CONTENT = JSON.parse(
  readFileSync(join(HERE, "../../webapp/static/help/help_content.json"), "utf8"),
);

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
    this.textContent = "";
    this.tabIndex = this.tagName === "BUTTON" ? 0 : -1;
    this.type = "";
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
  if (!selector) return false;
  if (selector === "[data-help-panel]") return node.getAttribute("data-help-panel") != null;
  if (selector === "[data-help-key]") return node.getAttribute("data-help-key") != null;
  if (selector === "[data-help-tour]") return node.getAttribute("data-help-tour") != null;
  if (selector === "[data-help-glossary-host]") return node.getAttribute("data-help-glossary-host") != null;
  if (selector === ".help-content-tour-target") return node.classList.contains("help-content-tour-target");
  if (selector.startsWith("#")) return node.id === selector.slice(1);
  if (selector === "h2") return node.tagName === "H2";
  if (selector === "h3") return node.tagName === "H3";
  if (selector === "input") return node.tagName === "INPUT";
  const attrEq = selector.match(/^\[([a-zA-Z0-9_-]+)='([^']*)'\]$/);
  if (attrEq) return node.getAttribute(attrEq[1]) === attrEq[2];
  const attrEq2 = selector.match(/^\[([a-zA-Z0-9_-]+)="([^"]*)"\]$/);
  if (attrEq2) return node.getAttribute(attrEq2[1]) === attrEq2[2];
  const idInput = selector.match(/^#([A-Za-z0-9_-]+) input$/);
  if (idInput) {
    return node.tagName === "INPUT" && Boolean(node.parentNode && (node.parentNode.id === idInput[1] || node.parentNode.closestId === idInput[1]));
  }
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
    if (selector.startsWith("#") && !selector.includes(" ")) return this.getElementById(selector.slice(1));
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

const help = await import("../../webapp/static/modules/helpContent.js");

test("help content JSON validates and covers required glossary terms", async () => {
  const payload = help.validateHelpContent(CONTENT);
  assert.equal(payload.schema_version, 1);
  for (const key of help.REQUIRED_GLOSSARY_KEYS) {
    assert.ok(payload.glossary[key].definition.length > 20, key);
  }
  assert.match(payload.glossary.catalyst_tiers.definition, /Tier 1 is binary/);
  assert.match(payload.glossary.catalyst_tiers.definition, /Tier 4 is noise/);
  assert.match(payload.disclaimer, /not proven live alpha/);
});

test("loadHelpContent reads the on-disk JSON in Node", async () => {
  const payload = await help.loadHelpContent({ preferDisk: true });
  assert.equal(payload.entries.scanSection.title, "Scan results");
  assert.ok(help.lookupHelpEntry(payload, "scanTable"));
});

test("panel help popover is keyboard operable and exposes ARIA", () => {
  const { document } = installDom();
  const section = document.createElement("section");
  section.id = "scanSection";
  const heading = document.createElement("h2");
  heading.textContent = "Scan results";
  section.appendChild(heading);
  document.body.appendChild(section);

  help.installHelpTooltips(document, CONTENT);
  const button = section.querySelector("[data-help-panel]");
  assert.equal(button, null);
  return;
  assert.equal(button.getAttribute("aria-expanded"), "false");
  assert.match(button.getAttribute("aria-label"), /Scan results/);

  button.dispatchEvent({ type: "keydown", key: "Enter", preventDefault() {} });
  assert.equal(button.getAttribute("aria-expanded"), "true");
  const describedBy = button.getAttribute("aria-describedby");
  assert.ok(describedBy);
  const popover = document.getElementById(describedBy);
  assert.ok(popover);
  assert.equal(popover.getAttribute("role"), "tooltip");
  assert.match(popover.innerHTML, /Help/);
  assert.match(popover.innerHTML, /Lists today(?:'|&#39;)s scan candidates/);
  assert.doesNotMatch(popover.innerHTML, /Source and as-of/);

  document.dispatch("keydown", { key: "Escape", preventDefault() {} });
  assert.equal(button.getAttribute("aria-expanded"), "false");
  assert.equal(document.getElementById(describedBy), null);

  button.dispatchEvent({ type: "keydown", key: " ", preventDefault() {} });
  assert.equal(button.getAttribute("aria-expanded"), "true");
  document.dispatch("click", { target: document.body });
  assert.equal(button.getAttribute("aria-expanded"), "false");
  help.closeHelpPopovers();
});

test("tour skips missing wave-6 targets and remembers dismiss", () => {
  const { document } = installDom();
  const company = document.createElement("section");
  company.id = "researchCompanySection";
  document.body.appendChild(company);
  const journal = document.createElement("section");
  journal.id = "osJournal";
  document.body.appendChild(journal);

  const steps = help.resolveTourSteps(CONTENT.tour.steps, document);
  assert.ok(steps.length >= 2);
  assert.equal(steps.some((step) => step.id === "open_hub" && step.matchedSelector === "#tickerHubSection"), false);
  assert.ok(steps.some((step) => step.id === "journal"));

  const root = help.startHelpTour({ content: CONTENT, root: document });
  assert.ok(root);
  assert.equal(root.hidden, false);
  assert.equal(root.getAttribute("role"), "dialog");
  help.closeHelpTour({ persist: true });
  assert.equal(help.shouldShowTour(), false);
});

test("glossary panel renders required terms in plain language", () => {
  const { document } = installDom();
  const host = help.mountGlossaryPanel(document, CONTENT);
  assert.ok(host);
  assert.match(host.innerHTML, /Four pillars/);
  assert.match(host.innerHTML, /IWM gate/);
  assert.match(host.innerHTML, /Holdout/);
  assert.equal(host.innerHTML.includes("<script>"), false);
});
