/**
 * Terminal kit footer stays a compact Legal / Data health pair.
 */
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../webapp/static");

test("kit.js injects the compact Legal and Data health footer", () => {
  const src = fs.readFileSync(path.join(ROOT, "proto/terminal/kit.js"), "utf8");
  assert.match(src, /href="\/static\/legal.html"[^>]*>Legal<\/a> · <a href="\/data"/);
  assert.doesNotMatch(src, /Not investment advice/);
  assert.doesNotMatch(src, /past performance does not guarantee/);
});

test("modern and classic pages keep the compact footer links", () => {
  const classic = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
  const terminal = fs.readFileSync(path.join(ROOT, "terminal/index.html"), "utf8");
  assert.match(classic, /<footer class="site-footer" role="contentinfo"><a href="\/static\/legal.html">Legal<\/a> · <a href="\/data">Data health<\/a><\/footer>/);
  assert.match(terminal, /Legal<\/a> · <a href="\/data"/);
  assert.doesNotMatch(classic, /id="agentMonitorSection"/);
  assert.doesNotMatch(classic, /id="tabAgentsSection"/);
  assert.doesNotMatch(classic, /Display only\./);
});
