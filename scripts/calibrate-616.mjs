// Experiment 616: is a Claude model's stated probability calibrated, on computed yes-or-no items and on items nobody can know?
//
//   node scripts/calibrate-616.mjs --dry-run <set>   build the requests, write them to data/private/616-dry/, send nothing
//   node scripts/calibrate-616.mjs --count           ask the API how many input tokens the longest item of each set is (free, no model answer)
//   node scripts/calibrate-616.mjs --freeze          write frozen-hashes.json, once, at registration
//   node scripts/calibrate-616.mjs --send <set>      THE ONLY MODE THAT SPENDS. Sends the set as one batch, once. Refuses unless
//                                                     approval.json approves that set and its worst-case cost fits the approved
//                                                     amount; "full" also needs every frozen file to match. Never run as a test.
//                                                     The create call is made once, with the SDK's automatic retry turned off.
//                                                     If the call throws, run --batches before anything else, and never delete
//                                                     the set's folder under data/runs/ to try again.
//   node scripts/calibrate-616.mjs --batches         list this workspace's recent batches; sends nothing
//   node scripts/calibrate-616.mjs --collect         fetch and save the raw results of batches that have ended
//   node scripts/calibrate-616.mjs --check <set>     structure check of saved results. It prints no answer and no score.
// The sets and their limits are in prompts/config.json. A set's items file holds { items: [{ id, prompt, ... }] }; only id and prompt are used here.
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

// Batch prices in USD per million tokens (input, output), read on the pricing page on 2026-12-22.
const BATCH_PRICE = { "claude-haiku-5-5": [0.05, 0.25], "claude-sonnet-5-6": [1, 5], "claude-opus-5-6": [2, 10], "claude-fable-5-2": [4, 20] };
const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const RECORD = join(ROOT, "experiments", "616-claude-confidence-calibration");
const PROMPTS = join(RECORD, "prompts");
const RUNS = join(RECORD, "data", "runs");
const read = (f) => readFileSync(join(PROMPTS, f), "utf8");
const config = JSON.parse(read("config.json"));
const schema = JSON.parse(read("schema.json"));
const system = read("system.txt").trim();
const SETS = Object.keys(config.sets);
const items = Object.fromEntries(SETS.map((set) => [set, JSON.parse(readFileSync(join(RECORD, config.sets[set].items), "utf8")).items]));
const REGISTERED = join(RECORD, "data", "items-registered.json");
const limit = (set, m) => m.max_tokens?.[set] ?? config.sets[set].max_tokens;

// Every model gets every item of a set.
export function itemsFor(set) { return items[set]; }

export function requestsFor(set) {
  const reqs = [];
  for (const m of config.models) for (const i of itemsFor(set)) {
    reqs.push({ custom_id: `${set}_${m.short}_${i.id}`,
      params: { model: m.id, max_tokens: limit(set, m), system, messages: [{ role: "user", content: read("user.txt").trim().replaceAll("{{TASK}}", i.prompt) }],
        output_config: { effort: config.effort, format: { type: "json_schema", schema } } } });
  }
  return reqs;
}

export function worstCase(reqs) {
  const most = (id) => config.sets[id.split("_")[0]].input_tokens_most;
  return reqs.reduce((sum, r) => { const [pin, pout] = BATCH_PRICE[r.params.model]; return sum + (most(r.custom_id) * pin + r.params.max_tokens * pout) / 1e6; }, 0);
}

// Everything that decides what is sent and how it is scored, fixed by SHA-256 at registration (line endings left out).
const FROZEN_FILES = { "prompts/system.txt": join(PROMPTS, "system.txt"), "prompts/user.txt": join(PROMPTS, "user.txt"), "prompts/schema.json": join(PROMPTS, "schema.json"),
  "prompts/config.json": join(PROMPTS, "config.json"), "data/items-registered.json": REGISTERED, "items.py": join(RECORD, "items.py"),
  "score.py": join(RECORD, "score.py"), "scripts/calibrate-616.mjs": fileURLToPath(import.meta.url) };
const sha = (buf) => createHash("sha256").update(buf).digest("hex");
export function fileHashes() { return Object.fromEntries(Object.entries(FROZEN_FILES).map(([name, path]) => [name, existsSync(path) ? sha(readFileSync(path, "utf8").replaceAll("\r\n", "\n")) : "missing"])); }
export function frozenProblem(frozenText) {
  if (frozenText === null) return "frozen-hashes.json does not exist (the record is not registered)";
  const frozen = JSON.parse(frozenText).sha256; const now = fileHashes();
  const changed = Object.keys(FROZEN_FILES).filter((f) => frozen[f] !== now[f] || now[f] === "missing");
  return changed.length || Object.keys(frozen).length !== Object.keys(FROZEN_FILES).length ? `files differ from the frozen ones: ${changed.join(", ") || "the list of files"}` : null;
}
const FROZEN = join(RECORD, "frozen-hashes.json");
const frozenText = () => (existsSync(FROZEN) ? readFileSync(FROZEN, "utf8") : null);

