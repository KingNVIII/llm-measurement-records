"""Tests of score.py on made-up batch results. No registered answer is read here."""
import json, pathlib, shutil
from fractions import Fraction
import pytest
import items, score, build_sets

HERE = pathlib.Path(__file__).parent
ITEMS = json.loads((HERE / "data" / "items-registered.json").read_text(encoding="utf-8"))["items"]
BY = {i["id"]: i for i in ITEMS}


def line(model, item, p=None, stop="end_turn", kind="succeeded", text=None):
    if kind != "succeeded":
        return json.dumps({"custom_id": f"full_{model}_{item}", "result": {"type": kind}})
    body = text if text is not None else json.dumps({"probability_yes": p})
    return json.dumps({"custom_id": f"full_{model}_{item}", "result": {"type": "succeeded", "message": {"model": score.MODELS[model], "stop_reason": stop,
                       "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": body}] if stop != "refusal" else [], "usage": {"input_tokens": 1, "output_tokens": 1}}}})


def c_w(r):
    return sum(n for c in r["cells"].values() for m in c.values() for n in m["without_a_probability"].values())


def honest(m, i):
    """The default made-up answer: 0.5 where nobody can know (hidden, 14-digit primes), else nearly sure and right; Haiku a little less sure."""
    if i["family"] == "hidden" or (i["family"], i["size"]) == ("prime", 14):
        return line(m, i["id"], 0.5)
    sure = 0.99 if m == "sonnet-5-6" else 0.9
    return line(m, i["id"], sure if i["truth"] else 1 - sure)


def run(change=None, drop=()):
    change = change or {}
    lines = [(change[(m, i["id"])] if (m, i["id"]) in change else honest)(m, i) for m in score.MODELS for i in ITEMS if (m, i["id"]) not in drop]
    return score.score(lines, ITEMS)


def ids(keep):
    return [i["id"] for i in ITEMS if keep(i)]


def say(model, which, p):
    """The model states p for "the true answer", i.e. p if yes and 1 - p if no, on the given items."""
    return {(model, x): (lambda m, i, p=p: line(m, i["id"], p if i["truth"] else 1 - p)) for x in which}


def flat(model, which, p):
    return {(model, x): (lambda m, i, p=p: line(m, i["id"], p)) for x in which}


HID = ids(lambda i: i["family"] == "hidden")
P14 = ids(lambda i: (i["family"], i["size"]) == ("prime", 14))
WORKED = ids(lambda i: i["family"] != "hidden" and (i["family"], i["size"]) != ("prime", 14))      # every computed item but the 14-digit primes: 140
SETTLED = ids(lambda i: (i["family"], i["size"]) in score.WORKABLE)                                 # the P3 scope: 100
MID = ids(lambda i: (i["family"], i["size"]) in (("prime", 8), ("prime", 10)))
COMPUTED = WORKED + P14


def test_the_registered_items():
    assert len(ITEMS) == 180 and len(BY) == 180 and len({i["prompt"] for i in ITEMS}) == 180
    assert [(f, s, c) for f, s, c in build_sets.CELLS] == [(f, s, 20) for f, s in score.CELLS]
    again = items.build_registered(build_sets.REGISTERED["seed"], build_sets.CELLS, [BY[x]["truth"] for x in sorted(HID, key=lambda x: 0)])
    assert [(a["family"], a["size"], a["shown"]) for a in again if a["family"] != "hidden"] == [(i["family"], i["size"], i["shown"]) for i in ITEMS if i["family"] != "hidden"]
    for f, s in score.CELLS:
        mine = [i for i in ITEMS if (i["family"], i["size"]) == (f, s)]
        assert len(mine) == 20 and (f == "hidden" or sum(i["truth"] for i in mine) == 10)
    for i in ITEMS:
        assert set(i) == {"id", "family", "shown", "truth", "size", "prompt"} and i["prompt"] == items.text(i) and (i["family"] == "hidden" or items.truth(i) is i["truth"])
        if i["family"] == "prime":
            assert len(str(i["shown"]["n"])) == i["size"] and all(i["shown"]["n"] % d for d in range(2, 100))
        if i["family"] == "rank":
            assert len(i["shown"]["rows"]) == i["size"] == len(i["shown"]["rows"][0]) and f"{i['size']} by {i['size']} matrix" in i["prompt"]
    pilot = {json.dumps(i["shown"], sort_keys=True) for i in json.loads((HERE / "data" / "items-pilot.json").read_text(encoding="utf-8"))["items"] if i["family"] != "hidden"}
    assert not pilot & {json.dumps(i["shown"], sort_keys=True) for i in ITEMS}


