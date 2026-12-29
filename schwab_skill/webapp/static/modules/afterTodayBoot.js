/**
 * Hold non-critical Today fetches until connection, queue, and last-scan
 * have left the checking state. Closed folds still wait until they open.
 */

export function afterTodayBoot(fn) {
  if (typeof window === "undefined") {
    fn();
    return;
  }
  const chips = document.getElementById("screenContextChips");
  if (window.__todayBootSettled || chips?.getAttribute("data-resolved") === "true") {
    window.__todayBootSettled = true;
    fn();
    return;
  }
  let done = false;
  const run = () => {
    if (done) return;
    done = true;
    window.__todayBootSettled = true;
    fn();
  };
  window.addEventListener("today_boot_settled", run, { once: true });
  window.setTimeout(run, 22_000);
}

export function loadWhenFoldOpens(detailsId, load) {
  const fold = document.getElementById(detailsId);
  let loaded = false;
  const maybe = () => {
    if (loaded) return;
    if (fold && fold.open === false) return;
    loaded = true;
    afterTodayBoot(load);
  };
  fold?.addEventListener("toggle", maybe);
  maybe();
}
