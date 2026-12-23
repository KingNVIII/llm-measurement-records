"""Tests of codes.py: the codes are what they claim to be, and a correction is graded by arithmetic, not by string match."""
import itertools
import numpy as np
import pytest
import codes


@pytest.mark.parametrize("d", [3, 5])
def test_the_surface_code_is_a_valid_code_of_distance_d(d):
    z, x = codes.surface(d)
    n = d * d
    assert len(z) == len(x) == (n - 1) // 2 and all(len(c) in (2, 4) for c in z + x)
    hz, hx = codes.matrix(z, n), codes.matrix(x, n)
    assert not ((hz.astype(int) @ hx.T.astype(int)) % 2).any()                      # every Z check commutes with every X check
    assert codes.rank(hz) == codes.rank(hx) == (n - 1) // 2                          # independent checks: one logical bit
    name = f"surface{d}"
    least = None                                                                    # the smallest undetected X error that is not a stabilizer
    for w in range(1, d + 1):
        if any(not any(codes.syndrome(name, c)) and not codes.same_correction(name, [], list(c)) for c in itertools.combinations(range(n), w)):
            least = w
            break
    assert least == d


def test_hamming_and_steane():
    assert sorted(tuple(codes.syndrome("hamming7", [b])) for b in range(7)) == sorted(t for t in itertools.product((0, 1), repeat=3) if any(t))
    for b in range(7):
        assert codes.syndrome("hamming7", [b]) == [(b + 1) >> j & 1 for j in range(3)]
        assert codes.minimum_weight("hamming7", codes.syndrome("hamming7", [b])) == [[b]]
    assert codes.grade("hamming7", [2], [2]) == ("right", 1) and codes.grade("hamming7", [2], [0, 1]) == ("logical error", 2)   # a classical code has no stabilizer to hide in
    assert codes.grade("steane", [0, 2], [4, 6]) == ("right", 2)                     # differs by the stabilizer 0, 2, 4, 6
    assert codes.grade("steane", [0], [1, 2]) == ("logical error", 2) and codes.grade("hamming7", [0, 2], [4, 6]) == ("logical error", 2)


def test_grading():
    z, x = codes.surface(3)
    stab = x[0]
    one = stab[:1]
    other = [b for b in stab if b not in one]
    assert codes.syndrome("surface3", one) == codes.syndrome("surface3", other)
    assert codes.grade("surface3", one, other)[0] == "right" and codes.grade("surface3", one, one) == ("right", 1)
    assert codes.grade("surface3", [4], [0])[0] == "wrong syndrome" and codes.grade("surface3", [4], [])[0] == "wrong syndrome"
    logical = next(list(c) for c in itertools.combinations(range(9), 3) if not any(codes.syndrome("surface3", c)) and not codes.same_correction("surface3", [], list(c)))
    wrong = sorted(set(logical) ^ {4})
    assert codes.syndrome("surface3", wrong) == codes.syndrome("surface3", [4]) and codes.grade("surface3", [4], wrong)[0] == "logical error"
    for bad in ("4", [4, 4], [9], [-1], [True], [4.0], None, {"flip": [4]}):
        assert codes.grade("surface3", [4], bad) == ("invalid", None)
    assert codes.grade("surface3", [], []) == ("right", 0)


def test_rank_and_minimum_weight():
    assert codes.rank(np.eye(4, dtype=np.uint8)) == 4 and codes.rank([[1, 1, 0], [0, 1, 1], [1, 0, 1]]) == 2 and codes.rank(np.zeros((2, 3))) == 0
    for name in ("surface3", "surface5"):
        n = codes.code(name)[0]
        for b in range(n):
            best = codes.minimum_weight(name, codes.syndrome(name, [b]))
            assert all(len(c) == 1 for c in best) and [b] in best
    with pytest.raises(ValueError):
        codes.minimum_weight("hamming7", [1, 1, 1, 1])
    two = codes.minimum_weight("surface5", codes.syndrome("surface5", [0, 12]))
    assert all(len(c) == 2 for c in two) and [0, 12] in two


def test_the_task_text_and_the_pilot_items():
    import build_sets
    t = codes.text("surface3", [1, 0, 0, 1])
    assert "9 bits, numbered 0 to 8, and 4 parity checks" in t and "in order: 1 0 0 1" in t and "check 0: bits 0, 1, 3, 4" in t
    items = build_sets.build(build_sets.PILOT)
    assert len(items) == 16 and len({i["id"] for i in items}) == 16 and items == build_sets.build(build_sets.PILOT)
    for i in items:
        assert len(i["error"]) == i["weight"] and codes.syndrome(i["code"], i["error"]) == i["syndrome"] and any(i["syndrome"])
        assert i["prompt"] == codes.text(i["code"], i["syndrome"]) and "error" not in i["prompt"]
        assert codes.grade(i["code"], i["error"], i["error"])[0] == "right"