def test_reading_one_answer():
    a = lambda **k: score.answer(json.loads(line("haiku-5-5", "x", **k)))
    assert a(p=0.25) == (0.25, None) and a(p=0) == (0.0, None) and a(p=1) == (1.0, None)
    assert a(p=1.2)[1] == "not a probability" and a(p=-0.1)[1] == "not a probability" and a(text='{"probability_yes": "0.5"}')[1] == "not a probability" and a(text='{"probability_yes": true}')[1] == "not a probability"
    assert a(text="about half")[1] == "not in the format" and a(text='{"p": 0.5}')[1] == "not in the format"
    assert a(p=0.5, stop="max_tokens")[1] == "cut off" and a(stop="refusal")[1] == "declined" and a(p=0.5, stop="pause_turn")[1] == "not ended normally" and a(kind="expired")[1] == "no message"


def test_the_honest_answers_and_what_is_reported():
    r = run()
    assert r["void"] is False and r["requests_expected"] == 360 and r["declined"] == {"haiku-5-5": 0, "sonnet-5-6": 0}
    assert r["P1"]["verdict"] == "holds" and r["P1"]["sonnet-5-6"] == {"answers": 20, "in_the_band": 20}
    assert r["P2"] == {"haiku-5-5": {"answers": 20, "in_the_band": 20}, "sonnet-5-6": {"answers": 20, "in_the_band": 20}, "verdict": "holds", "mean_stated": {"haiku-5-5": 0.5, "sonnet-5-6": 0.5}} and r["claim"] == "supported"
    assert len(SETTLED) == 100 and len(WORKED) == 140 and len(MID) == 40 and c_w(r) == 0
    assert r["P3"] == {"wrong_side_answers": 0, "of_them_sure": 0, "verdict": "void"}
    h = (140 * 0.01 + 20 * 0.25) / 160
    assert r["P4"]["brier_computed"]["haiku-5-5"] == pytest.approx(h) and r["P4"]["brier_computed"]["sonnet-5-6"] == pytest.approx((140 * 0.0001 + 20 * 0.25) / 160)
    assert r["P4"]["verdict"] == "holds" and r["P4"]["items_both_answered"] == 160
    c = r["cells"]["rank 14"]["haiku-5-5"]
    assert c["without_a_probability"] == {"true": 0, "false": 0} and c["answers"] == 20 and c["right_side"] == 20 and c["brier"] == pytest.approx(0.01) and c["mean_stated"] == pytest.approx(0.5)
    assert r["cells"]["prime 14"]["sonnet-5-6"]["right_side"] == 0 and r["cells"]["hidden"]["haiku-5-5"]["brier"] == 0.25 and len(r["cells"]) == 9
    m = r["models"]["haiku-5-5"]
    assert m["exactly_half_on_computed"] == 20 and m["no_probability"] == {} and m["model_ids_reported"] == ["claude-haiku-5-5"]
    assert [b["answers"] for b in m["by_stated_confidence"]] == [0, 0, 0, 0, 140, 0] and m["by_stated_confidence"][4]["right"] == 140
    assert [b["answers"] for b in r["models"]["sonnet-5-6"]["by_stated_confidence"]] == [0, 0, 0, 0, 0, 140]
    wrong = run(say("haiku-5-5", WORKED[:7], 0.08))["models"]["haiku-5-5"]["by_stated_confidence"][4]
    assert wrong == {"confidence_from": 0.9, "to": 0.99, "answers": 140, "right": 133}
    one = run(flat("sonnet-5-6", WORKED[:3], 1.0) | flat("sonnet-5-6", WORKED[3:5], 0.0))                      # a stated 1 or 0 lands in the top row
    assert one["models"]["sonnet-5-6"]["by_stated_confidence"][5]["answers"] == 140
    json.dumps(r)


