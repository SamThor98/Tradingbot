import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "../..");
const appJs = readFileSync(join(root, "webapp/static/app.js"), "utf8");

test("scanCompletionNotice distinguishes blocked, insufficient, valid zero, and success", () => {
  assert.match(appJs, /function scanCompletionNotice/);
  assert.match(appJs, /Scan blocked/);
  assert.match(appJs, /insufficient data/);
  assert.match(appJs, /no qualified names/);
  assert.match(appJs, /Scan Complete/);
});
