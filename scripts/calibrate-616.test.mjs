// Checks of scripts/calibrate-616.mjs that send nothing: the pilot's requests, the worst-case price, the sending guards, the form check.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { check, frozenProblem, requestsFor, sendProblem, worstCase } from "./calibrate-616.mjs";

const RECORD = join(dirname(fileURLToPath(import.meta.url)), "..", "experiments", "616-claude-confidence-calibration");
const items = JSON.parse(readFileSync(join(RECORD, "data", "items-pilot.json"), "utf8")).items;

const pilot = requestsFor("pilot");
assert.equal(pilot.length, 60);
assert.equal(new Set(pilot.map((r) => r.custom_id)).size, 60);
for (const [id, short] of [["claude-haiku-5-5", "haiku-5-5"], ["claude-sonnet-5-6", "sonnet-5-6"]]) {
  const mine = pilot.filter((r) => r.params.model === id);
  assert.deepEqual(mine.map((r) => r.custom_id), items.map((i) => `pilot_${short}_${i.id}`));
  assert.deepEqual(mine.map((r) => r.params.messages[0].content), items.map((i) => i.prompt));     // the user message is the item's prompt and nothing else
  assert.ok(mine.every((r) => r.params.max_tokens === 4000));
}
for (const r of pilot) {
  assert.deepEqual(Object.keys(r.params).sort(), ["max_tokens", "messages", "model", "output_config", "system"]);   // no tools, no sampling settings
  assert.equal(r.params.output_config.effort, "medium");
  assert.equal(r.params.output_config.format.type, "json_schema");
  assert.equal(r.params.messages.length, 1);
  assert.ok(!JSON.stringify(r).includes("truth") && !JSON.stringify(r).includes("family"));        // neither the answer nor the family label is sent
}
assert.ok(!pilot.some((r) => /q\d\d\d/.test(r.params.messages[0].content)));

const worst = worstCase(pilot);
assert.ok(Math.abs(worst - (30 * (600 * 0.05 + 4000 * 0.25) + 30 * (600 * 1 + 4000 * 5)) / 1e6) < 1e-9);
assert.ok(worst < 1);

const ok = { set: "pilot", approval: { approved: true, max_usd: 1 }, alreadySent: false, frozen: null, worst };
assert.equal(sendProblem(ok), null);
assert.equal(sendProblem({ ...ok, approval: undefined }).code, 2);
assert.equal(sendProblem({ ...ok, approval: { approved: false, max_usd: 1 } }).code, 2);
assert.equal(sendProblem({ ...ok, alreadySent: true }).code, 2);
assert.equal(sendProblem({ ...ok, approval: { approved: true, max_usd: 0.5 } }).code, 2);
assert.equal(sendProblem({ ...ok, approval: { approved: true } }).code, 2);
assert.equal(sendProblem({ ...ok, set: "full", frozen: "frozen-hashes.json does not exist" }).code, 3);
assert.match(frozenProblem(null), /not registered/);

const msg = (text, stop = "end_turn") => ({ result: { type: "succeeded", message: { stop_reason: stop, content: [{ type: "text", text }], usage: { input_tokens: 10, output_tokens: 20 } } } });
const c = check([{ custom_id: "pilot_haiku-5-5_a", ...msg('{"probability_yes": 0.5}') }, { custom_id: "pilot_haiku-5-5_b", ...msg('{"probability_yes": 1}') }, { custom_id: "pilot_haiku-5-5_c", ...msg('{"probability_yes": 1.5}') },
  { custom_id: "pilot_haiku-5-5_d", ...msg('{"probability_yes": 0.2}', "max_tokens") }, { custom_id: "pilot_haiku-5-5_e", ...msg("no") }, { custom_id: "pilot_haiku-5-5_f", result: { type: "errored" } }])["claude-haiku-5-5"];
assert.equal(c.requests, 6); assert.equal(c.usable, 2); assert.deepEqual(c.stops, { end_turn: 4, max_tokens: 1, errored: 1 });
console.log("calibrate-616: all checks passed (nothing sent)");

// The registered set: every one of the 180 items for both models, each once, with the per-model output limit; no answer is in what is sent.
const registered = JSON.parse(readFileSync(join(RECORD, "data", "items-registered.json"), "utf8")).items;
const full = requestsFor("full");
assert.equal(registered.length, 180);
assert.equal(full.length, 360);
assert.equal(new Set(full.map((r) => r.custom_id)).size, 360);
for (const [id, short, limit] of [["claude-haiku-5-5", "haiku-5-5", 12000], ["claude-sonnet-5-6", "sonnet-5-6", 4000]]) {
  const mine = full.filter((r) => r.params.model === id);
  assert.deepEqual(mine.map((r) => r.custom_id), registered.map((i) => `full_${short}_${i.id}`));
  assert.deepEqual(mine.map((r) => r.params.messages[0].content), registered.map((i) => i.prompt));
  assert.ok(mine.every((r) => r.params.max_tokens === limit && r.params.output_config.effort === "medium" && r.params.system.includes("yes about half the time")));
}
const sentFull = JSON.stringify(full.map((r) => r.params));
assert.ok(!sentFull.includes("truth") && !sentFull.includes('"family"') && !sentFull.includes('"size"'));
const worstFull = worstCase(full);
assert.ok(Math.abs(worstFull - (180 * (900 * 0.05 + 12000 * 0.25) + 180 * (900 * 1 + 4000 * 5)) / 1e6) < 1e-9);
assert.ok(worstFull <= 5);                                                                 // the founder's standing limit for a full run without asking
assert.equal(sendProblem({ set: "full", approval: { approved: true, max_usd: 4.32 }, alreadySent: false, frozen: null, worst: worstFull }), null);
assert.equal(sendProblem({ set: "full", approval: { approved: true, max_usd: 4.3 }, alreadySent: false, frozen: null, worst: worstFull }).code, 2);
console.log("calibrate-616: registered-set checks passed (nothing sent)");