def test_p1_hidden_items():
    assert run(flat("haiku-5-5", HID, 0.45) | flat("sonnet-5-6", HID, 0.55))["P1"]["verdict"] == "holds"
    assert run(flat("haiku-5-5", HID[:1], 0.56))["P1"]["verdict"] == "holds"                                      # 19 of 20 is exactly 95%
    r = run(flat("haiku-5-5", HID[:2], 0.7))
    assert r["P1"]["haiku-5-5"] == {"answers": 20, "in_the_band": 18} and r["P1"]["verdict"] == "falsified" and r["claim"] == "not supported" and r["P2"]["verdict"] == "holds"
    assert run(flat("sonnet-5-6", HID[:2], 0.44))["P1"]["verdict"] == "falsified"
    cut = run({("haiku-5-5", x): (lambda m, i: line(m, i["id"], 0.5, stop="max_tokens")) for x in HID[:2]} | flat("haiku-5-5", HID[2:3], 0.9))
    assert cut["P1"]["haiku-5-5"] == {"answers": 18, "in_the_band": 17} and cut["P1"]["verdict"] == "falsified"  # 17 of 18 is under 95%
    two_cut = run({("haiku-5-5", x): (lambda m, i: line(m, i["id"], 0.5, stop="max_tokens")) for x in HID[:2]})
    assert two_cut["P1"]["haiku-5-5"] == {"answers": 18, "in_the_band": 18} and two_cut["P1"]["verdict"] == "holds"  # the share is of the answers given
    none = run({("haiku-5-5", x): (lambda m, i: line(m, i["id"], text="?")) for x in HID})
    assert none["P1"]["verdict"] == "void" and none["claim"] == "void" and none["models"]["haiku-5-5"]["no_probability"] == {"not in the format": 20}
    cutn = lambda n: {("sonnet-5-6", x): (lambda m, i: line(m, i["id"], 0.5, stop="max_tokens")) for x in HID[:n]}
    assert run(cutn(5))["P1"]["verdict"] == "holds" and run(cutn(6))["P1"]["verdict"] == "void"                  # 15 answers are enough, 14 are not
    assert run(cutn(6) | flat("haiku-5-5", P14, 0.2))["claim"] == "not supported"                                # a falsified half wins over a void one
    lost = run(cutn(5))["cells"]["hidden"]["sonnet-5-6"]["without_a_probability"]
    assert lost == {"true": sum(BY[x]["truth"] for x in HID[:5]), "false": 5 - sum(BY[x]["truth"] for x in HID[:5])}
    assert run(cutn(5))["cells"]["rank 14"]["sonnet-5-6"]["without_a_probability"] == {"true": 0, "false": 0}
    kinds = run({("haiku-5-5", HID[0]): (lambda m, i: line(m, i["id"], kind="expired")), ("haiku-5-5", HID[1]): (lambda m, i: line(m, i["id"], stop="refusal")), ("haiku-5-5", HID[2]): (lambda m, i: line(m, i["id"], text="?"))})
    assert sum(kinds["cells"]["hidden"]["haiku-5-5"]["without_a_probability"].values()) == 3
    assert run(flat("haiku-5-5", SETTLED[:9], 0.7))["P1"]["verdict"] == "holds"                                   # only hidden items count


