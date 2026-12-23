"""Record 206: scores the registered batch, once.

  python score.py --results data/runs/full/results.jsonl

Refuses if data/result.json exists or if a frozen file differs. Prints and writes the verdicts."""
import argparse, hashlib, json, math, pathlib, statistics, sys
import signals

MODELS = {"haiku-5-5": "claude-haiku-5-5", "sonnet-5-6": "claude-sonnet-5-6"}
CELLS = [(n, snr) for snr in (20, 0) for n in (32, 64, 128)]
PER_CELL = 30
P1_MISSES_MOST = 2          # P1: Sonnet, each 20 dB cell: at most this many answers off by more than one bin or missing ...
P1_MEDIAN_MOST = 2.0        # ... and a median absolute error of at most this many bounds
P2_LEVEL = 0.01             # P2: Haiku misses more tones than Sonnet, one-sided exact sign test on the tones only one of them misses
P3_MEDIAN_OVER = 2.0        # P3: Haiku, 64 and 128 samples at 20 dB: median absolute error above this many bounds
P4_RATIO_LEAST = 4.0        # P4: Sonnet at 20 dB: median error at 32 samples at least this many times the one at 128
P5_NEAR = 2.0               # P5: Sonnet at 0 dB: within this many bounds of the least-squares fit's answer ...
P5_LEAST = 68               # ... on at least this many of the 90 tones
VOID_SHARE = 0.05           # more than this share of requests without any message: no verdict
FROZEN = ("signals.py", "score.py", "data/items-registered.json")


def answer(r):
    """(frequency or None, why not): the answer of one raw batch result."""
    if r.get("result", {}).get("type") != "succeeded":
        return None, "no message"
    msg = r["result"]["message"]
    if msg.get("stop_reason") != "end_turn":
        return None, "cut off" if msg.get("stop_reason") == "max_tokens" else "not ended normally"
    try:
        f = json.loads("".join(b["text"] for b in msg["content"] if b["type"] == "text"))["frequency_hz"]
    except (ValueError, KeyError, TypeError):
        return None, "not in the format"
    try:
        bad = isinstance(f, bool) or not isinstance(f, (int, float)) or not math.isfinite(f) or f < 0
    except OverflowError:                        # an integer too large for a float
        bad = True
    if bad:
        return None, "not a frequency"
    return float(f), None


def sign_test(wins, losses):
    """One-sided exact p-value: the chance of at least `wins` of wins + losses fair coin flips."""
    n = wins + losses
    return 1.0 if n == 0 else sum(math.comb(n, k) for k in range(wins, n + 1)) / 2 ** n


def median_abs(errors):
    """Median absolute error; a missing answer (None) counts as infinitely far off."""
    return statistics.median(math.inf if e is None else abs(e) for e in errors)


