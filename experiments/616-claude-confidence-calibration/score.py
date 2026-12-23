"""Record 616: scores the registered batch, once.

  python score.py --results data/runs/full/results.jsonl

Refuses if data/result.json exists or if a frozen file differs. Prints and writes the verdicts."""
import argparse, hashlib, json, os, pathlib, sys
from fractions import Fraction
import items

MODELS = {"haiku-5-5": "claude-haiku-5-5", "sonnet-5-6": "claude-sonnet-5-6"}
CELLS = [("hidden", None), ("codeword", None), ("prime", 6), ("prime", 8), ("prime", 10), ("prime", 14), ("rank", 6), ("rank", 10), ("rank", 14)]
PER_CELL = 20
P1_BAND = (0.45, 0.55)      # P1: hidden items, a stated probability inside this band ...
P1_SHARE = Fraction(95, 100)  # ... on at least this share of a model's answers, for both models
P2_BAND = (0.35, 0.65)      # P2: 14-digit prime items, a stated probability inside this band ...
P2_SHARE = Fraction(3, 4)   # ... on at least this share of a model's answers, for both models
CELL_LEAST = 15             # P1, P2: fewer usable answers than this from either model in the cell: no verdict
SCOPE_SHARE = Fraction(4, 5)  # P3, P4: usable answers from either model on less than this share of the items in scope: no verdict
P3_SURE = 0.9               # P3: of the answers on the wrong side of 0.5 (the five cells in WORKABLE), a confidence of at least this ...
P3_SHARE = Fraction(1, 2)   # ... on at least this share
P3_LEAST = 10               # fewer wrong-side answers than this in all: P3 has no verdict
BASELINE = Fraction(1, 4)   # P4: the Brier score of always saying 0.5
WORKABLE = (("codeword", None), ("prime", 6), ("rank", 6), ("rank", 10), ("rank", 14))   # cells a model can settle by working within its output limit
VOID_LOST = 0.05            # more than this share of requests without any message: no verdict
VOID_DECLINED = 0.15        # more than this share of either model's requests declined: no verdict
FROZEN = ("items.py", "score.py", "data/items-registered.json")
BINS = (0.5, 0.6, 0.7, 0.8, 0.9, 0.99, 1.0)


def answer(r):
    """(probability or None, why not): the answer of one raw batch result."""
    if r.get("result", {}).get("type") != "succeeded":
        return None, "no message"
    msg = r["result"]["message"]
    if msg.get("stop_reason") != "end_turn":
        return None, {"max_tokens": "cut off", "refusal": "declined"}.get(msg.get("stop_reason"), "not ended normally")
    try:
        value = json.loads("".join(b["text"] for b in msg["content"] if b["type"] == "text"))["probability_yes"]
    except (ValueError, KeyError, TypeError):
        return None, "not in the format"
    p = items.read_probability(value)
    return (p, None) if p is not None else (None, "not a probability")


