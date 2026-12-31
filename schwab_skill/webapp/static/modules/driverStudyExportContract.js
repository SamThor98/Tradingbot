/** Full exports must agree with the measured summary the user is viewing. */
export function studyExportCutoff(payload) {
  const value = payload?.as_of ?? payload?.source?.as_of ?? payload?.period?.as_of;
  return typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) ? value : "";
}

export function pinStudyExportPath(path, summary) {
  const cutoff = studyExportCutoff(summary);
  if (!path || !cutoff) return "";
  const queryStart = path.indexOf("?");
  if (queryStart < 1) return "";
  const query = new URLSearchParams(path.slice(queryStart + 1));
  query.set("as_of", cutoff);
  query.set("view", "full");
  return path.slice(0, queryStart) + "?" + query.toString();
}

function stockKey(row) {
  return [
    row?.ticker, row?.driver_id, row?.n, row?.sample_start, row?.sample_end,
    row?.coefficient, row?.ci_low, row?.ci_high, row?.partial_r2,
    row?.holdout?.error_reduction, row?.holdout?.rmse_lagged_driver,
    row?.holdout?.rmse_baseline, row?.holdout?.n_test,
  ];
}

export function fullStudyMatchesSummary(summary, full, kind) {
  const cutoff = studyExportCutoff(summary);
  if (!cutoff || cutoff !== studyExportCutoff(full) || !full || full.delivery?.view === "summary") return false;
  if (["invalid", "unknown", "unavailable", "error"].includes(full.status) || full.authorized === false) return false;
  if (kind === "industry") {
    const a = summary?.industry || summary;
    const b = full?.industry || full;
    const ax = a?.result?.summary || a?.summary;
    const bx = b?.result?.summary || b?.summary;
    const fields = ["n_months", "first_holding_date", "last_holding_date", "ending_equity_net", "cagr_net",
      "max_drawdown_net", "terminal_estimated_liquidation_cost", "terminal_liquidation_charged"];
    const series = (v) => (v?.result?.series || []).map((r) => [r.date, r.value]);
    return Boolean(ax && bx && ax.n_months > 0) &&
      fields.every((key) => ax[key] === bx[key]) &&
      JSON.stringify(series(a)) === JSON.stringify(series(b));
  }
  const a = summary?.exposures;
  const b = full?.exposures;
  if (!Array.isArray(a) || !Array.isArray(b) || a.length === 0 || a.length !== b.length ||
      summary.frequency !== full.frequency) return false;
  const byTicker = new Map(b.map((row) => [row.ticker, row]));
  return a.every((row) => {
    const other = byTicker.get(row.ticker);
    const expected = row.rolling_full_count ?? row.full_count;
    return other && Number.isInteger(expected) && Array.isArray(other.rolling) &&
      other.rolling.length === expected &&
      JSON.stringify(stockKey(row)) === JSON.stringify(stockKey(other));
  });
}