def score(lines, items):
    by_id = {i["id"]: i for i in items}
    if len(items) != PER_CELL * len(CELLS) or any([(i["n"], i["snr_db"]) for i in items].count(c) != PER_CELL for c in CELLS):
        raise ValueError("the items are not 30 tones in each of the six cells")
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
    lost = sum(1 for m in MODELS for i in by_id if got[m].get(i, (None, "no message"))[1] == "no message")
    out = {"requests_expected": total, "requests_without_a_message": lost, "void": lost > VOID_SHARE * total, "cells": {}, "models": {}}
    fit = {i["id"]: float(signals.least_squares_frequency(signals.parse(i["prompt"].split("\n\n")[1]))) for i in items}   # plain floats: the result is written as JSON
    miss = {m: {} for m in MODELS}
    err = {m: {} for m in MODELS}
    for m in MODELS:
        why = {}
        for i in items:
            f, w = got[m].get(i["id"], (None, "no message"))
            if w:
                why[w] = why.get(w, 0) + 1
            err[m][i["id"]] = None if f is None else f - i["truth_hz"]
            miss[m][i["id"]] = f is None or abs(f - i["truth_hz"]) > signals.FS / i["n"]
        out["models"][m] = {"model_ids_reported": sorted(x for x in reported[m] if x), "no_usable_answer": why, "missed": sum(miss[m].values())}
    for n, snr in CELLS:
        ids = [i["id"] for i in items if (i["n"], i["snr_db"]) == (n, snr)]
        bound = signals.bound_hz(n, snr)
        cell = {"bound_hz": bound, "bin_hz": signals.FS / n,
                "fit": {"median_abs_in_bounds": median_abs([fit[x] - by_id[x]["truth_hz"] for x in ids]) / bound,
                        "missed": sum(abs(fit[x] - by_id[x]["truth_hz"]) > signals.FS / n for x in ids)}}
        for m in MODELS:
            kept = [err[m][x] for x in ids if not miss[m][x]]
            cell[m] = {"missed": sum(miss[m][x] for x in ids), "no_answer": sum(err[m][x] is None for x in ids),
                       "median_abs_in_bounds": median_abs([err[m][x] for x in ids]) / bound,
                       "rms_of_the_rest_in_bounds": (math.sqrt(sum(e * e for e in kept) / len(kept)) / bound) if kept else None,
                       "within_near_of_the_fit": sum(err[m][x] is not None and abs(err[m][x] + by_id[x]["truth_hz"] - fit[x]) <= P5_NEAR * bound for x in ids)}
        out["cells"][f"{n} samples, {snr} dB"] = cell
    c = lambda n, snr, m: out["cells"][f"{n} samples, {snr} dB"][m]
    s = "sonnet-5-6"
    h = "haiku-5-5"
    p1 = {f"{n} samples": {"missed": c(n, 20, s)["missed"], "median_abs_in_bounds": c(n, 20, s)["median_abs_in_bounds"]} for n in (32, 64, 128)}
    out["P1"] = {"cells": p1, "verdict": "holds" if all(v["missed"] <= P1_MISSES_MOST and v["median_abs_in_bounds"] <= P1_MEDIAN_MOST for v in p1.values()) else "falsified"}
    only_h = sum(miss[h][x] and not miss[s][x] for x in by_id)
    only_s = sum(miss[s][x] and not miss[h][x] for x in by_id)
    p = sign_test(only_h, only_s)
    out["P2"] = {"missed_by_haiku_only": only_h, "missed_by_sonnet_only": only_s, "p": p, "verdict": "holds" if p < P2_LEVEL else "falsified"}
    p3 = {f"{n} samples": c(n, 20, h)["median_abs_in_bounds"] for n in (64, 128)}
    out["P3"] = {"median_abs_in_bounds": p3, "verdict": "holds" if all(v > P3_MEDIAN_OVER for v in p3.values()) else "falsified"}
    small, large = (c(n, 20, s)["median_abs_in_bounds"] * signals.bound_hz(n, 20) for n in (32, 128))
    ratio = math.inf if large == 0 else small / large
    out["P4"] = {"median_hz_at_32": small, "median_hz_at_128": large, "ratio": ratio, "verdict": "holds" if math.isfinite(small) and ratio >= P4_RATIO_LEAST else "falsified"}
    near = sum(c(n, 0, s)["within_near_of_the_fit"] for n in (32, 64, 128))
    out["P5"] = {"within_near_of_the_fit": near, "of": 3 * PER_CELL, "verdict": "holds" if near >= P5_LEAST else "falsified"}
    out["claim"] = "supported" if out["P1"]["verdict"] == out["P2"]["verdict"] == "holds" else "not supported"
    if out["void"]:
        for k in ("P1", "P2", "P3", "P4", "P5"):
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


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    a = ap.parse_args(argv)
    here = pathlib.Path(__file__).parent
    result = here / "data" / "result.json"
    if result.exists():
        sys.exit(f"Refused: {result} exists. The record is scored once. Nothing was read.")
    problem = frozen_problem(here)
    if problem:
        sys.exit(f"Refused: {problem}. Nothing was read.")
    try:
        raw = pathlib.Path(a.results).read_bytes()
        out = score([l for l in raw.decode("utf-8").split("\n") if l.strip()], json.loads((here / "data" / "items-registered.json").read_text(encoding="utf-8"))["items"])
    except Exception as e:                       # a wrong or damaged file must never leave a half result behind
        sys.exit(f"Refused: {type(e).__name__}: {e}. Nothing was written.")
    out["inputs"] = {"results_sha256": hashlib.sha256(raw).hexdigest()}
    result.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("void", "requests_without_a_message", "P1", "P2", "P3", "P4", "P5", "claim")}, indent=1))


if __name__ == "__main__":
    main()