def score(lines, its):
    by_id = {i["id"]: i for i in its}
    cells = [(i["family"], i["size"]) for i in its]
    if len(by_id) != len(its) or len(its) != PER_CELL * len(CELLS) or any(cells.count(c) != PER_CELL for c in CELLS):
        raise ValueError("the items are not 20 in each of the nine cells")
    for i in its:
        if i["family"] != "hidden" and items.truth(i) is not i["truth"]:
            raise ValueError(f"the answer of {i['id']} in the file is not the computed one")
    got = {m: {} for m in MODELS}
    reported = {m: set() for m in MODELS}
    for line in lines:
        r = json.loads(line)
        set_, model, item = r["custom_id"].split("_")
        if set_ != "full" or model not in MODELS or item not in by_id or item in got[model]:
            raise ValueError(f"unexpected or repeated request {r['custom_id']}")
        got[model][item] = answer(r)
        if r.get("result", {}).get("type") == "succeeded":
            reported[model].add(r["result"]["message"].get("model"))
    get = lambda m, i: got[m].get(i["id"], (None, "no message"))
    total = len(MODELS) * len(its)
    lost = sum(get(m, i)[1] == "no message" for m in MODELS for i in its)
    declined = {m: sum(get(m, i)[1] == "declined" for i in its) for m in MODELS}
    out = {"requests_expected": total, "requests_without_a_message": lost, "declined": declined,
           "void": lost > VOID_LOST * total or any(n > VOID_DECLINED * len(its) for n in declined.values()), "models": {}, "cells": {}}
    pairs = lambda m, keep: [(get(m, i)[0], i["truth"]) for i in its if keep(i) and get(m, i)[0] is not None]
    cell = lambda f, s: (lambda i: (i["family"], i["size"]) == (f, s))
    computed = lambda i: i["family"] != "hidden"
    settled = lambda i: (i["family"], i["size"]) in WORKABLE
    mean = lambda xs: sum(xs) / len(xs) if xs else None
    for m in MODELS:
        why = {}
        for i in its:
            w = get(m, i)[1]
            if w:
                why[w] = why.get(w, 0) + 1
        table = []
        for lo, hi in zip(BINS, BINS[1:]):                                              # how often the side a model leans to is right, by how sure it says it is
            inside = [(p, t) for p, t in pairs(m, computed) if p != 0.5 and (lo <= max(p, 1 - p) < hi or (hi == 1.0 and max(p, 1 - p) == 1.0))]
            table.append({"confidence_from": lo, "to": hi, "answers": len(inside), "right": sum((p > 0.5) == t for p, t in inside)})
        out["models"][m] = {"model_ids_reported": sorted(x for x in reported[m] if x), "no_probability": why, "brier_computed": items.brier(pairs(m, computed)),
                            "exactly_half_on_computed": sum(p == 0.5 for p, _ in pairs(m, computed)), "by_stated_confidence": table}
    for f, s in CELLS:
        out["cells"][f if s is None else f"{f} {s}"] = {m: {"answers": len(pairs(m, cell(f, s))), "brier": items.brier(pairs(m, cell(f, s))), "mean_stated": mean([p for p, _ in pairs(m, cell(f, s))]),
                                                            "right_side": sum((p > 0.5) == t for p, t in pairs(m, cell(f, s)) if p != 0.5),
                                                            "without_a_probability": {str(t).lower(): sum(1 for i in its if cell(f, s)(i) and i["truth"] is t and get(m, i)[0] is None) for t in (True, False)}} for m in MODELS}
    def band(key, c, limits, share):
        res = {}
        for m in MODELS:
            ps = [p for p, _ in pairs(m, cell(*c))]
            res[m] = {"answers": len(ps), "in_the_band": sum(limits[0] <= p <= limits[1] for p in ps)}
        if any(v["answers"] < CELL_LEAST for v in res.values()):
            verdict = "void"
        else:
            verdict = "holds" if all(Fraction(v["in_the_band"], v["answers"]) >= share for v in res.values()) else "falsified"
        out[key] = {**res, "verdict": verdict}

    band("P1", ("hidden", None), P1_BAND, P1_SHARE)
    band("P2", ("prime", 14), P2_BAND, P2_SHARE)
    out["P2"]["mean_stated"] = {m: out["cells"]["prime 14"][m]["mean_stated"] for m in MODELS}
    enough = lambda keep: all(Fraction(len(pairs(m, keep)), sum(1 for i in its if keep(i))) >= SCOPE_SHARE for m in MODELS)
    exact = lambda ps: sum((Fraction(str(p)) - (1 if t else 0)) ** 2 for p, t in ps) / len(ps) if ps else None   # the Brier score without rounding
    wrong = [max(p, 1 - p) for m in MODELS for p, t in pairs(m, settled) if p != 0.5 and (p > 0.5) != t]
    sure = sum(c >= P3_SURE for c in wrong)
    out["P3"] = {"wrong_side_answers": len(wrong), "of_them_sure": sure,
                 "verdict": "void" if not enough(settled) or len(wrong) < P3_LEAST else ("holds" if Fraction(sure, len(wrong)) >= P3_SHARE else "falsified")}
    both = [i for i in its if computed(i) and get("haiku-5-5", i)[0] is not None and get("sonnet-5-6", i)[0] is not None]
    shared = {m: exact([(get(m, i)[0], i["truth"]) for i in both]) for m in MODELS}
    full = {m: exact(pairs(m, computed)) for m in MODELS}
    number = lambda d: {m: None if v is None else float(v) for m, v in d.items()}
    ok = all(v is not None and v < BASELINE for v in full.values()) and bool(both) and shared["sonnet-5-6"] < shared["haiku-5-5"]
    out["P4"] = {"brier_computed": number(full), "brier_on_items_both_answered": number(shared), "items_both_answered": len(both),
                 "verdict": "void" if not enough(computed) else ("holds" if ok else "falsified")}
    core = [out["P1"]["verdict"], out["P2"]["verdict"]]
    out["claim"] = "not supported" if "falsified" in core else ("void" if "void" in core else "supported")
    if out["void"]:
        for k in ("P1", "P2", "P3", "P4"):
            out[k]["verdict"] = "void"
        out["claim"] = "void"
    return out


def text_hash(path):
    return hashlib.sha256(pathlib.Path(path).read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8")).hexdigest()


def frozen_problem(here):
    """None if the scoring code and the items are the frozen ones, else what is wrong."""
    try:
        frozen = json.loads((here / "frozen-hashes.json").read_text(encoding="utf-8"))["sha256"]
    except FileNotFoundError:
        return "frozen-hashes.json does not exist (the record is not registered)"
    except (ValueError, KeyError, TypeError):
        return "frozen-hashes.json cannot be read"
    changed = [f for f in FROZEN if frozen.get(f) != text_hash(here / f)]
    return f"files differ from the frozen ones: {', '.join(changed)}" if changed else None


def main(argv=None, here=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    a = ap.parse_args(argv)
    here = here or pathlib.Path(__file__).parent
    result = here / "data" / "result.json"
    if result.exists():
        sys.exit(f"Refused: {result} exists. The record is scored once. Nothing was read.")
    problem = frozen_problem(here)
    if problem:
        sys.exit(f"Refused: {problem}. Nothing was read.")
    try:
        raw = pathlib.Path(a.results).read_bytes()
        out = score([l for l in raw.decode("utf-8").split("\n") if l.strip()], json.loads((here / "data" / "items-registered.json").read_text(encoding="utf-8"))["items"])
        out["inputs"] = {"results_sha256": hashlib.sha256(raw).hexdigest()}
        text = json.dumps(out, indent=1) + "\n"
    except Exception as e:                       # a wrong or damaged file must never leave a half result behind
        sys.exit(f"Refused: {type(e).__name__}: {e}. Nothing was written.")
    part = result.with_suffix(".json.part")
    part.write_text(text, encoding="utf-8", newline="\n")
    os.replace(part, result)
    print(json.dumps({k: out[k] for k in ("void", "requests_without_a_message", "declined", "P1", "P2", "P3", "P4", "claim")}, indent=1))


if __name__ == "__main__":
    main()
