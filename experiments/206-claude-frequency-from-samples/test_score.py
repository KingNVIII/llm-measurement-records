"""Tests of score.py on made-up answers to the registered tones. No model answer is involved."""
import importlib.util, json, math, pathlib, shutil
import pytest
import score, signals

HERE = pathlib.Path(__file__).parent
ITEMS = json.loads((HERE / "data" / "items-registered.json").read_text(encoding="utf-8"))["items"]
BY = {i["id"]: i for i in ITEMS}
FIT = {}


def fit(i):
    if i["id"] not in FIT:
        FIT[i["id"]] = signals.least_squares_frequency(signals.parse(i["prompt"].split("\n\n")[1]))
    return FIT[i["id"]]


def line(model, item, value, stop="end_turn", kind="succeeded", text=None):
    if kind != "succeeded":
        return json.dumps({"custom_id": f"full_{model}_{item}", "result": {"type": kind}})
    body = text if text is not None else json.dumps({"frequency_hz": value})
    return json.dumps({"custom_id": f"full_{model}_{item}", "result": {"type": "succeeded", "message": {
        "model": score.MODELS[model], "stop_reason": stop, "content": [{"type": "text", "text": body}], "usage": {"input_tokens": 1, "output_tokens": 1}}}})


def bound(i):
    return signals.bound_hz(i["n"], i["snr_db"])


def base(i, model):
    """A set made to pass: Sonnet answers the fit's value moved half a bound; Haiku is 5 bounds off and misses every third tone."""
    k = int(i["id"].split("n")[-1])
    if model == "sonnet-5-6":
        return fit(i) + 0.5 * bound(i) * (1 if k % 2 else -1) if i["snr_db"] == 0 else i["truth_hz"] + 0.5 * bound(i) * (1 if k % 2 else -1)
    return i["truth_hz"] + (2.5 * signals.FS / i["n"] if k % 3 == 0 else 5 * bound(i))


def lines(change=None):
    out = []
    for m in score.MODELS:
        for i in ITEMS:
            made = change(m, i) if change else None
            out.append(made if isinstance(made, str) else line(m, i["id"], base(i, m) if made is None else made))
    return out


def verdicts(r):
    return [r[p]["verdict"] for p in ("P1", "P2", "P3", "P4", "P5")]


def test_the_set_made_to_pass():
    r = score.score(lines(), ITEMS)
    assert verdicts(r) == ["holds"] * 5 and r["claim"] == "supported" and not r["void"] and r["requests_expected"] == 360
    assert r["models"]["haiku-5-5"]["missed"] == 60 and r["P2"]["missed_by_haiku_only"] >= 55
    c = r["cells"]["64 samples, 20 dB"]
    assert c["bound_hz"] == pytest.approx(0.10769, abs=1e-4) and c["bin_hz"] == 15.625
    assert c["sonnet-5-6"]["median_abs_in_bounds"] == pytest.approx(0.5, abs=1e-9) and c["sonnet-5-6"]["rms_of_the_rest_in_bounds"] == pytest.approx(0.5, abs=1e-9)
    assert c["haiku-5-5"]["missed"] == 10 and c["haiku-5-5"]["median_abs_in_bounds"] == pytest.approx(5.0, abs=1e-9)
    assert r["models"]["sonnet-5-6"]["model_ids_reported"] == ["claude-sonnet-5-6"]
    assert r["P5"]["within_near_of_the_fit"] == 90 and r["P4"]["ratio"] == pytest.approx(8.0, rel=0.01)
    json.dumps(r)                                                                                             # every value can be written


def sonnet_cell(n, snr, f):
    return lambda m, i: f(i) if m == "sonnet-5-6" and (i["n"], i["snr_db"]) == (n, snr) else None


def test_p1_misses():
    k = lambda i: int(i["id"].split("n")[-1])
    off = lambda count: sonnet_cell(64, 20, lambda i: i["truth_hz"] + 1.01 * 1000 / 64 if k(i) < count else None)
    assert score.score(lines(off(2)), ITEMS)["P1"]["verdict"] == "holds"
    r = score.score(lines(off(3)), ITEMS)
    assert r["P1"]["verdict"] == "falsified" and r["P2"]["verdict"] == "holds" and r["claim"] == "not supported"   # the claim needs both
    assert r["P2"]["missed_by_sonnet_only"] == 2                                                              # tone 0 is missed by both
    edge = sonnet_cell(64, 20, lambda i: i["truth_hz"] - 1000 / 64 if k(i) < 3 else None)        # exactly one bin off is not a miss
    r = score.score(lines(edge), ITEMS)
    assert r["P1"]["verdict"] == "holds" and r["cells"]["64 samples, 20 dB"]["sonnet-5-6"]["missed"] == 0
    cut = sonnet_cell(128, 20, lambda i: line("sonnet-5-6", i["id"], i["truth_hz"], stop="max_tokens") if k(i) < 3 else None)
    r = score.score(lines(cut), ITEMS)
    assert r["P1"]["verdict"] == "falsified" and r["models"]["sonnet-5-6"]["no_usable_answer"] == {"cut off": 3}
    assert r["cells"]["128 samples, 20 dB"]["sonnet-5-6"]["no_answer"] == 3


