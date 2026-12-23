// Checks of scripts/frequency-206.mjs that send nothing: the pilot's requests, the worst-case price, the sending guards, the form check.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { check, fileHashes, frozenProblem, requestsFor, sendProblem, worstCase } from "./frequency-206.mjs";

const RECORD = join(dirname(fileURLToPath(import.meta.url)), "..", "experiments", "206-claude-frequency-from-samples");
const items = JSON.parse(readFileSync(join(RECORD, "data", "items-pilot.json"), "utf8")).items;

const pilot = requestsFor("pilot");
assert.equal(pilot.length, 32);
assert.equal(new Set(pilot.map((r) => r.custom_id)).size, 32);
for (const [id, short] of [["claude-haiku-5-5", "haiku-5-5"], ["claude-sonnet-5-6", "sonnet-5-6"]]) {
  const mine = pilot.filter((r) => r.params.model === id);
  assert.deepEqual(mine.map((r) => r.custom_id), items.map((i) => `pilot_${short}_${i.id}`));
  assert.deepEqual(mine.map((r) => r.params.messages[0].content), items.map((i) => i.prompt));     // the user message is the item's prompt and nothing else
  assert.ok(mine.every((r) => r.params.max_tokens === 6000));
}
for (const r of pilot) {
  assert.deepEqual(Object.keys(r.params).sort(), ["max_tokens", "messages", "model", "output_config", "system"]);   // no tools, no sampling settings
  assert.equal(r.params.output_config.effort, "medium");
  assert.equal(r.params.output_config.format.type, "json_schema");
  assert.equal(r.params.messages.length, 1);
}
// No true frequency of an estimation item is in what is sent.
const sent = JSON.stringify(pilot);
for (const i of items.filter((x) => x.task === "estimate")) assert.ok(!sent.includes(String(i.truth_hz)), i.id);
assert.ok(!sent.includes("truth_hz"));

// Worst case: every request at its input limit and its whole output limit, at batch prices. Under the USD 1 a pilot may cost.
const worst = worstCase(pilot);
assert.ok(Math.abs(worst - (16 * (1500 * 0.05 + 6000 * 0.25) + 16 * (1500 * 1 + 6000 * 5)) / 1e6) < 1e-9);
assert.ok(worst < 1);

// The registered set: every one of the 180 tones for both models, each once, with the per-model output limit.
const registered = JSON.parse(readFileSync(join(RECORD, "data", "items-registered.json"), "utf8")).items;
const full = requestsFor("full");
assert.equal(full.length, 360);
assert.equal(new Set(full.map((r) => r.custom_id)).size, 360);
for (const [id, short, limit] of [["claude-haiku-5-5", "haiku-5-5", 10000], ["claude-sonnet-5-6", "sonnet-5-6", 4000]]) {
  const mine = full.filter((r) => r.params.model === id);
  assert.deepEqual(mine.map((r) => r.custom_id), registered.map((i) => `full_${short}_${i.id}`));
  assert.deepEqual(mine.map((r) => r.params.messages[0].content), registered.map((i) => i.prompt));
  assert.ok(mine.every((r) => r.params.max_tokens === limit));
}
for (const r of full) {
  assert.deepEqual(Object.keys(r.params).sort(), ["max_tokens", "messages", "model", "output_config", "system"]);
  assert.equal(r.params.output_config.effort, "medium");
  assert.equal(r.params.system, pilot[0].params.system);
}
const sentFull = JSON.stringify(full);
for (const i of registered) assert.ok(!sentFull.includes(String(i.truth_hz)), i.id);
assert.ok(registered.every((i) => i.task === "estimate") && !sentFull.includes("truth_hz"));
const worstFull = worstCase(full);
assert.ok(Math.abs(worstFull - (180 * (1500 * 0.05 + 10000 * 0.25) + 180 * (1500 * 1 + 4000 * 5)) / 1e6) < 1e-9);
assert.ok(worstFull <= 4.5);                                   // the amount the founder was given
assert.equal(sendProblem({ set: "full", approval: { approved: true, max_usd: 4.5 }, alreadySent: false, frozen: null, worst: worstFull }), null);
assert.equal(sendProblem({ set: "full", approval: { approved: true, max_usd: 4.5 }, alreadySent: false, frozen: "files differ from the frozen ones: score.py", worst: worstFull }).code, 3);
assert.equal(sendProblem({ set: "full", approval: { approved: true, max_usd: 4.3 }, alreadySent: false, frozen: null, worst: worstFull }).code, 2);

// The four sending guards.
const ok = { set: "pilot", approval: { approved: true, max_usd: 1 }, alreadySent: false, frozen: null, worst };
assert.equal(sendProblem(ok), null);
assert.equal(sendProblem({ ...ok, approval: null }).code, 2);
assert.equal(sendProblem({ ...ok, approval: { approved: false, max_usd: 1 } }).code, 2);
assert.equal(sendProblem({ ...ok, approval: { approved: "yes", max_usd: 1 } }).code, 2);
assert.equal(sendProblem({ ...ok, alreadySent: true }).code, 2);
assert.equal(sendProblem({ ...ok, approval: { approved: true, max_usd: 0.5 } }).code, 2);
assert.equal(sendProblem({ ...ok, approval: { approved: true } }).code, 2);
assert.equal(sendProblem({ ...ok, set: "full", frozen: "files differ" }).code, 3);
assert.match(frozenProblem(null), /not registered/);
// The frozen comparison itself: the eight files, a match, a changed hash, an absent entry, an extra entry.
const now = fileHashes();
assert.deepEqual(Object.keys(now).sort(), ["data/items-registered.json", "prompts/config.json", "prompts/schema.json", "prompts/system.txt", "prompts/user.txt", "score.py", "scripts/frequency-206.mjs", "signals.py"]);
assert.ok(Object.values(now).every((h) => /^[0-9a-f]{64}$/.test(h)));
assert.equal(frozenProblem(JSON.stringify({ sha256: now })), null);
for (const name of Object.keys(now)) {
  assert.match(frozenProblem(JSON.stringify({ sha256: { ...now, [name]: "0".repeat(64) } })), new RegExp(name.replaceAll(".", "\\.")));
  const { [name]: gone, ...rest } = now;
  assert.match(frozenProblem(JSON.stringify({ sha256: rest })), new RegExp(name.replaceAll(".", "\\.")));
}
assert.match(frozenProblem(JSON.stringify({ sha256: { ...now, "extra.txt": "0".repeat(64) } })), /the list of files/);

// The form check counts an answer as usable only when the message ended normally with a number that can be a frequency.
const msg = (stop, text) => ({ type: "succeeded", message: { stop_reason: stop, usage: { input_tokens: 100, output_tokens: 10 }, content: [{ type: "text", text }] } });
const c = check([
  { custom_id: "pilot_haiku-5-5_a0", result: msg("end_turn", '{"frequency_hz": 370}') },
  { custom_id: "pilot_haiku-5-5_a1", result: msg("max_tokens", '{"frequency_hz": 370}') },
  { custom_id: "pilot_haiku-5-5_a2", result: msg("end_turn", '{"frequency_hz": -1}') },
  { custom_id: "pilot_haiku-5-5_a3", result: msg("end_turn", "370") },
  { custom_id: "pilot_haiku-5-5_e0", result: { type: "errored" } },
])["claude-haiku-5-5"];
assert.deepEqual([c.requests, c.usable, c.stops.end_turn, c.stops.max_tokens, c.stops.errored], [5, 1, 3, 1, 1]);
console.log("frequency-206: all checks passed (nothing sent)");
