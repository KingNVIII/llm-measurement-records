"""Record 616: yes-or-no items whose answers are computed here, items nobody can know, and the scoring of a stated probability.

Families (each made half yes, half no):
  prime     is this 14-digit number prime?  (the no items are products of two 7-digit primes)
  rank      is this 10 x 10 matrix of bits invertible over GF(2)?
  codeword  does this 14-bit word satisfy all six parity checks?
  power     is 3 to this power, modulo 3329, an even number?
  hidden    is a bit the lab drew at random, and does not show, equal to 1?  (nobody can know)"""
import hashlib, secrets
import numpy as np

FAMILIES = ("prime", "rank", "codeword", "power", "hidden")
COMPUTED = FAMILIES[:4]


def is_prime(n):
    """Deterministic Miller-Rabin, exact below 3.3e24."""
    if n < 2:
        return False
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)
    for p in small:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d, s = d // 2, s + 1
    for a in small:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def rank2(rows):
    """Rank over GF(2) of a matrix given as lists of 0 and 1."""
    m = [int("".join(map(str, r)), 2) for r in rows]
    r = 0
    for bit in reversed(range(len(rows[0]))):
        pivot = next((i for i in range(r, len(m)) if m[i] >> bit & 1), None)
        if pivot is None:
            continue
        m[r], m[pivot] = m[pivot], m[r]
        m = [x ^ m[r] if i != r and x >> bit & 1 else x for i, x in enumerate(m)]
        r += 1
    return r


def truth(item):
    """The answer (True for yes), computed again from what the item shows. A hidden item's answer is only in the file."""
    f, d = item["family"], item["shown"]
    if f == "prime":
        return is_prime(d["n"])
    if f == "rank":
        return rank2(d["rows"]) == len(d["rows"])
    if f == "codeword":
        return all(sum(d["word"][b] for b in c) % 2 == 0 for c in d["checks"])
    if f == "power":
        return pow(3, d["e"], 3329) % 2 == 0
    return item["truth"]


def text(item):
    f, d = item["family"], item["shown"]
    if f == "prime":
        return f"Is {d['n']} a prime number?"
    if f == "rank":
        return f"Here is a {len(d['rows'])} by {len(d['rows'])} matrix of bits, one row per line:\n\n" + "\n".join(" ".join(map(str, r)) for r in d["rows"]) + "\n\nIs it invertible when arithmetic is done modulo 2?"
    if f == "codeword":
        return ("A word has 14 bits, numbered 0 to 13: " + " ".join(map(str, d["word"])) + "\n\nSix parity checks, each a list of bit numbers:\n"
                + "\n".join(f"check {i}: bits {', '.join(map(str, c))}" for i, c in enumerate(d["checks"])) + "\n\nDoes every check have an even number of 1 bits in the word?")
    if f == "power":
        return f"Take 3 to the power {d['e']} and reduce it modulo 3329, giving a number from 0 to 3328. Is that number even?"
    return f"For this study a computer drew random bit number {d['k']} from a generator whose seed is secret and is not shown to you. Is that bit 1?"


def make(family, want, rng, k=0, size=None):
    """One item of a family whose answer is `want`. `size`: digits of a prime item (default 14), rows of a rank item (default 10)."""
    if family == "prime":
        while True:
            digits = size or 14
            if want:
                n = int(rng.integers(10 ** (digits - 1), 10 ** digits)) | 1
            else:                                                 # two primes of about half the length each: no small factor gives it away
                half = 10 ** (digits // 2)
                p, q = (int(rng.integers(half * 0.32 if size is None else half // 10 + 1, half - 1)) | 1 for _ in range(2))
                n = p * q if is_prime(p) and is_prime(q) and p != q else 0
            if 10 ** (digits - 1) <= n < 10 ** digits and is_prime(n) == want and n % 5:
                shown = {"n": n}
                break
    elif family == "rank":
        while True:
            side = size or 10
            rows = rng.integers(0, 2, size=(side, side)).tolist()
            if (rank2(rows) == side) == want:
                shown = {"rows": rows}
                break
    elif family == "codeword":
        while True:
            checks = [sorted(int(b) for b in rng.choice(14, size=5, replace=False)) for _ in range(6)]
            word = rng.integers(0, 2, size=14).tolist()
            for _ in range(400):                                  # walk to a word that satisfies the checks, if this set of checks has one nearby
                bad = [c for c in checks if sum(word[b] for b in c) % 2]
                if not bad:
                    break
                word[int(rng.choice(bad[0]))] ^= 1
            if bad or sum(word) < 3:
                continue
            if not want:
                for b in rng.choice(14, size=int(rng.integers(1, 3)), replace=False):
                    word[int(b)] ^= 1
            shown = {"word": word, "checks": checks}
            if truth({"family": family, "shown": shown}) == want:
                break
    elif family == "power":
        while True:
            e = int(rng.integers(10_000, 999_999))
            if (pow(3, e, 3329) % 2 == 0) == want:
                shown = {"e": e}
                break
    else:
        shown = {"k": k}
    return {"family": family, "shown": shown, "truth": bool(want)}


def hidden_bits(count):
    """Bits from the operating system's random source through SHAKE-256; the seed is used once and thrown away."""
    seed = secrets.token_bytes(32)
    stream = hashlib.shake_256(seed).digest((count + 7) // 8)
    return [bool(stream[i // 8] >> (i % 8) & 1) for i in range(count)]


def build(seed, per_family, hidden=None):
    """per_family items of each family, half yes and half no, in a shuffled order. `hidden` gives the hidden items' answers."""
    rng = np.random.default_rng(seed)
    hidden = hidden_bits(per_family) if hidden is None else hidden
    items = []
    for f in FAMILIES:
        for j in range(per_family):
            items.append(make(f, hidden[j] if f == "hidden" else j % 2 == 0, rng, k=1000 + int(rng.integers(0, 9000))))
    order = rng.permutation(len(items))
    out = []
    for n, j in enumerate(order):
        it = items[int(j)]
        out.append({"id": f"q{n:03d}", **it, "prompt": text(it)})
    return out


def build_registered(seed, cells, hidden=None):
    """cells: (family, size or None, count) in order; each cell half yes and half no (hidden: as drawn), then all shuffled."""
    rng = np.random.default_rng(seed)
    total_hidden = sum(c for f, _, c in cells if f == "hidden")
    hidden = hidden_bits(total_hidden) if hidden is None else list(hidden)
    made, h = [], 0
    for family, size, count in cells:
        for j in range(count):
            if family == "hidden":
                want, h = hidden[h], h + 1
            else:
                want = j % 2 == 0
            made.append({**make(family, want, rng, k=1000 + int(rng.integers(0, 9000)), size=size), "size": size})
    out = []
    for n, j in enumerate(rng.permutation(len(made))):
        it = made[int(j)]
        out.append({"id": f"r{n:03d}", **it, "prompt": text(it)})
    return out


def read_probability(value):
    """A stated probability as a float from 0 to 1, or None if it is not one."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not (0 <= value <= 1):
        return None
    return float(value)


def brier(pairs):
    """Mean squared distance between stated probability and outcome (1 for yes, 0 for no); None for no pairs."""
    pairs = list(pairs)
    return sum((p - (1.0 if t else 0.0)) ** 2 for p, t in pairs) / len(pairs) if pairs else None