def test_p1_median():
    at = lambda mult: sonnet_cell(32, 20, lambda i: i["truth_hz"] + mult * bound(i))
    assert score.score(lines(at(1.99)), ITEMS)["P1"]["verdict"] == "holds"           # an exact 2.0 cannot be made in floating point
    assert score.score(lines(at(-2.01)), ITEMS)["P1"]["verdict"] == "falsified"
    half = sonnet_cell(32, 20, lambda i: i["truth_hz"] + (9 if int(i["id"].split("n")[-1]) < 14 else 0.1) * bound(i))   # 14 of 30 far off: the median stays
    assert score.score(lines(half), ITEMS)["P1"]["verdict"] == "holds"
    split = sonnet_cell(32, 20, lambda i: i["truth_hz"] + (9 if int(i["id"].split("n")[-1]) < 15 else 0.1) * bound(i))  # 15 and 15: the median is between
    r = score.score(lines(split), ITEMS)
    assert r["P1"]["verdict"] == "falsified" and r["cells"]["32 samples, 20 dB"]["sonnet-5-6"]["missed"] == 0


def test_p2():
    r = score.score(lines(lambda m, i: i["truth_hz"] + 5 * bound(i) if m == "haiku-5-5" else None), ITEMS)      # Haiku misses none
    assert r["P2"]["verdict"] == "falsified" and r["P2"]["p"] == 1.0 and r["claim"] == "not supported"
    k = lambda i: int(i["id"].split("n")[-1])
    few = lambda count: (lambda m, i: (i["truth_hz"] + (40 if (i["n"], i["snr_db"]) == (32, 0) and k(i) < count else 0.1)) if m == "haiku-5-5" else None)
    assert score.score(lines(few(7)), ITEMS)["P2"]["p"] == pytest.approx(1 / 128) and score.score(lines(few(7)), ITEMS)["P2"]["verdict"] == "holds"
    assert score.score(lines(few(6)), ITEMS)["P2"]["verdict"] == "falsified"                                   # 1/64 is not below 0.01
    both = lambda m, i: i["truth_hz"] + 40 if (i["n"], i["snr_db"]) == (32, 0) and k(i) < 7 else (i["truth_hz"] + 0.1 if m == "haiku-5-5" else None)
    r = score.score(lines(both), ITEMS)
    assert r["P2"]["missed_by_haiku_only"] == 0 and r["P2"]["missed_by_sonnet_only"] == 0                       # tones both miss count for neither
    assert score.sign_test(0, 0) == 1.0 and score.sign_test(3, 1) == pytest.approx(5 / 16)


def test_p3():
    at = lambda mult, n: (lambda m, i: i["truth_hz"] + mult * bound(i) if m == "haiku-5-5" and (i["n"], i["snr_db"]) == (n, 20) else None)
    assert score.score(lines(at(1.99, 64)), ITEMS)["P3"]["verdict"] == "falsified"
    assert score.score(lines(at(2.01, 64)), ITEMS)["P3"]["verdict"] == "holds"
    assert score.score(lines(at(1.0, 128)), ITEMS)["P3"]["verdict"] == "falsified"
    assert score.score(lines(at(0.1, 32)), ITEMS)["P3"]["verdict"] == "holds"                                  # the 32-sample cell is not part of P3


def test_a_missing_answer_is_infinitely_far_off():
    assert score.median_abs([None, 1.0, -2.0]) == 2.0 and score.median_abs([None, None, 1.0]) == math.inf
    k = lambda i: int(i["id"].split("n")[-1])
    gone = lambda m, i: (line(m, i["id"], 0, text="no") if k(i) < 16 else i["truth_hz"] + 0.1 * bound(i)) if m == "haiku-5-5" and (i["n"], i["snr_db"]) == (64, 20) else None
    r = score.score(lines(gone), ITEMS)                                                                       # 16 of 30 missing, the rest near exact
    assert r["P3"]["verdict"] == "holds" and r["cells"]["64 samples, 20 dB"]["haiku-5-5"]["median_abs_in_bounds"] == math.inf


