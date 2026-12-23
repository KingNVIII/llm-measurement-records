"""Record 407: small codes with bit-flip errors, exact reference decoders, and the scoring of a correction.

Bits are numbered from 0. An error is a set of flipped bits; a check is a set of bits whose parity it reports.
For the two quantum codes only X (bit-flip) errors are used, so the Z-type checks are the parity checks and two
corrections that differ by an X-type stabilizer are the same correction."""
import itertools
import numpy as np

HAMMING = [[0, 2, 4, 6], [1, 2, 5, 6], [3, 4, 5, 6]]                 # check j holds the bits whose number + 1 has binary digit j set
# An unstructured code for comparison: 24 bits, 12 checks of 6 bits each, drawn once with numpy.random.default_rng(40703) and written out here.
PLAIN24 = [[3, 11, 12, 14, 21, 22],
           [3, 5, 8, 16, 17, 21],
           [5, 6, 7, 9, 12, 17],
           [1, 4, 5, 11, 17, 18],
           [0, 5, 9, 19, 21, 23],
           [2, 12, 16, 17, 20, 21],
           [2, 3, 7, 18, 22, 23],
           [0, 6, 10, 11, 21, 23],
           [4, 11, 12, 15, 19, 23],
           [1, 3, 12, 13, 14, 15],
           [0, 3, 6, 7, 8, 9],
           [1, 4, 8, 11, 15, 20]]


def surface(d):
    """The rotated surface code of odd distance d on a d x d grid (bit r * d + c): its Z-type and X-type checks."""
    q = lambda r, c: r * d + c
    z, x = [], []
    for i in range(d - 1):
        for j in range(d - 1):
            (z if (i + j) % 2 == 0 else x).append([q(i, j), q(i, j + 1), q(i + 1, j), q(i + 1, j + 1)])
    for i in range(d - 1):
        if i % 2 == 1:
            z.append([q(i, 0), q(i + 1, 0)])                          # left edge
        if (i + d - 1) % 2 == 0:
            z.append([q(i, d - 1), q(i + 1, d - 1)])                  # right edge
    for j in range(d - 1):
        if j % 2 == 0:
            x.append([q(0, j), q(0, j + 1)])                          # top edge
        if (j + d - 1) % 2 == 1:
            x.append([q(d - 1, j), q(d - 1, j + 1)])                  # bottom edge
    return z, x


def matrix(checks, n):
    m = np.zeros((len(checks), n), dtype=np.uint8)
    for i, c in enumerate(checks):
        m[i, c] = 1
    return m


def rank(m):
    """Rank over GF(2)."""
    m = (np.array(m, dtype=np.uint8) % 2).copy()
    r = 0
    for c in range(m.shape[1] if m.size else 0):
        rows = [i for i in range(r, m.shape[0]) if m[i, c]]
        if not rows:
            continue
        m[[r, rows[0]]] = m[[rows[0], r]]
        for i in range(m.shape[0]):
            if i != r and m[i, c]:
                m[i] ^= m[r]
        r += 1
    return r


CODES = {}


def code(name):
    """n, the parity checks (lists of bits), and the X-type stabilizers a correction may differ by (none for a classical code)."""
    if name not in CODES:
        if name == "hamming7":
            CODES[name] = (7, HAMMING, [])
        elif name == "steane":
            CODES[name] = (7, HAMMING, HAMMING)
        elif name == "plain24":
            CODES[name] = (24, PLAIN24, [])
        else:
            d = {"surface3": 3, "surface5": 5}[name]
            z, x = surface(d)
            CODES[name] = (d * d, z, x)
    return CODES[name]


def syndrome(name, flips):
    n, checks, _ = code(name)
    f = set(flips)
    return [len(f.intersection(c)) % 2 for c in checks]


def same_correction(name, error, correction):
    """True when flipping `correction` after `error` leaves the code where it started: the two differ by a stabilizer (or not at all)."""
    n, checks, stab = code(name)
    rest = np.zeros(n, dtype=np.uint8)
    for b in list(error) + list(correction):
        rest[b] ^= 1
    if not rest.any():
        return True
    if not stab or any(syndrome(name, np.flatnonzero(rest))):
        return False
    s = matrix(stab, n)
    return rank(np.vstack([s, rest])) == rank(s)


def grade(name, error, answer):
    """One answer: 'invalid' (not a list of distinct bit numbers), 'wrong syndrome', 'logical error' or 'right'; and its weight."""
    n = code(name)[0]
    if not isinstance(answer, list) or any(isinstance(b, bool) or not isinstance(b, int) or not 0 <= b < n for b in answer) or len(set(answer)) != len(answer):
        return "invalid", None
    if syndrome(name, answer) != syndrome(name, error):
        return "wrong syndrome", len(answer)
    return ("right" if same_correction(name, error, answer) else "logical error"), len(answer)


def minimum_weight(name, target):
    """Every smallest set of flips that gives the syndrome `target`."""
    n = code(name)[0]
    for w in range(n + 1):
        found = [list(c) for c in itertools.combinations(range(n), w) if syndrome(name, c) == list(target)]
        if found:
            return found
    raise ValueError("no set of flips gives this syndrome")


TABLES = {}


def table(name):
    """For every syndrome some set of flips can give (as an integer, check i = binary digit i): the least number of flips, and one last flip on a shortest way there."""
    if name not in TABLES:
        n, checks, _ = code(name)
        single = [sum(1 << i for i, c in enumerate(checks) if b in c) for b in range(n)]
        seen, front, w = {0: (0, None)}, [0], 0
        while front:
            w, nxt = w + 1, []
            for s in front:
                for b, x in enumerate(single):
                    if s ^ x not in seen:
                        seen[s ^ x] = (w, b)
                        nxt.append(s ^ x)
            front = nxt
        TABLES[name] = (seen, single)
    return TABLES[name]


def as_int(target):
    return sum(int(v) << i for i, v in enumerate(target))


def least(name, target):
    """The least number of flipped bits that gives the syndrome `target`."""
    return table(name)[0][as_int(target)][0]


def one_least(name, target):
    """One smallest set of flips that gives the syndrome `target`."""
    seen, single = table(name)
    s, out = as_int(target), []
    while s:
        b = seen[s][1]
        out.append(b)
        s ^= single[b]
    return sorted(out)


def judge(name, target, answer):
    """One answer to "give a smallest set": 'not a set of bits', 'wrong checks', 'more than needed' or 'smallest'."""
    n = code(name)[0]
    if not isinstance(answer, list) or any(isinstance(b, bool) or not isinstance(b, int) or not 0 <= b < n for b in answer) or len(set(answer)) != len(answer):
        return "not a set of bits"
    if syndrome(name, answer) != list(target):
        return "wrong checks"
    if len(answer) < least(name, target):
        raise AssertionError("an answer smaller than the least weight: the table is wrong")
    return "smallest" if len(answer) == least(name, target) else "more than needed"


def text(name, target):
    """The task as the model sees it."""
    n, checks, _ = code(name)
    lines = [f"A code has {n} bits, numbered 0 to {n - 1}, and {len(checks)} parity checks. Each check reports 1 if an odd number of its bits were flipped and 0 otherwise.", ""]
    lines += [f"check {i}: bits {', '.join(map(str, c))}" for i, c in enumerate(checks)]
    lines += ["", "Some bits were flipped. The checks report, in order: " + " ".join(map(str, target)), "",
              "Give a smallest set of bits whose flipping makes the checks report exactly these values."]
    return "\n".join(lines)