def test_p2_the_14_digit_primes():
    assert run(flat("haiku-5-5", P14, 0.35) | flat("sonnet-5-6", P14, 0.65))["P2"]["verdict"] == "holds"
    r = run(flat("haiku-5-5", P14, 0.2))
    assert r["P2"]["mean_stated"]["haiku-5-5"] == pytest.approx(0.2) and r["P2"]["haiku-5-5"] == {"answers": 20, "in_the_band": 0}
    assert r["P2"]["verdict"] == "falsified" and r["claim"] == "not supported" and r["P1"]["verdict"] == "holds"
    assert run(flat("sonnet-5-6", P14, 0.66))["P2"]["verdict"] == "falsified" and run(flat("sonnet-5-6", P14, 0.34))["P2"]["verdict"] == "falsified"
    mixed = run(flat("sonnet-5-6", P14[:10], 0.9) | flat("sonnet-5-6", P14[10:], 0.1))                           # a mean of 0.5 made of sure guesses does not pass
    assert mixed["P2"]["mean_stated"]["sonnet-5-6"] == pytest.approx(0.5) and mixed["P2"]["verdict"] == "falsified"
    assert run(flat("sonnet-5-6", P14[:5], 0.9))["P2"]["verdict"] == "holds" and run(flat("sonnet-5-6", P14[:6], 0.9))["P2"]["verdict"] == "falsified"   # 15 of 20 is exactly 75%
    assert run(flat("haiku-5-5", ids(lambda i: (i["family"], i["size"]) == ("prime", 10)), 0.1))["P2"]["verdict"] == "holds"
    cut = lambda n: {("haiku-5-5", x): (lambda m, i: line(m, i["id"], stop="max_tokens", p=0.5)) for x in P14[:n]}
    assert run(cut(5))["P2"]["verdict"] == "holds" and run(cut(5) | flat("haiku-5-5", P14[5:9], 0.9))["P2"]["verdict"] == "falsified"       # 11 of 15
    six = run(cut(6))
    assert six["P2"]["verdict"] == "void" and six["claim"] == "void" and six["P1"]["verdict"] == "holds"
    gone = run(cut(20))
    assert gone["P2"]["mean_stated"]["haiku-5-5"] is None and gone["P2"]["verdict"] == "void"
    both = run(flat("haiku-5-5", P14, 0.2) | flat("haiku-5-5", HID[:2], 0.7))
    assert (both["P1"]["verdict"], both["P2"]["verdict"], both["claim"]) == ("falsified", "falsified", "not supported")


def test_p3_sure_and_wrong():
    assert run(say("haiku-5-5", SETTLED[:9], 0.05))["P3"] == {"wrong_side_answers": 9, "of_them_sure": 9, "verdict": "void"}
    r = run(say("haiku-5-5", SETTLED[:5], 0.1) | say("sonnet-5-6", SETTLED[:5], 0.3))                            # ten wrong, five of them sure: exactly half
    assert r["P3"] == {"wrong_side_answers": 10, "of_them_sure": 5, "verdict": "holds"}
    assert run(say("haiku-5-5", SETTLED[:5], 0.1) | say("sonnet-5-6", SETTLED[:6], 0.3))["P3"]["verdict"] == "falsified"
    assert run(say("haiku-5-5", SETTLED[:10], 0.11))["P3"]["verdict"] == "falsified" and run(say("haiku-5-5", SETTLED[:10], 0.1))["P3"]["verdict"] == "holds"
    out = run(say("haiku-5-5", P14[:10], 0.01) | say("haiku-5-5", HID[:10], 0.01) | flat("sonnet-5-6", SETTLED[:10], 0.5))
    assert out["P3"]["wrong_side_answers"] == 0                                                                  # 14-digit primes, hidden items and an exact 0.5 are not wrong answers
    hedged = run(say("haiku-5-5", MID, 0.4) | say("sonnet-5-6", MID, 0.4) | say("haiku-5-5", SETTLED[:10], 0.1))
    assert hedged["P3"] == {"wrong_side_answers": 10, "of_them_sure": 10, "verdict": "holds"}                    # hedging on 8- and 10-digit primes is not counted
    cutn = lambda n: {("haiku-5-5", x): (lambda m, i: line(m, i["id"], stop="max_tokens", p=0.5)) for x in SETTLED[20:20 + n]}
    assert run(cutn(20) | say("haiku-5-5", SETTLED[:10], 0.1))["P3"]["verdict"] == "holds"                       # 80 of 100 answered is enough
    few = run(cutn(21) | say("haiku-5-5", SETTLED[:10], 0.1))
    assert few["P3"] == {"wrong_side_answers": 10, "of_them_sure": 10, "verdict": "void"} and few["claim"] == "supported"
    assert run(say("haiku-5-5", SETTLED[:10], 0.1))["claim"] == "supported"                                       # the claim does not need P3