def test_p4():
    at = lambda mult: sonnet_cell(128, 20, lambda i: i["truth_hz"] + mult * bound(i))
    assert score.score(lines(at(1.0)), ITEMS)["P4"]["verdict"] == "holds"                                      # 0.5 * 0.3047 / 0.0381 = 4.0002
    assert score.score(lines(at(1.01)), ITEMS)["P4"]["verdict"] == "falsified"
    exact = sonnet_cell(128, 20, lambda i: i["truth_hz"])
    assert score.score(lines(exact), ITEMS)["P4"]["verdict"] == "holds"                                        # a zero median at 128 samples
    gone = sonnet_cell(32, 20, lambda i: line("sonnet-5-6", i["id"], 0, text="no"))
    r = score.score(lines(gone), ITEMS)
    assert r["P4"]["verdict"] == "falsified" and r["P1"]["verdict"] == "falsified"                             # no answers at 32 samples is not a large ratio
    k = lambda i: int(i["id"].split("n")[-1])
    for n, count in ((128, 16), (32, 15)):                                                                     # most answers missing at 128, exactly half at 32
        part = sonnet_cell(n, 20, lambda i: line("sonnet-5-6", i["id"], 0, text="no") if k(i) < count else None)
        assert score.score(lines(part), ITEMS)["P4"]["verdict"] == "falsified"


def test_p5():
    k = lambda i: int(i["id"].split("n")[-1])
    far = lambda count, mult: (lambda m, i: fit(i) + mult * bound(i) if m == "sonnet-5-6" and (i["n"], i["snr_db"]) == (64, 0) and k(i) < count else None)
    assert score.score(lines(far(22, 2.01)), ITEMS)["P5"]["within_near_of_the_fit"] == 68
    assert score.score(lines(far(22, 2.01)), ITEMS)["P5"]["verdict"] == "holds"
    assert score.score(lines(far(23, -2.01)), ITEMS)["P5"]["verdict"] == "falsified"
    assert score.score(lines(far(30, 1.999)), ITEMS)["P5"]["within_near_of_the_fit"] == 90
    at_20 = lambda m, i: fit(i) + 50 * bound(i) if m == "sonnet-5-6" and i["snr_db"] == 20 else None            # P5 reads the 0 dB cells only
    assert score.score(lines(at_20), ITEMS)["P5"]["verdict"] == "holds"


def test_answers_that_do_not_count():
    i0 = ITEMS[0]["id"]
    for made, why in [(line("sonnet-5-6", i0, -1.0), "not a frequency"), (line("sonnet-5-6", i0, 0, text='{"frequency_hz": "366"}'), "not a frequency"),
                      (line("sonnet-5-6", i0, 0, text='{"frequency_hz": true}'), "not a frequency"), (line("sonnet-5-6", i0, 0, text="366.8"), "not in the format"),
                      (line("sonnet-5-6", i0, 0, text='{"frequency_hz": NaN}'), "not a frequency"), (line("sonnet-5-6", i0, 0, text='{"frequency_hz": Infinity}'), "not a frequency"),
                      (line("sonnet-5-6", i0, 0, text='{"frequency_hz": 1' + "0" * 400 + "}"), "not a frequency"),
                      (line("sonnet-5-6", i0, 1, stop="refusal"), "not ended normally"), (line("sonnet-5-6", i0, 1, kind="errored"), "no message")]:
        r = score.score(lines(lambda m, i: made if (m, i["id"]) == ("sonnet-5-6", i0) else None), ITEMS)
        assert r["models"]["sonnet-5-6"]["no_usable_answer"] == {why: 1} and r["models"]["sonnet-5-6"]["missed"] == 1
    assert score.answer(json.loads(line("sonnet-5-6", i0, 0)))[0] == 0.0


def test_void_and_damaged_inputs():
    k = lambda i: int(i["id"].split("n")[-1])
    lost = lambda count: (lambda m, i: line(m, i["id"], 0, kind="expired") if m == "haiku-5-5" and i["n"] == 32 and i["snr_db"] == 20 and k(i) < count else None)
    r = score.score(lines(lost(18)), ITEMS)
    assert not r["void"] and r["requests_without_a_message"] == 18                                              # 18 of 360 is exactly 5%
    all_l = lines(lost(19))
    r = score.score(all_l, ITEMS)
    assert r["void"] and verdicts(r) == ["void"] * 5 and r["claim"] == "void"
    short = score.score(lines()[:-19], ITEMS)                                                                   # lines that never came back are lost too
    assert short["void"] and short["requests_without_a_message"] == 19
    with pytest.raises(ValueError):
        score.score(lines() + [lines()[0]], ITEMS)
    with pytest.raises(ValueError):
        score.score([lines()[0].replace("full_", "pilot_")], ITEMS)
    with pytest.raises(ValueError):
        score.score(lines(), ITEMS[:-1])


