"""Record 407: scores the registered batch, once.

  python score.py --results data/runs/full/results.jsonl

Refuses if data/result.json exists or if a frozen file differs. Prints and writes the verdicts."""
import argparse, hashlib, json, math, pathlib, sys
from fractions import Fraction
import codes

MODELS = {"haiku-5-5": "claude-haiku-5-5", "sonnet-5-6": "claude-sonnet-5-6"}
CODES = ("surface5", "plain24")
LEAST = (1, 2, 3, 4, 5)
PER_CELL = 12
P1_SHARE = Fraction(90, 100)            # P1: Sonnet gives a smallest set on at least this share of the items that need 1 to 3 flips
P2_DROP = Fraction(20, 100)             # P2: Haiku's share on items needing 1 or 2 flips, less its share on items needing 4 or 5, is at least this
P3_GAP = Fraction(10, 100)              # P3: Haiku's share on the surface code, less its share on the unstructured code, is at least this
P4_LEVEL = 0.01             # P4: Sonnet gives a smallest set where Haiku does not more often than the reverse, one-sided exact sign test
VOID_LOST = 0.05            # more than this share of requests without any message: no verdict
VOID_REFUSED = 0.15         # more than this share of either model's requests declined: no verdict
FROZEN = ("codes.py", "score.py", "data/items-registered.json")


def answer(r):
    """(list of bits or None, why not): the answer of one raw batch result."""
    if r.get("result", {}).get("type") != "succeeded":
        return None, "no message"
    msg = r["result"]["message"]
    if msg.get("stop_reason") != "end_turn":
        return None, {"max_tokens": "cut off", "refusal": "declined"}.get(msg.get("stop_reason"), "not ended normally")
    try:
        return json.loads("".join(b["text"] for b in msg["content"] if b["type"] == "text"))["flip"], None
    except (ValueError, KeyError, TypeError):
        return None, "not in the format"


def sign_test(wins, losses):
    """One-sided exact p-value: the chance of at least `wins` of wins + losses fair coin flips."""
    n = wins + losses
    return 1.0 if n == 0 else sum(math.comb(n, k) for k in range(wins, n + 1)) / 2 ** n


def share(flags):
    """(number true, number, share) of a list of true/false; the share of an empty list is None."""
    flags = list(flags)
    return {"smallest": sum(flags), "of": len(flags), "share": (sum(flags) / len(flags)) if flags else None}


def score(lines, items):
    by_id = {i["id"]: i for i in items}
    cells = [(i["code"], i["least"]) for i in items]
    if len(by_id) != len(items) or len(items) != PER_CELL * len(CODES) * len(LEAST) or any(cells.count((c, m)) != PER_CELL for c in CODES for m in LEAST):
        raise ValueError("the items are not 12 in each of the ten cells")
    for i in items:
        if codes.least(i["code"], i["syndrome"]) != i["least"]:
            raise ValueError(f"the least weight of {i['id']} is not the one in the file")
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
    total = len(MODELS) * len(items)
    verdict = {m: {} for m in MODELS}           # per item: 'smallest', 'more than needed', 'wrong checks', or why there is no answer
    for m in MODELS:
        for i in items:
            a, why = got[m].get(i["id"], (None, "no message"))
            verdict[m][i["id"]] = why or codes.judge(i["code"], i["syndrome"], a)
    lost = sum(v == "no message" for m in MODELS for v in verdict[m].values())
    declined = {m: sum(v == "declined" for v in verdict[m].values()) for m in MODELS}
    out = {"requests_expected": total, "requests_without_a_message": lost, "declined": declined,
           "void": lost > VOID_LOST * total or any(n > VOID_REFUSED * len(items) for n in declined.values()), "models": {}, "cells": {}}
    ok = lambda m, i: verdict[m][i["id"]] == "smallest"
    s, h = "sonnet-5-6", "haiku-5-5"
    exact = lambda a: Fraction(a["smallest"], a["of"])                                    # thresholds are compared in exact arithmetic
    gap = lambda a, b: None if not a["of"] or not b["of"] else float(exact(a) - exact(b))
    least_gap = lambda a, b, need: bool(a["of"] and b["of"]) and exact(a) - exact(b) >= need

    def predictions(left_out):
        """P1 to P4 and the claim, with the requests whose outcome is in `left_out` taken out of the counts."""
        counted = {m: [i for i in items if verdict[m][i["id"]] not in left_out] for m in MODELS}
        part = lambda m, keep: share(ok(m, i) for i in counted[m] if keep(i))
        r = {}
        p1 = part(s, lambda i: i["least"] <= 3)
        r["P1"] = {**p1, "verdict": "holds" if p1["of"] and exact(p1) >= P1_SHARE else "falsified"}
        few, many = part(h, lambda i: i["least"] <= 2), part(h, lambda i: i["least"] >= 4)
        r["P2"] = {"needing_1_or_2": few, "needing_4_or_5": many, "drop": gap(few, many), "verdict": "holds" if least_gap(few, many, P2_DROP) else "falsified"}
        surf, plain = part(h, lambda i: i["code"] == "surface5"), part(h, lambda i: i["code"] == "plain24")
        r["P3"] = {"surface5": surf, "plain24": plain, "gap": gap(surf, plain), "verdict": "holds" if least_gap(surf, plain, P3_GAP) else "falsified"}
        both = [i for i in counted[s] if i in counted[h]]
        only_s = sum(ok(s, i) and not ok(h, i) for i in both)
        only_h = sum(ok(h, i) and not ok(s, i) for i in both)
        p = sign_test(only_s, only_h)
        r["P4"] = {"items_counted_for_both": len(both), "smallest_by_sonnet_only": only_s, "smallest_by_haiku_only": only_h, "p": p, "verdict": "holds" if p < P4_LEVEL else "falsified"}
        r["claim"] = "supported" if r["P1"]["verdict"] == r["P2"]["verdict"] == "holds" else "not supported"
        return r, part

    main_, part = predictions(("declined", "no message"))     # a declined or lost request says nothing about decoding
    for m in MODELS:
        kinds = {}
        for v in verdict[m].values():
            kinds[v] = kinds.get(v, 0) + 1
        out["models"][m] = {"model_ids_reported": sorted(x for x in reported[m] if x), "answers": kinds, "all": part(m, lambda i: True)}
    for c in CODES:
        for least in LEAST:
            out["cells"][f"{c}, {least} flips"] = {m: part(m, lambda i: (i["code"], i["least"]) == (c, least)) for m in MODELS}
    out.update(main_)
    strict = predictions(("no message",))[0]                   # reported beside the verdicts: the same with declined requests counted as failures
    out["if_declined_counted_as_failures"] = {k: (strict[k] if k == "claim" else strict[k]["verdict"]) for k in ("P1", "P2", "P3", "P4", "claim")}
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
        json.dumps(out)
    except Exception as e:                       # a wrong or damaged file must never leave a half result behind
        sys.exit(f"Refused: {type(e).__name__}: {e}. Nothing was written.")
    out["inputs"] = {"results_sha256": hashlib.sha256(raw).hexdigest()}
    result.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("void", "requests_without_a_message", "declined", "P1", "P2", "P3", "P4", "claim")}, indent=1))


if __name__ == "__main__":
    main()
