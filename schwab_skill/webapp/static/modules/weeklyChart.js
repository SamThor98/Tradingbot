/**
 * Weekly chart helpers. The SMA values come from the server, which
 * resamples daily bars. This module only picks the points to draw.
 */

export const WEEKLY_SMA_WEEKS = 10;

export function chartRequestPath(ticker, interval) {
  const symbol = encodeURIComponent(String(ticker || "").trim());
  const base = `/api/chart/${symbol}`;
  return interval === "weekly" ? `${base}?interval=weekly` : base;
}

export function smaLineData(candles) {
  if (!Array.isArray(candles)) return [];
  const line = [];
  for (const candle of candles) {
    const value = Number(candle?.sma_10w);
    if (candle?.time == null || candle.time === "") continue;
    if (!Number.isFinite(value) || value <= 0) continue;
    line.push({ time: candle.time, value });
  }
  return line;
}