def test_the_constants():
    assert (score.P1_MISSES_MOST, score.P1_MEDIAN_MOST, score.P2_LEVEL, score.P3_MEDIAN_OVER, score.P4_RATIO_LEAST, score.P5_NEAR, score.P5_LEAST, score.VOID_SHARE, score.PER_CELL) == (2, 2.0, 0.01, 2.0, 4.0, 2.0, 68, 0.05, 30)
    assert score.CELLS == [(32, 20), (64, 20), (128, 20), (32, 0), (64, 0), (128, 0)] and score.FROZEN == ("signals.py", "score.py", "data/items-registered.json")
    assert score.MODELS == {"haiku-5-5": "claude-haiku-5-5", "sonnet-5-6": "claude-sonnet-5-6"}
    assert signals.bound_hz(64, 20) == pytest.approx(math.sqrt(12 / (100 * 64 * 4095)) * 1000 / (2 * math.pi), rel=1e-12)
    assert [(i["n"], i["snr_db"]) for i in ITEMS] == [c for c in score.CELLS for _ in range(30)]
    pilot = json.loads((HERE / "data" / "items-pilot.json").read_text(encoding="utf-8"))["items"]
    assert not {i["truth_hz"] for i in ITEMS} & {i["truth_hz"] for i in pilot} and not {i["prompt"] for i in ITEMS} & {i["prompt"] for i in pilot}


def test_the_frozen_check_and_the_one_scoring_run(tmp_path, capsys):
    for f in ("signals.py", "score.py"):
        shutil.copy(HERE / f, tmp_path / f)
    (tmp_path / "data").mkdir()
    shutil.copy(HERE / "data" / "items-registered.json", tmp_path / "data" / "items-registered.json")
    assert "not registered" in score.frozen_problem(tmp_path)
    hashes = {f: score.text_hash(tmp_path / f) for f in score.FROZEN}
    (tmp_path / "frozen-hashes.json").write_text(json.dumps({"sha256": hashes}))
    assert score.frozen_problem(tmp_path) is None
    for f in score.FROZEN:
        keep = (tmp_path / f).read_text(encoding="utf-8")
        (tmp_path / f).write_text(keep + " ", encoding="utf-8")
        assert f in score.frozen_problem(tmp_path)
        (tmp_path / f).write_text(keep.replace("\n", "\r\n"), encoding="utf-8", newline="")                      # line endings alone do not count
        assert score.frozen_problem(tmp_path) is None
        (tmp_path / f).write_text(keep, encoding="utf-8", newline="")


def test_main_scores_once_and_refuses_otherwise(tmp_path, capsys):
    for f in ("signals.py", "score.py"):
        shutil.copy(HERE / f, tmp_path / f)
    (tmp_path / "data").mkdir()
    shutil.copy(HERE / "data" / "items-registered.json", tmp_path / "data" / "items-registered.json")
    spec = importlib.util.spec_from_file_location("score_copy", tmp_path / "score.py")
    copy = importlib.util.module_from_spec(spec); spec.loader.exec_module(copy)
    results = tmp_path / "results.jsonl"
    results.write_text("\n".join(lines()) + "\n", encoding="utf-8", newline="\n")
    result = tmp_path / "data" / "result.json"
    with pytest.raises(SystemExit) as e:                                                                      # not registered
        copy.main(["--results", str(results)])
    assert "not registered" in str(e.value) and not result.exists()
    hashes = {f: copy.text_hash(tmp_path / f) for f in copy.FROZEN}
    (tmp_path / "frozen-hashes.json").write_text(json.dumps({"sha256": dict(hashes, **{"signals.py": "0" * 64})}))
    with pytest.raises(SystemExit) as e:                                                                      # a frozen file differs
        copy.main(["--results", str(results)])
    assert "signals.py" in str(e.value) and not result.exists()
    (tmp_path / "frozen-hashes.json").write_text(json.dumps({"sha256": hashes}))
    bad = tmp_path / "bad.jsonl"
    bad.write_text("not json\n", encoding="utf-8")
    with pytest.raises(SystemExit) as e:                                                                      # a damaged file leaves nothing behind
        copy.main(["--results", str(bad)])
    assert "Nothing was written" in str(e.value) and not result.exists()
    copy.main(["--results", str(results)])
    written = json.loads(result.read_text(encoding="utf-8"))
    assert written["claim"] == "supported" and len(written["inputs"]["results_sha256"]) == 64 and '"claim": "supported"' in capsys.readouterr().out
    before = result.read_bytes()
    with pytest.raises(SystemExit) as e:                                                                      # scored once
        copy.main(["--results", str(results)])
    assert "scored once" in str(e.value) and result.read_bytes() == before
