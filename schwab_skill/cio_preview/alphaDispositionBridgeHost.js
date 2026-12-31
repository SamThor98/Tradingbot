/**
 * Additive Foundations-section host for frozen alpha-disposition evidence.
 * Bind is idempotent and does not fetch. Opening fetch is explicit.
 * After await, generation, root identity, host identity, and attachment are rechecked.
 * Original report129 mayMount stays false. Stage-ready pins still need root approval.
 */

import {
  classifyAlphaDispositionPayload,
  researchAlphaDispositionHtml,
} from "./researchAlphaDisposition.js";
import { ALLOWED_GET_PATHS } from "./alphaDispositionAllowedGetPaths.js";

export const ALPHA_DISPOSITION_BRIDGE_HOST = Object.freeze({
  schemaId: "cio_alpha_disposition_bridge_host_v2",
  mounted: false,
  report129MayMount: false,
  rendererReviewApproved: true,
  rootApprovalRequired: true,
  holdMountIfRendererChanges: true,
  autoFetch: false,
  explicitLoadOnly: true,
  fallback: false,
  ranking: false,
  tradeRecommendation: false,
  path: "/api/research-desk/alpha-disposition-evidence",
  hostId: "researchAlphaDispositionHost",
  refreshId: "researchAlphaDispositionRefresh",
  foundationsBodyId: "researchFoundationsBody",
  prospectiveHostId: "researchProspectiveReadinessHost",
  report131RendererSha256: "9910c5df77344fd3dd69cc04548b3b8ba28450c4d289005bb5d14c5bb885ca85",
  report131CssSha256: "007a94737896cb800111a213f0da9ce214c8236f892ca6af1ab0d7c1916fa854",
  report126LoaderSha256: "66da4574adb0ea86de339d4af195d8d8a4313ebe1c9d27f81076a9d4d2301af5",
  report126RouteSha256: "b9c83317abe612c1cffaa2e8b97a4678104353ca42377e180460d36c70f0ad3b",
  envelopeSha256: "d98cafb9a9334585509e9af5d090fc5362aaa1dc90efbccb98fad05041cfb733",
});

const boundRefresh = new WeakMap();
let _alphaDispositionGen = 0;
let _alphaDispositionPayload = null;

export function alphaDispositionRendererPinMatches(actualSha256) {
  return actualSha256 === ALPHA_DISPOSITION_BRIDGE_HOST.report131RendererSha256;
}

export function alphaDispositionBridgeMayMount(_actualRendererSha256) {
  return false;
}

export function alphaDispositionBridgePath(query) {
  if (query) return "";
  if (!ALLOWED_GET_PATHS.has(ALPHA_DISPOSITION_BRIDGE_HOST.path)) return "";
  return ALPHA_DISPOSITION_BRIDGE_HOST.path;
}

function unavailableHtml(reason) {
  return researchAlphaDispositionHtml({
    schema_id: "alpha_disposition_v1",
    ok: false,
    status: "unavailable",
    reason: reason || "Alpha disposition is unavailable.",
  });
}

function hostNode(root, id) {
  if (!root || typeof root.querySelector !== "function") return null;
  return root.querySelector(`#${id}`);
}

function hostAttached(root, host) {
  if (!root || !host) return false;
  if (host.isConnected === false) return false;
  if (typeof root.contains === "function" && root.contains(host) !== true) return false;
  return hostNode(root, ALPHA_DISPOSITION_BRIDGE_HOST.hostId) === host;
}

function stillCurrent(root, host, gen) {
  if (gen !== _alphaDispositionGen) return false;
  if (!hostAttached(root, host)) return false;
  return true;
}

function clearLoadedPath(host) {
  if (!host || !host.dataset) return;
  host.dataset.loaded = "0";
  if ("loadedPath" in host.dataset) delete host.dataset.loadedPath;
  else host.dataset.loadedPath = "";
}

function markUnavailable(host, reason) {
  _alphaDispositionPayload = null;
  host.innerHTML = unavailableHtml(reason);
  clearLoadedPath(host);
}

export function renderAlphaDispositionUnavailable(root, reason) {
  const host = hostNode(root, ALPHA_DISPOSITION_BRIDGE_HOST.hostId);
  if (!hostAttached(root, host)) return null;
  markUnavailable(host, reason);
  return host.innerHTML;
}

export async function refreshAlphaDispositionCard(root, fetchImpl) {
  const host = hostNode(root, ALPHA_DISPOSITION_BRIDGE_HOST.hostId);
  if (!hostAttached(root, host)) return null;
  const path = alphaDispositionBridgePath();
  if (!path) {
    markUnavailable(host, "Alpha disposition path is not allowlisted.");
    return null;
  }
  const gen = ++_alphaDispositionGen;
  let out;
  try {
    out = await fetchImpl(path);
  } catch (_err) {
    if (!stillCurrent(root, host, gen)) return null;
    markUnavailable(host, "Alpha disposition request failed.");
    return null;
  }
  if (!stillCurrent(root, host, gen)) return null;
  const payload = out && out.ok === true ? out.data : null;
  const gate = classifyAlphaDispositionPayload(payload);
  if (!gate.ok) {
    markUnavailable(host, gate.reason || "Alpha disposition is unavailable.");
    host.innerHTML = researchAlphaDispositionHtml(payload);
    clearLoadedPath(host);
    return null;
  }
  _alphaDispositionPayload = payload;
  host.innerHTML = researchAlphaDispositionHtml(payload);
  host.dataset.loaded = "1";
  host.dataset.loadedPath = path;
  return _alphaDispositionPayload;
}

export function openAlphaDispositionCard(root, fetchImpl) {
  return refreshAlphaDispositionCard(root, fetchImpl);
}

export function bindAlphaDispositionBridgeHost(root, fetchImpl) {
  const button = hostNode(root, ALPHA_DISPOSITION_BRIDGE_HOST.refreshId);
  if (!button || typeof button.addEventListener !== "function") return false;
  const existing = boundRefresh.get(root);
  if (existing && existing.button === button) return false;
  if (existing && existing.button && typeof existing.button.removeEventListener === "function") {
    existing.button.removeEventListener("click", existing.handler);
  }
  const handler = () => {
    refreshAlphaDispositionCard(root, fetchImpl);
  };
  button.addEventListener("click", handler);
  boundRefresh.set(root, { button, handler });
  return true;
}
