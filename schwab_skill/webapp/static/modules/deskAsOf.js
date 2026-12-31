/**
 * The Research Desk cutoff, shared by every panel that shows dated evidence.
 */

// A malformed cutoff is passed through as typed so the server rejects it instead of using today.
export function deskAsOf() {
  try {
    return String(new URL(window.location.href).searchParams.get("as_of") || "").trim();
  } catch {
    return "";
  }
}

export function withDeskAsOf(path, asOf = deskAsOf()) {
  if (!asOf) return path;
  return `${path}${path.includes("?") ? "&" : "?"}as_of=${encodeURIComponent(asOf)}`;
}
