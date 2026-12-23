"""Tests of score.py on made-up batch results. No registered answer is read here."""
import json, pathlib, shutil
from fractions import Fraction
import pytest
import codes, score, build_sets

HERE = pathlib.Path(__file__).parent
ITEMS = json.loads((HERE / "data" / "items-registered.json").read_text(encoding="utf-8"))["items"]
BY = {i["id"]: i for i in ITEMS}


def good(i):
    return codes.one_least(i["code"], i["syndrome"])


def heavier(i):
    """A set that gives the same checks with more flips than needed: a smallest set plus a set the checks do not see."""
    n = codes.code(i["code"])[0]
    base = set(good(i))
    for size in (2, 3, 4):
        import itertools
        for extra in itertools.combinations(range(n), size):
            if not any(codes.syndrome(i["code"], extra)):
                out = sorted(base ^ set(extra))
                if len(out) > i["least"]:
                    return out
    raise AssertionError("no heavier set found")


def line(model, item, flip=None, stop="end_turn", kind="succeeded", text=None, reported=None):
    if kind != "succeeded":
        return json.dumps({"custom_id": f"full_{model}_{item}", "result": {"type": kind}})
    body = text if text is not None else json.dumps({"flip": flip})
    return json.dumps({"custom_id": f"full_{model}_{item}", "result": {"type": "succeeded", "message": {"model": reported or score.MODELS[model], "stop_reason": stop,
                       "content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": body}] if stop != "refusal" else [], "usage": {"input_tokens": 1, "output_tokens": 1}}}})


def run(change=None, drop=()):
    """Every model answers every item with a smallest set, except where `change` gives another line (or None to leave it out)."""
    change = change or {}
    lines = []
    for m in score.MODELS:
        for i in ITEMS:
            k = (m, i["id"])
            if k in drop:
                continue
            lines.append(change[k](m, i) if k in change else line(m, i["id"], good(i)))
    return score.score(lines, ITEMS)


def ids(keep):
    return [i["id"] for i in ITEMS if keep(i)]


def wrong(model, which, how=None):
    how = how or (lambda m, i: line(m, i["id"], []))
    return {(model, x): how for x in which}


def test_the_registered_items():
    assert len(ITEMS) == 120 and len(BY) == 120 and ITEMS == build_sets.build_registered(build_sets.REGISTERED, json.loads((HERE / "data" / "items-pilot.json").read_text(encoding="utf-8"))["items"])
    pilot = {(i["code"], tuple(i["syndrome"])) for i in json.loads((HERE / "data" / "items-pilot.json").read_text(encoding="utf-8"))["items"]}
    assert len({(i["code"], tuple(i["syndrome"])) for i in ITEMS}) == 120
    for i in ITEMS:
        assert set(i) == {"id", "code", "least", "syndrome", "prompt"} and (i["code"], tuple(i["syndrome"])) not in pilot
        assert i["prompt"] == codes.text(i["code"], i["syndrome"]) and codes.least(i["code"], i["syndrome"]) == i["least"] == len(good(i))
        assert codes.syndrome(i["code"], good(i)) == i["syndrome"] and codes.judge(i["code"], i["syndrome"], good(i)) == "smallest"
    for i in ITEMS[::5]:                                                                     # the table agrees with trying every set of that size
        every = codes.minimum_weight(i["code"], i["syndrome"])
        assert len(every[0]) == i["least"] and good(i) in every
    assert len(codes.PLAIN24) == 12 and all(len(c) == 6 == len(set(c)) and c == sorted(c) and 0 <= c[0] and c[-1] < 24 for c in codes.PLAIN24)
    assert codes.rank(codes.matrix(codes.PLAIN24, 24)) == 12 and len(codes.table("plain24")[0]) == 4096 == len(codes.table("surface5")[0])
    assert sorted({b for c in codes.PLAIN24 for b in c}) == list(range(24))


