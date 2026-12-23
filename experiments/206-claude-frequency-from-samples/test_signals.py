"""Tests of record 206's signal code. No model answer is involved."""
import math
import numpy as np
import pytest
import signals, build_sets


def test_the_printed_samples_read_back():
    rng = np.random.default_rng(1)
    x = signals.tone(64, 123.4, 20, rng)
    assert np.allclose(signals.parse(signals.text(x)), x, atol=5.1e-5)
    assert np.allclose(signals.parse(signals.estimate_prompt(x).split("\n\n")[1]), x, atol=5.1e-5)      # the samples are the prompt's middle paragraph
    assert "123" not in signals.estimate_prompt(x).split("\n\n")[0] + signals.estimate_prompt(x).split("\n\n")[2]


def test_the_noise_level_is_the_stated_one():
    rng = np.random.default_rng(2)
    x = signals.tone(200_000, 0.0, 10, rng)                       # a "tone" of 0 Hz is a constant cos(phase): what varies is the noise
    assert np.var(x) == pytest.approx(0.5 / 10.0, rel=0.02)


@pytest.mark.parametrize("n,f", [(32, 77.7), (64, 211.3), (128, 401.9), (64, 63.0)])
def test_the_estimator_finds_a_clean_tone(n, f):
    k = np.arange(n)
    x = np.cos(2 * math.pi * f * k / signals.FS + 0.7)
    assert abs(signals.least_squares_frequency(x) - f) < 1e-4     # exact on a clean tone, also a short one at a low frequency


def test_the_estimator_is_near_the_bound_in_noise():
    rng = np.random.default_rng(3)
    errs = [signals.least_squares_frequency(signals.parse(signals.text(signals.tone(64, 200.0 + j * 0.37, 20, rng)))) - (200.0 + j * 0.37) for j in range(300)]
    rms = float(np.sqrt(np.mean(np.square(errs))))
    assert 0.09 < rms < 0.135                                      # near 0.108 Hz, the single-tone bound at 64 samples and 20 dB


@pytest.mark.parametrize("f,fs,want", [(1370, 1000, 370), (600, 1000, 400), (13250, 8000, 2750), (61000, 44100, 16900), (127300, 48000, 16700), (250, 1000, 250)])
def test_folding(f, fs, want):
    assert signals.folded(f, fs) == want


def test_frequencies_keep_clear_of_bin_centres_and_edges():
    rng = np.random.default_rng(4)
    for n in (32, 64, 128):
        for _ in range(200):
            f = signals.draw_frequency(n, rng)
            assert 60 <= f <= 440 and abs(f * n / 1000 - round(f * n / 1000)) >= 0.149


def test_the_pilot_set():
    items = build_sets.build(build_sets.PILOT)
    assert len(items) == 16 and len({i["id"] for i in items}) == 16
    assert items == build_sets.build(build_sets.PILOT)             # the same items every time
    for i in items:
        if i["task"] == "estimate":
            assert str(i["truth_hz"]) not in i["prompt"] and len(signals.parse(i["prompt"].split("\n\n")[1])) == i["n"]
    assert [(i["n"], i["snr_db"]) for i in items if i["task"] == "estimate"] == [(32, 20)] * 3 + [(64, 20)] * 3 + [(128, 20)] * 3 + [(64, 0)] * 3
    assert [i["truth_hz"] for i in items if i["task"] == "alias"] == [370, 2750, 16900, 16700]