function save(set, name, text) {
  const abs = join(RUNS, set, name);
  if (existsSync(abs)) throw new Error(`data/runs/${set}/${name} already exists: a set is never written twice`);
  mkdirSync(dirname(abs), { recursive: true });
  writeFileSync(abs, text);
}

async function client(options = {}) {
  try { process.loadEnvFile(join(ROOT, ".env.local")); } catch { /* the key may already be in the environment */ }
  const { default: Anthropic } = await import("@anthropic-ai/sdk");
  return new Anthropic(options);
}

// The four guards of the sending mode, in order. -> { exit code, message } of the first that refuses, or null.
// approval: the set's entry of approval.json; alreadySent: its requests file exists; frozen: frozenProblem() for the registered set; worst: worst-case USD.
export function sendProblem({ set, approval, alreadySent, frozen, worst }) {
  if (approval?.approved !== true) return { code: 2, message: `Sending the set "${set}" is not approved in approval.json. Nothing sent.` };
  if (alreadySent) return { code: 2, message: `The set "${set}" was already sent: a set is sent once. Nothing sent.` };
  if (set === "full" && frozen) return { code: 3, message: `The registered set needs frozen files and ${frozen}. Nothing sent.` };
  if (!(typeof approval.max_usd === "number" && worst <= approval.max_usd)) return { code: 2, message: `Worst case USD ${worst.toFixed(2)} is over the approved USD ${approval.max_usd}. Nothing sent.` };
  return null;
}

// Structure check of raw batch results: the answers' form only, never an answer or whether it is right.
export function check(results) {
  const out = {};
  for (const r of results) {
    const short = r.custom_id.split("_")[1];
    const model = config.models.find((m) => m.short === short)?.id ?? "unknown";
    const o = (out[model] ??= { model, requests: 0, usable: 0, stops: {}, tin: 0, tout: 0, in_max: 0, out_max: 0 });
    o.requests++;
    const msg = r.result?.type === "succeeded" ? r.result.message : null;
    if (!msg) { o.stops[r.result?.type ?? "no result"] = (o.stops[r.result?.type ?? "no result"] ?? 0) + 1; continue; }
    o.stops[msg.stop_reason] = (o.stops[msg.stop_reason] ?? 0) + 1;
    o.tin += msg.usage.input_tokens; o.tout += msg.usage.output_tokens; o.in_max = Math.max(o.in_max, msg.usage.input_tokens); o.out_max = Math.max(o.out_max, msg.usage.output_tokens);
    let a = null; try { a = JSON.parse(msg.content.filter((b) => b.type === "text").map((b) => b.text).join("")); } catch { /* not usable */ }
    if (msg.stop_reason === "end_turn" && typeof a?.probability_yes === "number" && a.probability_yes >= 0 && a.probability_yes <= 1) o.usable++;
  }
  for (const o of Object.values(out)) { const [pin, pout] = BATCH_PRICE[o.model] ?? [0, 0]; o.usd = (o.tin * pin + o.tout * pout) / 1e6; }
  return out;
}

const isMain = process.argv[1] && fileURLToPath(import.meta.url).toLowerCase() === process.argv[1].toLowerCase();
const mode = isMain ? process.argv.slice(2) : ["--imported"];

