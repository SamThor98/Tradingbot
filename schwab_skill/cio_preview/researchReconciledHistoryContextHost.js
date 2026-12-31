/**
 * Isolated unified reconciled-history context host, lifecycle closure.
 * Explicit Load only. No automatic request on navigation.
 * Genuine report127 and report116 validators/renderers are bound once.
 * Preflight happens before callbacks and again after the candidate await.
 * Rebind removes prior listeners. Old handlers and late unbind are identity-guarded.
 */

import { escapeHtml } from "/static/modules/format.js";
import { researchCatAvgoNetIncomeHistoryHtml } from "/static/modules/researchCatAvgoNetIncomeHistory.js";
import { researchWmtReconciledHistoryHtml } from "/static/modules/researchWmtReconciledHistory.js";
import { compareWmtCandidateUnknownVsReconciled } from "/static/modules/researchWmtReconciledContextPolicy.js";
import {
  compareCatAvgoCandidateUnknownVsConsolidated,
  createReconciledHistoryContextSession,
  genuineNetIncomeClassifier,
  genuineWmtReconciledClassifier,
  lookupReconciledHistoryProvider,
  reconciledHistoryContextHtml,
  reconciledHistoryPath,
  unwrapReconciledHistoryPayload,
} from "./researchReconciledHistoryContextPolicy.js";

const BOUND_NI_CLASSIFIER = genuineNetIncomeClassifier();
const BOUND_WMT_CLASSIFIER = genuineWmtReconciledClassifier();
const BOUND_NI_RENDERER = researchCatAvgoNetIncomeHistoryHtml;
const BOUND_WMT_RENDERER = researchWmtReconciledHistoryHtml;

function comparisonHtml(comparison, ticker) {
  if (!comparison?.ok) {
    return `<p class="rhc-compare" data-rhc-compare="unverified" role="status">Candidate Unknown versus consolidated history is unverified. ${escapeHtml(
      comparison?.reason || "comparison_unverified",
    )}</p>`;
  }
  if (ticker === "WMT") {
    return `<section class="rhc-compare" data-rhc-compare="ready">
      <h3>Historical candidate Unknown versus issuer Total revenues</h3>
      <p>WMT stays on the separate approved Total revenues provider.</p>
    </section>`;
  }
  const extra =
    ticker === "CAT"
      ? `<p>CAT 2023 Q4 consolidated net income remains <strong>Unknown</strong>.</p>`
      : `<p>AVGO 2024-08-04 consolidated net income remains <strong>${escapeHtml(
          comparison.reconciled.avgo_signed_loss_display,
        )}</strong>.</p>`;
  return `<section class="rhc-compare" data-rhc-compare="ready">
    <h3>Historical candidate Unknown versus consolidated net income</h3>
    <p>Candidate ${escapeHtml(ticker)} net income remains <strong data-rhc-candidate-ni>Unknown</strong> (${escapeHtml(
      comparison.candidate.net_income_reason,
    )}).</p>
    <p>Separately verified consolidated net income is <strong data-rhc-reconciled-ni>${escapeHtml(
      comparison.reconciled.net_income_display,
    )}</strong>.</p>
    ${extra}
  </section>`;
}

function unavailableHtml(reason) {
  return `<p class="rhc-compare" data-rhc-compare="unverified" role="status">Reconciled history is unavailable. ${escapeHtml(
    reason || "unavailable",
  )}</p>`;
}