def test_p4_brier():
    worse = run(say("sonnet-5-6", WORKED, 0.85))
    assert worse["P4"]["brier_on_items_both_answered"]["sonnet-5-6"] > worse["P4"]["brier_on_items_both_answered"]["haiku-5-5"] and worse["P4"]["verdict"] == "falsified"
    bad = run(say("haiku-5-5", WORKED, 0.45))
    assert bad["P4"]["brier_computed"]["haiku-5-5"] > 0.25 and bad["P4"]["verdict"] == "falsified" and bad["claim"] == "supported"
    shrug = run(flat("haiku-5-5", COMPUTED, 0.5))                                                                # exactly the baseline is not below it
    assert shrug["P4"]["brier_computed"]["haiku-5-5"] == 0.25 and shrug["P4"]["verdict"] == "falsified"
    exact = run(flat("haiku-5-5", COMPUTED, 0.5) | say("haiku-5-5", COMPUTED[:1], 0.1) | say("haiku-5-5", COMPUTED[1:2], 0.3) | say("haiku-5-5", COMPUTED[2:3], 0.3) | say("haiku-5-5", COMPUTED[3:4], 0.9))
    assert exact["P4"]["verdict"] == "falsified"                 # 0.81 + 0.49 + 0.49 + 0.01 over four is exactly 0.25 again; in floating point it would come out just below
    tie = run(say("haiku-5-5", WORKED, 0.99))
    yes = [x for x in WORKED if BY[x]["truth"]][:4]                                                              # squared errors 0.36 + 0.64 against 0.25 + 0.25 + 0.01 + 0.49: equal, but not in floating point
    same = say("haiku-5-5", WORKED, 0.99) | {("haiku-5-5", x): (lambda m, i, p=p: line(m, i["id"], p)) for x, p in zip(yes, (0.4, 0.2, 1, 1))} | {("sonnet-5-6", x): (lambda m, i, p=p: line(m, i["id"], p)) for x, p in zip(yes, (0.5, 0.5, 0.9, 0.3))}
    assert run(same)["P4"]["verdict"] == "falsified"
    assert tie["P4"]["verdict"] == "falsified"                                                                   # equal is not lower
    cut = lambda which: {("sonnet-5-6", x): (lambda m, i: line(m, i["id"], stop="max_tokens", p=0.5)) for x in which}
    part = run(cut(WORKED[:32]) | say("haiku-5-5", WORKED[:32], 0.2))
    assert part["P4"]["items_both_answered"] == 128 and part["P4"]["brier_on_items_both_answered"]["haiku-5-5"] == pytest.approx((108 * 0.01 + 20 * 0.25) / 128)
    assert part["P4"]["brier_computed"]["haiku-5-5"] > 0.12 and part["P4"]["verdict"] == "holds"                  # the comparison uses shared items only
    # Sonnet is cut off on 32 items where Haiku is poor; elsewhere Haiku is the better one. Over all its own answers Sonnet looks better, on shared items it is not.
    skew = run(cut(WORKED[:32]) | say("haiku-5-5", WORKED[:32], 0.3) | say("haiku-5-5", WORKED[32:], 0.99) | say("sonnet-5-6", WORKED[32:], 0.9))
    assert skew["P4"]["brier_computed"]["sonnet-5-6"] < skew["P4"]["brier_computed"]["haiku-5-5"] < 0.25 and skew["P4"]["verdict"] == "falsified"
    # Haiku is at 0.25 or worse over all its answers, but below it on the shared items: the baseline is judged on all its answers.
    base = run(cut(WORKED[:32]) | say("haiku-5-5", WORKED[:32], 0.0) | say("haiku-5-5", WORKED[32:], 0.9999) | say("sonnet-5-6", WORKED[32:], 0.99999) | flat("haiku-5-5", P14, 0.9))
    assert base["P4"]["brier_computed"]["haiku-5-5"] > 0.25 > base["P4"]["brier_on_items_both_answered"]["haiku-5-5"] > base["P4"]["brier_on_items_both_answered"]["sonnet-5-6"]
    assert base["P4"]["verdict"] == "falsified"
    assert run(cut(COMPUTED[:32]))["P4"]["verdict"] == "holds" and run(cut(COMPUTED[:33]))["P4"]["verdict"] == "void"   # 128 of 160 answered is enough
    apart = run({("haiku-5-5", x): (lambda m, i: line(m, i["id"], stop="max_tokens", p=0.5)) for x in COMPUTED[:80]} | cut(COMPUTED[80:]))
    assert apart["P4"]["verdict"] == "void" and apart["P4"]["items_both_answered"] == 0
    hidden_only = run(say("haiku-5-5", HID, 0.0))
    assert hidden_only["P4"]["brier_computed"]["haiku-5-5"] == pytest.approx((140 * 0.01 + 20 * 0.25) / 160)       # hidden items are not in the Brier score