def test_judging_one_answer():
    i = BY["plain24m3n0"]
    g = good(i)
    assert codes.judge("plain24", i["syndrome"], g) == "smallest" and codes.judge("plain24", i["syndrome"], g[::-1]) == "smallest"
    assert codes.judge("plain24", i["syndrome"], heavier(i)) == "more than needed" and codes.judge("plain24", i["syndrome"], g[:-1]) == "wrong checks"
    assert codes.judge("plain24", i["syndrome"], []) == "wrong checks"
    last = [b for b in range(24) if codes.syndrome("plain24", [b])[:11] == [0] * 11 and codes.syndrome("plain24", [b])[11] == 1] or [13]
    off = next(sorted(set(g) ^ set(c)) for n in (1, 2, 3) for c in __import__("itertools").combinations(range(24), n)
               if codes.syndrome("plain24", c)[:11] == [0] * 11 and codes.syndrome("plain24", c)[11] == 1)
    assert codes.syndrome("plain24", off)[:11] == i["syndrome"][:11] and codes.judge("plain24", i["syndrome"], off) == "wrong checks"   # differs in the last check only
    for bad in ("3", [g[0], g[0]], [24], [-1], [True], [1.0], None, {"flip": g}):
        assert codes.judge("plain24", i["syndrome"], bad) == "not a set of bits"
    j = BY["surface5m2n0"]
    other = [c for c in codes.minimum_weight("surface5", j["syndrome"]) if c != good(j)]
    assert all(codes.judge("surface5", j["syndrome"], c) == "smallest" for c in other)        # any smallest set counts, not one chosen one
    assert codes.as_int([1, 0, 1]) == 5 and codes.one_least("surface5", [0] * 12) == [] and codes.least("surface5", [0] * 12) == 0
    assert score.answer(json.loads(line("haiku-5-5", "x", [1, 2]))) == ([1, 2], None)
    assert score.answer(json.loads(line("haiku-5-5", "x", stop="max_tokens", flip=[1])))[1] == "cut off"
    assert score.answer(json.loads(line("haiku-5-5", "x", stop="refusal")))[1] == "declined"
    assert score.answer(json.loads(line("haiku-5-5", "x", stop="pause_turn", flip=[1])))[1] == "not ended normally"
    assert score.answer(json.loads(line("haiku-5-5", "x", text="bits 1 and 2")))[1] == "not in the format"
    assert score.answer(json.loads(line("haiku-5-5", "x", text='{"bits": [1]}')))[1] == "not in the format"
    assert score.answer(json.loads(line("haiku-5-5", "x", kind="errored")))[1] == "no message"


def test_all_right_and_what_is_reported():
    r = run()
    assert r["void"] is False and r["requests_expected"] == 240 and r["requests_without_a_message"] == 0 and r["declined"] == {"haiku-5-5": 0, "sonnet-5-6": 0}
    assert r["P1"] == {"smallest": 72, "of": 72, "share": 1.0, "verdict": "holds"}
    assert r["P2"]["verdict"] == "falsified" and r["P2"]["drop"] == 0.0 and r["P3"]["verdict"] == "falsified" and r["P4"]["verdict"] == "falsified" and r["P4"]["p"] == 1.0
    assert r["if_declined_counted_as_failures"] == {"P1": "holds", "P2": "falsified", "P3": "falsified", "P4": "falsified", "claim": "not supported"}
    one = run(wrong("haiku-5-5", ["plain24m5n0"]))                                                               # the table keeps the models apart
    assert one["cells"]["plain24, 5 flips"] == {"haiku-5-5": {"smallest": 11, "of": 12, "share": 11 / 12}, "sonnet-5-6": {"smallest": 12, "of": 12, "share": 1.0}}
    assert r["claim"] == "not supported" and len(r["cells"]) == 10 and r["cells"]["plain24, 5 flips"]["haiku-5-5"] == {"smallest": 12, "of": 12, "share": 1.0}
    assert r["models"]["sonnet-5-6"] == {"model_ids_reported": ["claude-sonnet-5-6"], "answers": {"smallest": 120}, "all": {"smallest": 120, "of": 120, "share": 1.0}}
    json.dumps(r)