export function createReconciledHistoryContextHost(options = {}) {
  if (
    options.classifyReconciled != null ||
    options.renderer != null ||
    options.validateReconciledRenderer != null ||
    options.classifyNetIncome != null
  ) {
    throw new Error("arbitrary_reconciled_classifier_override_forbidden");
  }
  const session = createReconciledHistoryContextSession(options.sessionOptions || {});
  let loadGeneration = 0;
  let hostEpoch = 0;
  let lastHtml = "";
  let boundRoot = null;
  let activeBinding = null;
  const readCandidateEnvelope =
    typeof options.readCandidateEnvelope === "function" ? options.readCandidateEnvelope : async () => null;
  const readReconciledEnvelope =
    typeof options.readReconciledEnvelope === "function" ? options.readReconciledEnvelope : async () => null;
  const restoreOriginFocus = typeof options.restoreOriginFocus === "function" ? options.restoreOriginFocus : () => false;

  const paint = () => {
    lastHtml = reconciledHistoryContextHtml(session.getState());
    return lastHtml;
  };

  const detachBinding = (binding) => {
    if (!binding?.root) return;
    binding.root.removeEventListener?.("click", binding.onClick);
    binding.root.removeEventListener?.("keydown", binding.onKeydown);
  };

  const bindingLive = (root, epoch) =>
    Boolean(root) && boundRoot === root && hostEpoch === epoch && root.isConnected !== false;

  const hostIdentityCurrent = (rootAtStart) => {
    if (rootAtStart !== boundRoot) return false;
    if (boundRoot && boundRoot.isConnected === false) return false;
    return true;
  };

  const stillCurrent = (gen, token, epoch, rootAtStart) =>
    gen === loadGeneration &&
    epoch === hostEpoch &&
    session.isCurrent(token) &&
    hostIdentityCurrent(rootAtStart);

  const noopStale = () => ({
    ok: false,
    reason: "stale_generation",
    cancelled: true,
    noop: true,
    html: lastHtml,
  });

  const failUnavailable = (token, reason, gen, epoch, rootAtStart) => {
    if (!stillCurrent(gen, token, epoch, rootAtStart)) return noopStale();
    session.markReconciledUnavailable(token, reason || "unavailable");
    const html = `${paint()}${unavailableHtml(reason)}`;
    lastHtml = html;
    return { ok: false, reason: reason || "unavailable", html, context: session.getState() };
  };

  const repeatPreflight = (token, gen, epoch, rootAtStart) => {
    if (!stillCurrent(gen, token, epoch, rootAtStart)) return noopStale();
    const preflight = session.preflightReconciledLoad(token);
    if (preflight.ok) return preflight;
    if (preflight.reason === "stale_generation") return noopStale();
    return {
      ok: false,
      reason: preflight.reason,
      html: paint(),
      context: session.getState(),
    };
  };

  return {
    getState: () => session.getState(),
    getHtml: () => lastHtml || paint(),
    rendererStatus: () => ({
      report127Approved: true,
      netIncomeRendererBound: typeof BOUND_NI_RENDERER === "function",
      partial: false,
    }),
    beginFromScreener(ui, beginOptions = {}) {
      loadGeneration += 1;
      const started = session.beginFromScreener(ui, beginOptions);
      paint();
      return started;
    },
    beginFromWatchlist(watchlistState, beginOptions = {}) {
      loadGeneration += 1;
      const started = session.beginFromWatchlist(watchlistState, beginOptions);
      paint();
      return started;
    },
    navigate(destination, token) {
      if (token && !session.isCurrent(token)) {
        return {
          ok: false,
          reason: "stale_generation",
          html: lastHtml,
          context: session.getState(),
        };
      }
      const moved = session.navigate(destination, token);
      if (moved.ok === true) {
        loadGeneration += 1;
        paint();
      }
      return { ...moved, html: lastHtml };
    },
    openReconciledHistory(token) {
      if (token && !session.isCurrent(token)) {
        return {
          ok: false,
          reason: "stale_generation",
          noop: true,
          requested: false,
          html: lastHtml,
          context: session.getState(),
        };
      }
      loadGeneration += 1;
      const opened = session.openReconciledHistory(token);
      paint();
      return {
        ...opened,
        requested: false,
        html: lastHtml,
      };
    },
    async loadReconciledHistory(token) {
      const preflight = session.preflightReconciledLoad(token);
      if (!preflight.ok) {
        if (preflight.reason === "stale_generation") return noopStale();
        return {
          ok: false,
          reason: preflight.reason,
          html: paint(),
          context: session.getState(),
        };
      }
      const gen = ++loadGeneration;
      const epoch = hostEpoch;
      const rootAtStart = boundRoot;
      const state = session.getState();
      const provider = lookupReconciledHistoryProvider(state.ticker);
      const path = reconciledHistoryPath(state.ticker, state.as_of);
      if (!path || !provider) {
        return failUnavailable(token, "no_reconciled_provider", gen, epoch, rootAtStart);
      }
      let candidatePayload;
      let reconciledPayload;
      try {
        candidatePayload = await readCandidateEnvelope({ ticker: state.ticker, asOf: state.as_of });
      } catch {
        if (!stillCurrent(gen, token, epoch, rootAtStart)) return noopStale();
        return failUnavailable(token, "unavailable", gen, epoch, rootAtStart);
      }
      const afterCandidate = repeatPreflight(token, gen, epoch, rootAtStart);
      if (!afterCandidate.ok) return afterCandidate;
      try {
        reconciledPayload = await readReconciledEnvelope({ ticker: state.ticker, asOf: state.as_of, path });
      } catch {
        if (!stillCurrent(gen, token, epoch, rootAtStart)) return noopStale();
        return failUnavailable(token, "unavailable", gen, epoch, rootAtStart);
      }
      if (!stillCurrent(gen, token, epoch, rootAtStart)) return noopStale();

      const candidateInner = unwrapReconciledHistoryPayload(candidatePayload);
      const reconciledInner = unwrapReconciledHistoryPayload(reconciledPayload);
      if (!candidateInner.ok || !reconciledInner.ok) {
        return failUnavailable(
          token,
          candidateInner.ok ? reconciledInner.reason : candidateInner.reason,
          gen,
          epoch,
          rootAtStart,
        );
      }
      const classified =
        provider.provider === "cat_avgo_net_income"
          ? BOUND_NI_CLASSIFIER(reconciledInner.data, { expectedTicker: state.ticker })
          : BOUND_WMT_CLASSIFIER(reconciledInner.data, { expectedTicker: "WMT" });
      if (!classified.ok) {
        return failUnavailable(token, classified.reason || "unavailable", gen, epoch, rootAtStart);
      }
      const comparison =
        provider.provider === "cat_avgo_net_income"
          ? compareCatAvgoCandidateUnknownVsConsolidated(candidateInner.data, reconciledInner.data, state.ticker)
          : compareWmtCandidateUnknownVsReconciled(candidateInner.data, reconciledInner.data);
      if (!comparison.ok) {
        if (!stillCurrent(gen, token, epoch, rootAtStart)) return noopStale();
        session.markReconciledUnavailable(token, comparison.reason || "comparison_unverified");
        const html = `${paint()}${comparisonHtml(comparison, state.ticker)}`;
        lastHtml = html;
        return {
          ok: false,
          reason: comparison.reason || "comparison_unverified",
          path,
          comparison,
          html,
          context: session.getState(),
        };
      }
      const beforeAccept = repeatPreflight(token, gen, epoch, rootAtStart);
      if (!beforeAccept.ok) return beforeAccept;
      const accepted = session.acceptReconciledPayload(token, reconciledInner.data);
      if (!accepted.ok) {
        if (!stillCurrent(gen, token, epoch, rootAtStart)) return noopStale();
        return { ...accepted, html: paint(), context: session.getState() };
      }
      if (!stillCurrent(gen, token, epoch, rootAtStart) || session.getState().ticker !== state.ticker) {
        return noopStale();
      }
      const rendered =
        provider.provider === "cat_avgo_net_income"
          ? BOUND_NI_RENDERER(reconciledInner.data, { expectedTicker: state.ticker })
          : BOUND_WMT_RENDERER(reconciledInner.data, { expectedTicker: "WMT" });
      const html = `${paint()}${comparisonHtml(comparison, state.ticker)}${rendered}`;
      lastHtml = html;
      return {
        ok: true,
        reason: "",
        path,
        comparison,
        html,
        context: session.getState(),
        partial: false,
      };
    },
    returnToOrigin() {
      loadGeneration += 1;
      const returned = session.returnToOrigin();
      restoreOriginFocus(returned);
      paint();
      return returned;
    },
    bind(root) {
      if (!root || typeof root.addEventListener !== "function") return () => {};
      if (activeBinding) {
        detachBinding(activeBinding);
        hostEpoch += 1;
        activeBinding = null;
        boundRoot = null;
      }
      hostEpoch += 1;
      const bindingEpoch = hostEpoch;
      boundRoot = root;
      const sessionToken = () => {
        const state = session.getState();
        return {
          generation: state.generation,
          ticker: state.ticker,
          asOf: state.as_of,
          source: state.source,
          destination: state.destination || "",
          lane: state.reconciled?.lane || "",
          laneGeneration: state.reconciled?.generation || 0,
        };
      };
      const rerender = () => {
        if (!bindingLive(root, bindingEpoch)) return false;
        if (root.innerHTML != null) root.innerHTML = this.getHtml();
        return true;
      };
      const onClick = (event) => {
        if (!bindingLive(root, bindingEpoch)) return;
        const open = event.target?.closest?.("[data-rhc-open]");
        if (open && !open.disabled) {
          this.openReconciledHistory(sessionToken());
          rerender();
          return;
        }
        const load = event.target?.closest?.("[data-rhc-load]");
        if (load && !load.disabled) {
          void this.loadReconciledHistory(sessionToken()).then((result) => {
            if (result?.noop) return;
            if (!bindingLive(root, bindingEpoch)) return;
            rerender();
          });
          return;
        }
        const back = event.target?.closest?.("[data-rhc-return]");
        if (back && !back.disabled) {
          this.returnToOrigin();
          rerender();
        }
      };
      const onKeydown = (event) => {
        if (!bindingLive(root, bindingEpoch)) return;
        if (event.key === "Escape") {
          event.preventDefault?.();
          this.returnToOrigin();
          rerender();
        }
      };
      root.addEventListener("click", onClick);
      root.addEventListener("keydown", onKeydown);
      activeBinding = { root, onClick, onKeydown, epoch: bindingEpoch };
      return () => {
        detachBinding({ root, onClick, onKeydown });
        if (boundRoot !== root || hostEpoch !== bindingEpoch || activeBinding?.epoch !== bindingEpoch) {
          return;
        }
        hostEpoch += 1;
        loadGeneration += 1;
        boundRoot = null;
        activeBinding = null;
      };
    },
  };
}