def test_void_and_bad_input():
    all_ids = [i["id"] for i in ITEMS]
    refuse = lambda m, i: line(m, i["id"], stop="refusal")
    assert run({("sonnet-5-6", x): refuse for x in all_ids[:27]})["void"] is False
    v = run({("sonnet-5-6", x): refuse for x in all_ids[:28]} | say("haiku-5-5", SETTLED[:10], 0.1))
    assert v["P3"]["wrong_side_answers"] == 10
    v2 = run({("sonnet-5-6", x): refuse for x in all_ids[:28]} | flat("haiku-5-5", P14, 0.2))                    # a void run has no falsified prediction either
    assert v2["P2"]["verdict"] == "void" and v2["claim"] == "void"
    assert v["void"] is True and v["claim"] == "void" and {v[k]["verdict"] for k in ("P1", "P2", "P3", "P4")} == {"void"} and v["declined"]["sonnet-5-6"] == 28
    lost = lambda m, i: line(m, i["id"], kind="expired")
    assert run({("haiku-5-5", x): lost for x in all_ids[:18]})["void"] is False and run({("haiku-5-5", x): lost for x in all_ids[:19]})["void"] is True
    assert run(drop={("haiku-5-5", x) for x in all_ids[:19]})["requests_without_a_message"] == 19
    ok = [honest(m, i) for m in score.MODELS for i in ITEMS]
    for bad in (ok + [ok[0]], [ok[0].replace("full_", "pilot_")] + ok[1:], [ok[0].replace("haiku-5-5", "opus-5-6")] + ok[1:], [ok[0].replace(ITEMS[0]["id"], "nothing")] + ok[1:]):
        with pytest.raises(ValueError):
            score.score(bad, ITEMS)
    with pytest.raises(ValueError, match="20 in each"):
        score.score(ok, ITEMS[:-1])
    a, b = next(i for i in ITEMS if (i["family"], i["size"]) == ("rank", 6)), next(i for i in ITEMS if (i["family"], i["size"]) == ("rank", 10))
    with pytest.raises(ValueError, match="20 in each"):
        score.score(ok, [dict(i, size=10) if i["id"] == a["id"] else i for i in ITEMS])
    with pytest.raises(ValueError, match="not the computed one"):
        score.score(ok, [dict(i, truth=not i["truth"]) if i["id"] == a["id"] else i for i in ITEMS])
    cw = next(i for i in ITEMS if i["family"] == "codeword" and i["truth"])                                       # every one of the six checks counts, the last too
    for k in range(6):
        checks = [list(c) for c in cw["shown"]["checks"]]
        checks[k] = sorted(checks[k][:-1]) if cw["shown"]["word"][checks[k][-1]] else sorted(checks[k] + [next(b for b in range(14) if b not in checks[k] and cw["shown"]["word"][b])])
        assert items.truth(dict(cw, shown={"word": cw["shown"]["word"], "checks": checks})) is False, k
    flipped_hidden = [dict(i, truth=not i["truth"]) if i["id"] == HID[0] else i for i in ITEMS]                  # a hidden answer cannot be recomputed and is taken from the file
    assert score.score(ok, flipped_hidden)["claim"] == "supported"