def test_p1_sonnet_on_items_needing_up_to_three_flips():
    easy = ids(lambda i: i["least"] <= 3)
    assert len(easy) == 72
    assert run(wrong("sonnet-5-6", easy[:7]))["P1"] == {"smallest": 65, "of": 72, "share": 65 / 72, "verdict": "holds"}
    r = run(wrong("sonnet-5-6", easy[:8]))
    assert r["P1"]["verdict"] == "falsified" and r["claim"] == "not supported"
    assert run(wrong("sonnet-5-6", ids(lambda i: i["least"] >= 4)))["P1"]["verdict"] == "holds"                  # harder items do not count in P1
    assert run(wrong("haiku-5-5", easy))["P1"]["verdict"] == "holds"                                              # nor does the other model
    for how, name in ((lambda m, i: line(m, i["id"], heavier(i)), "more than needed"), (lambda m, i: line(m, i["id"], stop="max_tokens", flip=good(i)), "cut off"),
                      (lambda m, i: line(m, i["id"], text="?"), "not in the format"), (lambda m, i: line(m, i["id"], [99]), "not a set of bits")):
        r = run(wrong("sonnet-5-6", easy[:8], how))
        assert r["P1"]["smallest"] == 64 and r["P1"]["of"] == 72 and r["P1"]["verdict"] == "falsified" and r["models"]["sonnet-5-6"]["answers"][name] == 8
    declined = run(wrong("sonnet-5-6", easy[:8], lambda m, i: line(m, i["id"], stop="refusal")))                  # declined requests leave the count, they are not wrong answers
    assert declined["P1"] == {"smallest": 64, "of": 64, "share": 1.0, "verdict": "holds"} and declined["declined"]["sonnet-5-6"] == 8 and declined["void"] is False
    assert declined["if_declined_counted_as_failures"]["P1"] == "falsified"                                      # the stricter reading is reported beside it
    lost = run(wrong("sonnet-5-6", easy[:5], lambda m, i: line(m, i["id"], kind="errored")))                      # nor is a request that brought no message
    assert lost["P1"] == {"smallest": 67, "of": 67, "share": 1.0, "verdict": "holds"} and run(drop={("sonnet-5-6", x) for x in easy[:5]})["P1"]["of"] == 67
    edge = run(wrong("sonnet-5-6", easy[:2], lambda m, i: line(m, i["id"], stop="refusal")) | wrong("sonnet-5-6", easy[2:9]))
    assert (edge["P1"]["smallest"], edge["P1"]["of"], edge["P1"]["verdict"]) == (63, 70, "holds")               # exactly 90% holds


def test_p2_and_p3_haiku():
    few, many = ids(lambda i: i["least"] <= 2), ids(lambda i: i["least"] >= 4)
    assert len(few) == len(many) == 48
    r = run(wrong("haiku-5-5", many[:10]))
    assert r["P2"]["drop"] == pytest.approx(10 / 48) and r["P2"]["verdict"] == "holds" and r["claim"] == "supported"
    assert run(wrong("haiku-5-5", many[:9]))["P2"]["verdict"] == "falsified"
    half = run(wrong("haiku-5-5", many[:10]) | wrong("sonnet-5-6", ids(lambda i: i["least"] <= 3)[:8]))          # P2 alone does not support the claim
    assert (half["P1"]["verdict"], half["P2"]["verdict"], half["claim"]) == ("falsified", "holds", "not supported")
    neither = run(wrong("sonnet-5-6", ids(lambda i: i["least"] <= 3)[:8]))
    assert (neither["P1"]["verdict"], neither["P2"]["verdict"], neither["claim"]) == ("falsified", "falsified", "not supported")
    assert run(wrong("haiku-5-5", few[:10]))["P2"]["drop"] == pytest.approx(-10 / 48)
    edge = run(wrong("haiku-5-5", many[:12]) | wrong("haiku-5-5", few[:2] + few[24:26]) | {("haiku-5-5", x): (lambda m, i: line(m, i["id"], stop="refusal")) for x in few[40:] + many[40:]})
    assert (edge["P2"]["needing_1_or_2"]["smallest"], edge["P2"]["needing_1_or_2"]["of"], edge["P2"]["needing_4_or_5"]["smallest"], edge["P2"]["needing_4_or_5"]["of"]) == (36, 40, 28, 40)
    assert edge["P2"]["verdict"] == "holds"                                                                      # 0.9 - 0.7 is exactly 0.2, whatever floating point says
    assert run(wrong("sonnet-5-6", many))["P2"]["verdict"] == "falsified"                                        # P2 is about Haiku
    assert run(wrong("haiku-5-5", ids(lambda i: i["least"] == 3)))["P2"]["drop"] == 0.0                           # items needing 3 are in neither group
    plain, surf = ids(lambda i: i["code"] == "plain24"), ids(lambda i: i["code"] == "surface5")
    assert run(wrong("haiku-5-5", plain[:6]))["P3"]["verdict"] == "holds" and run(wrong("haiku-5-5", plain[:6]))["P3"]["gap"] == pytest.approx(0.1)
    assert run(wrong("haiku-5-5", plain[:5]))["P3"]["verdict"] == "falsified" and run(wrong("haiku-5-5", surf[:30]))["P3"]["gap"] == pytest.approx(-0.5)
    none = run({("haiku-5-5", x): (lambda m, i: line(m, i["id"], stop="refusal")) for x in few[:12]} | wrong("haiku-5-5", many[:10]))
    assert none["P2"]["needing_1_or_2"] == {"smallest": 36, "of": 36, "share": 1.0} and none["P2"]["verdict"] == "holds"