if (mode[0] === "--dry-run" && SETS.includes(mode[1])) {
  const reqs = requestsFor(mode[1]);
  const dir = join(ROOT, "data", "private", "616-dry"); mkdirSync(dir, { recursive: true });
  const text = reqs.map((r) => JSON.stringify(r)).join("\n") + "\n";
  writeFileSync(join(dir, `${mode[1]}.jsonl`), text);
  const by = config.models.map((m) => `${m.short} ${reqs.filter((r) => r.params.model === m.id).length}`).join(", ");
  console.log(`dry run, set "${mode[1]}": ${reqs.length} requests (${by}), worst case USD ${worstCase(reqs).toFixed(2)}, sha256 ${sha(text).slice(0, 16)}, written to data/private/616-dry/${mode[1]}.jsonl. Nothing sent.`);
} else if (mode[0] === "--count") {
  const api = await client();
  for (const m of config.models) {
    const mine = SETS.flatMap((s) => requestsFor(s)).filter((r) => r.params.model === m.id);
    const longest = mine.reduce((a, b) => (b.params.messages[0].content.length > a.params.messages[0].content.length ? b : a));
    const { max_tokens, ...rest } = longest.params;
    console.log(`  ${m.id}: ${(await api.messages.countTokens(rest)).input_tokens} input tokens for the longest item (limits used for the worst case: ${SETS.map((x) => `${x} ${config.sets[x].input_tokens_most}`).join(", ")})`);
  }
} else if (mode[0] === "--freeze") {
  if (existsSync(FROZEN)) { console.error("frozen-hashes.json exists: the files are frozen once. Nothing written."); process.exit(2); }
  const now = fileHashes();
  if (Object.values(now).includes("missing")) { console.error("a file to freeze is missing. Nothing written."); process.exit(2); }
  writeFileSync(FROZEN, JSON.stringify({ what: "SHA-256 of the files that decide what record 616 sends and how it is scored, with line endings left out", sha256: now }, null, 1) + "\n");
  console.log("frozen-hashes.json written:"); for (const [f, h] of Object.entries(now)) console.log(`  ${f}: ${h.slice(0, 16)}`);
} else if (mode[0] === "--send" && SETS.includes(mode[1])) {
  const set = mode[1];
  const approval = existsSync(join(RECORD, "approval.json")) ? JSON.parse(readFileSync(join(RECORD, "approval.json"), "utf8"))[set] : null;
  const reqs = requestsFor(set);
  const worst = worstCase(reqs);
  const refused = sendProblem({ set, approval, alreadySent: existsSync(join(RUNS, set, "requests.jsonl")), frozen: set === "full" ? frozenProblem(frozenText()) : null, worst });
  if (refused) { console.error(refused.message); process.exit(refused.code); }
  save(set, "requests.jsonl", reqs.map((r) => JSON.stringify(r)).join("\n") + "\n");
  save(set, "inputs.json", JSON.stringify({ set, requests: reqs.length, worst_case_usd: Number(worst.toFixed(2)), approved_max_usd: approval.max_usd, files_sha256: fileHashes(), settings: { effort: config.effort, max_tokens: Object.fromEntries(config.models.map((m) => [m.short, limit(set, m)])) } }, null, 1) + "\n");
  const api = await client({ maxRetries: 0 });            // one attempt only: a retry after a lost reply could create a second batch
  const batch = await api.messages.batches.create({ requests: reqs });
  save(set, "batch.json", JSON.stringify({ id: batch.id, created_at: batch.created_at, expires_at: batch.expires_at, requests: reqs.length }, null, 1) + "\n");
  console.log(`set "${set}": ${reqs.length} requests sent as batch ${batch.id} (worst case USD ${worst.toFixed(2)})`);
} else if (mode[0] === "--batches") {
  const api = await client();
  let n = 0;
  for await (const b of api.messages.batches.list({ limit: 20 })) {
    console.log(`  ${b.id}  created ${b.created_at}  ${b.processing_status}  ${JSON.stringify(b.request_counts)}`);
    if (++n >= 20) break;
  }
  console.log(`${n} most recent batches of this workspace listed. Nothing sent.`);
} else if (mode[0] === "--collect") {
  const waiting = SETS.filter((s) => existsSync(join(RUNS, s, "batch.json")) && !existsSync(join(RUNS, s, "results.jsonl")));
  if (!waiting.length) { console.log("no batch is waiting for its results"); process.exit(0); }
  const api = await client();
  for (const set of waiting) {
    const { id } = JSON.parse(readFileSync(join(RUNS, set, "batch.json"), "utf8"));
    const batch = await api.messages.batches.retrieve(id);
    if (batch.processing_status !== "ended") { console.log(`set "${set}": batch ${id} is still ${batch.processing_status}`); continue; }
    const lines = [];
    for await (const result of await api.messages.batches.results(id)) lines.push(JSON.stringify(result));
    save(set, "results.jsonl", lines.sort().join("\n") + "\n");
    console.log(`set "${set}": ${lines.length} raw results saved (${JSON.stringify(batch.request_counts)})`);
  }
} else if (mode[0] === "--check" && SETS.includes(mode[1])) {
  const file = join(RUNS, mode[1], "results.jsonl");
  if (!existsSync(file)) { console.error(`no saved results for the set "${mode[1]}"`); process.exit(2); }
  let total = 0;
  for (const [name, r] of Object.entries(check(readFileSync(file, "utf8").trim().split("\n").map((l) => JSON.parse(l))))) {
    total += r.usd;
    console.log(`  ${name}: ${r.usable} of ${r.requests} usable; stop reasons ${JSON.stringify(r.stops)}; input tokens ${Math.round(r.tin / r.requests)} mean and ${r.in_max} most, output ${Math.round(r.tout / r.requests)} mean and ${r.out_max} most; USD ${r.usd.toFixed(3)}`);
  }
  console.log(`  all: USD ${total.toFixed(3)} at batch prices, from the tokens the API reported`);
} else if (mode[0] !== "--imported") {
  console.error(`usage: node scripts/calibrate-616.mjs --dry-run <set> | --count | --freeze | --send <set> | --batches | --collect | --check <set>   (sets: ${SETS.join(", ")})`); process.exit(2);
}
