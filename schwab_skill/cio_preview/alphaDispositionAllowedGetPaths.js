/**
 * Additive browser allowlist fragment for the frozen alpha-disposition GET.
 * Later preview.js apply adds this exact path to ALLOWED_GET_PATHS.
 * This module does not fetch.
 */

export const ALPHA_DISPOSITION_GET_PATH = "/api/research-desk/alpha-disposition-evidence";

export const ALLOWED_GET_PATHS = new Set([ALPHA_DISPOSITION_GET_PATH]);