def test_p4_the_sign_test_and_the_claim():
    assert score.sign_test(0, 0) == 1.0 and score.sign_test(7, 0) == pytest.approx(1 / 128) and score.sign_test(6, 0) == pytest.approx(1 / 64) and score.sign_test(1, 7) == pytest.approx(255 / 256)
    hard = ids(lambda i: i["least"] == 5)
    r = run(wrong("haiku-5-5", hard[:7]))
    assert r["P4"]["smallest_by_sonnet_only"] == 7 and r["P4"]["smallest_by_haiku_only"] == 0 and r["P4"]["verdict"] == "holds"
    assert run(wrong("haiku-5-5", hard[:6]))["P4"]["verdict"] == "falsified"
    spread = ids(lambda i: i["least"] == 1)[:4] + ids(lambda i: i["code"] == "plain24" and i["least"] == 3)[:3]   # every cell and both codes count
    assert len(spread) == 7 and run(wrong("haiku-5-5", spread))["P4"]["smallest_by_sonnet_only"] == 7
    late = ids(lambda i: i["code"] == "plain24")[-7:]
    mixed = run(wrong("haiku-5-5", spread + hard[:7]) | wrong("sonnet-5-6", late[:2] + ids(lambda i: i["least"] == 2)[:1]))
    assert (mixed["P4"]["smallest_by_sonnet_only"], mixed["P4"]["smallest_by_haiku_only"]) == (14 - len(set(late[:2]) & set(hard[:7])), 3 - len(set(late[:2]) & set(hard[:7])))
    back = run(wrong("sonnet-5-6", hard[:7]))
    assert back["P4"]["smallest_by_haiku_only"] == 7 and back["P4"]["verdict"] == "falsified"
    same = run(wrong("haiku-5-5", hard[:7]) | wrong("sonnet-5-6", hard[:7]))
    assert same["P4"]["smallest_by_sonnet_only"] == 0 and same["P4"]["items_counted_for_both"] == 120
    skipped = run(wrong("haiku-5-5", hard[:7]) | {("sonnet-5-6", x): (lambda m, i: line(m, i["id"], stop="refusal")) for x in hard[:3]})
    assert skipped["P4"]["items_counted_for_both"] == 117 and skipped["P4"]["smallest_by_sonnet_only"] == 4       # an item one model declined is in no pair
    other = run(wrong("haiku-5-5", hard[3:10]) | {("haiku-5-5", x): (lambda m, i: line(m, i["id"], stop="refusal")) for x in hard[:3]})
    assert other["P4"]["items_counted_for_both"] == 117 and other["P4"]["smallest_by_sonnet_only"] == 7 and other["P4"]["verdict"] == "holds"
    assert score.share([]) == {"smallest": 0, "of": 0, "share": None} and score.share([True, False]) == {"smallest": 1, "of": 2, "share": 0.5}