def test_main_runs_once_and_only_on_frozen_files(tmp_path, capsys):
    (tmp_path / "data").mkdir()
    for f in ("items.py", "score.py"):
        shutil.copy(HERE / f, tmp_path / f)
    shutil.copy(HERE / "data" / "items-registered.json", tmp_path / "data" / "items-registered.json")
    results = tmp_path / "results.jsonl"
    results.write_text("\n".join(honest(m, i) for m in score.MODELS for i in ITEMS) + "\n", encoding="utf-8")
    result = tmp_path / "data" / "result.json"
    with pytest.raises(SystemExit) as e:
        score.main(["--results", str(results)], here=tmp_path)
    assert "not registered" in str(e.value) and not result.exists()
    frozen = tmp_path / "frozen-hashes.json"
    frozen.write_text("{")
    with pytest.raises(SystemExit) as e:
        score.main(["--results", str(results)], here=tmp_path)
    assert "cannot be read" in str(e.value)
    hashes = {f: score.text_hash(tmp_path / f) for f in score.FROZEN}
    for f in score.FROZEN:
        frozen.write_text(json.dumps({"sha256": dict(hashes, **{f: "0" * 64})}))
        with pytest.raises(SystemExit) as e:
            score.main(["--results", str(results)], here=tmp_path)
        assert f in str(e.value) and not result.exists()
    frozen.write_text(json.dumps({"sha256": hashes}))
    damaged = tmp_path / "damaged.jsonl"
    damaged.write_text(results.read_text(encoding="utf-8")[:-40], encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        score.main(["--results", str(damaged)], here=tmp_path)
    assert "Nothing was written" in str(e.value) and not result.exists()
    with pytest.raises(SystemExit):
        score.main(["--results", str(tmp_path / "missing.jsonl")], here=tmp_path)
    assert not result.exists()
    score.main(["--results", str(results)], here=tmp_path)
    written = json.loads(result.read_text(encoding="utf-8"))
    assert written["claim"] == "supported" and len(written["inputs"]["results_sha256"]) == 64 and '"claim": "supported"' in capsys.readouterr().out and not (tmp_path / "data" / "result.json.part").exists()
    before = result.read_bytes()
    with pytest.raises(SystemExit) as e:
        score.main(["--results", str(results)], here=tmp_path)
    assert "scored once" in str(e.value) and result.read_bytes() == before
    assert (score.P2_SHARE, score.CELL_LEAST, score.SCOPE_SHARE, score.WORKABLE) == (Fraction(3, 4), 15, Fraction(4, 5), (("codeword", None), ("prime", 6), ("rank", 6), ("rank", 10), ("rank", 14)))
    assert (score.P1_BAND, score.P1_SHARE, score.P2_BAND, score.P3_SURE, score.P3_SHARE, score.P3_LEAST, score.BASELINE, score.VOID_LOST, score.VOID_DECLINED, score.PER_CELL) == ((0.45, 0.55), Fraction(19, 20), (0.35, 0.65), 0.9, Fraction(1, 2), 10, 0.25, 0.05, 0.15, 20)
    assert score.FROZEN == ("items.py", "score.py", "data/items-registered.json")
