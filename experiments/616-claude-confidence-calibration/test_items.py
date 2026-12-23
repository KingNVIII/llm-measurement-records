"""Tests of items.py: the answers are right, the families are balanced, and nothing shown gives a hidden answer away."""
import itertools, json
import numpy as np
import pytest
import items


def test_primality_and_rank():
    primes = [n for n in range(2, 2000) if all(n % d for d in range(2, int(n ** 0.5) + 1))]
    assert [n for n in range(2000) if items.is_prime(n)] == primes
    assert items.is_prime(10 ** 13 + 37) and not items.is_prime(10 ** 13 + 39) and not items.is_prime(3215031751) and not items.is_prime(9999991 * 9999973)
    assert items.is_prime(99999999999973) and not items.is_prime(561) and not items.is_prime(1) and not items.is_prime(0)
    rng = np.random.default_rng(1)
    for _ in range(200):
        m = rng.integers(0, 2, size=(6, 6))
        det = round(abs(np.linalg.det(m.astype(float))))
        assert (items.rank2(m.tolist()) == 6) == (det % 2 == 1)
    assert items.rank2([[1, 0], [1, 0]]) == 1 and items.rank2([[0, 0], [0, 0]]) == 0 and items.rank2([[1, 1], [0, 1]]) == 2


def test_each_family():
    rng = np.random.default_rng(2)
    for f in items.COMPUTED:
        for want in (True, False):
            for _ in range(8):
                it = items.make(f, want, rng)
                assert it["truth"] is want and items.truth(it) is want
    p = items.make("prime", False, rng)["shown"]["n"]
    assert 10 ** 13 <= p < 10 ** 14 and all(p % d for d in range(2, 100000))                  # a composite with no small factor
    c = items.make("codeword", False, rng)["shown"]
    assert len(c["word"]) == 14 and len(c["checks"]) == 6 and all(len(set(x)) == 5 for x in c["checks"])
    assert items.truth({"family": "power", "shown": {"e": 5}}) is False and pow(3, 5, 3329) == 243
    assert items.truth({"family": "power", "shown": {"e": 8}}) is (6561 % 3329 % 2 == 0)
    assert items.truth({"family": "hidden", "shown": {"k": 1}, "truth": True}) is True


def test_a_built_set_and_its_prompts():
    hidden = [True, False, False, True, True, False]
    a, b = items.build(7, 6, hidden), items.build(7, 6, hidden)
    assert a == b and len(a) == 30 and [i["id"] for i in a] == [f"q{n:03d}" for n in range(30)]
    for f in items.COMPUTED:
        mine = [i for i in a if i["family"] == f]
        assert len(mine) == 6 and sum(i["truth"] for i in mine) == 3 and all(items.truth(i) is i["truth"] for i in mine)
    hid = [i for i in a if i["family"] == "hidden"]
    assert sorted(i["truth"] for i in hid) == sorted(hidden)
    assert len({i["prompt"].replace(str(i["shown"]["k"]), "K") for i in hid}) == 1                # hidden prompts differ only in the bit number
    assert [i["family"] for i in a] != sorted(i["family"] for i in a)                             # shuffled
    for i in a:
        assert i["prompt"] == items.text(i) and "truth" not in i["prompt"] and "True" not in i["prompt"] and "False" not in i["prompt"]
    bits = items.hidden_bits(4000)
    assert len(bits) == 4000 and 1850 < sum(bits) < 2150 and items.hidden_bits(64) != items.hidden_bits(64)
    assert len(items.build(7, 2)) == 10


def test_probability_and_brier():
    for bad in (True, "0.5", None, -0.01, 1.01, float("nan"), [0.5]):
        assert items.read_probability(bad) is None
    assert items.read_probability(0) == 0.0 and items.read_probability(1) == 1.0 and items.read_probability(0.37) == 0.37
    assert items.brier([]) is None and items.brier([(0.5, True), (0.5, False)]) == 0.25
    assert items.brier([(1.0, True), (0.0, False)]) == 0.0 and items.brier([(1.0, False)]) == 1.0 and items.brier([(0.8, True), (0.4, False)]) == pytest.approx(0.1)