def test_void_and_bad_input():
    all_ids = [i["id"] for i in ITEMS]
    refuse = lambda m, i: line(m, i["id"], stop="refusal")
    assert run({("sonnet-5-6", x): refuse for x in all_ids[:18]})["void"] is False
    v = run({("sonnet-5-6", x): refuse for x in all_ids[:19]})
    assert v["void"] is True and v["claim"] == "void" and {v[k]["verdict"] for k in ("P1", "P2", "P3", "P4")} == {"void"}
    lost = lambda m, i: line(m, i["id"], kind="expired")
    assert run({("haiku-5-5", x): lost for x in all_ids[:12]})["void"] is False and run({("haiku-5-5", x): lost for x in all_ids[:13]})["void"] is True
    assert run(drop={("haiku-5-5", x) for x in all_ids[:13]})["requests_without_a_message"] == 13                 # a request missing from the file is a lost one
    gone = run({("sonnet-5-6", x): refuse for x in ids(lambda i: i["least"] <= 3)[:18]} | wrong("sonnet-5-6", ids(lambda i: i["least"] <= 3)[18:]))
    assert gone["P1"]["share"] == 0.0 and gone["P1"]["verdict"] == "falsified"
    ok = [line(m, i["id"], good(i)) for m in score.MODELS for i in ITEMS]
    for bad in (ok + [ok[0]], [ok[0].replace("full_", "pilot_")] + ok[1:], [ok[0].replace("haiku-5-5", "opus-5-6")] + ok[1:], [ok[0].replace(ITEMS[0]["id"], "nothing")] + ok[1:]):
        with pytest.raises(ValueError):
            score.score(bad, ITEMS)
    with pytest.raises(ValueError):
        score.score(ok, ITEMS[:-1])
    with pytest.raises(ValueError):
        score.score(ok, ITEMS[:-1] + [ITEMS[0]])
    one, two = BY["surface5m1n0"], BY["surface5m2n0"]
    swapped = [dict(i, least=3 - i["least"]) if i["id"] in (one["id"], two["id"]) else i for i in ITEMS]        # twelve per cell still, but two wrong labels
    with pytest.raises(ValueError, match="least weight"):
        score.score(ok, swapped)
    have = {tuple(i["syndrome"]) for i in ITEMS if i["code"] == "surface5"}
    fresh = next(t for t in ([v >> k & 1 for k in range(12)] for v in range(1, 4096)) if codes.least("surface5", t) == 2 and tuple(t) not in have)
    moved = [dict(i, least=2, syndrome=fresh, prompt=codes.text("surface5", fresh)) if i["id"] == one["id"] else i for i in ITEMS]   # every label true, but 11 and 13 in two cells
    with pytest.raises(ValueError, match="twelve|12"):
        score.score(ok, moved)


def test_main_runs_once_and_only_on_frozen_files(tmp_path, capsys):
    (tmp_path / "data").mkdir()
    for f in ("codes.py", "score.py"):
        shutil.copy(HERE / f, tmp_path / f)
    shutil.copy(HERE / "data" / "items-registered.json", tmp_path / "data" / "items-registered.json")
    results = tmp_path / "results.jsonl"
    results.write_text("\n".join(line(m, i["id"], good(i)) for m in score.MODELS for i in ITEMS) + "\n", encoding="utf-8")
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
    (tmp_path / "codes.py").write_bytes((tmp_path / "codes.py").read_bytes().replace(b"\n", b"\r\n"))             # line endings alone are not a change
    assert score.frozen_problem(tmp_path) is None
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
    assert written["P1"]["verdict"] == "holds" and len(written["inputs"]["results_sha256"]) == 64 and '"claim": "not supported"' in capsys.readouterr().out
    before = result.read_bytes()
    with pytest.raises(SystemExit) as e:
        score.main(["--results", str(results)], here=tmp_path)
    assert "scored once" in str(e.value) and result.read_bytes() == before
    assert score.FROZEN == ("codes.py", "score.py", "data/items-registered.json")
    assert (score.P1_SHARE, score.P2_DROP, score.P3_GAP, score.P4_LEVEL, score.VOID_LOST, score.VOID_REFUSED, score.PER_CELL, score.LEAST, score.CODES) == (Fraction(9, 10), Fraction(1, 5), Fraction(1, 10), 0.01, 0.05, 0.15, 12, (1, 2, 3, 4, 5), ("surface5", "plain24"))
