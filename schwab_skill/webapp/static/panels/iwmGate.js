/**
 * Loads the read-only IWM gate tile into #iwmGateBody.
 */

import { api } from "../modules/api.js";
import { iwmGateHtml, iwmGateLoadingHtml, iwmGateView } from "../modules/iwmGate.js";

export async function refreshIwmGate() {
  const host = document.getElementById("iwmGateBody");
  const section = document.getElementById("iwmGateSection");
  if (!host) return;
  host.innerHTML = iwmGateLoadingHtml();
  if (section) section.setAttribute("data-state", "loading");
  const envelope = await api.get("/api/iwm-gate?history_days=60", { timeoutMs: 20000 });
  const view = iwmGateView(envelope);
  host.innerHTML = iwmGateHtml(view);
  if (section) section.setAttribute("data-state", view.state);
  host.querySelector("[data-iwm-gate-retry]")?.addEventListener("click", () => {
    void refreshIwmGate();
  });
}
