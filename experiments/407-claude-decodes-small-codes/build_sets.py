"""Record 407: writes the items. `python build_sets.py pilot` writes data/items-pilot.json once."""
import json, pathlib, sys
import numpy as np
import codes

HERE = pathlib.Path(__file__).resolve().parent
# (code, number of flipped bits, how many items)
PILOT = dict(seed=40700, cells=[("hamming7", 1, 2), ("surface3", 1, 3), ("surface3", 2, 2), ("surface5", 1, 3), ("surface5", 2, 3), ("surface5", 3, 3)])


REGISTERED = dict(seed=40711, codes=("surface5", "plain24"), least=(1, 2, 3, 4, 5), per_cell=12)


def build_registered(plan, pilot):
    """Per code and per least number of flips, syndromes drawn evenly from all syndromes with that least number; none that the pilot used."""
    rng = np.random.default_rng(plan["seed"])
    used = {(i["code"], codes.as_int(i["syndrome"])) for i in pilot}
    items = []
    for name in plan["codes"]:
        seen = codes.table(name)[0]
        checks = len(codes.code(name)[1])
        for m in plan["least"]:
            pool = sorted(s for s, (w, _) in seen.items() if w == m and (name, s) not in used)
            for k, j in enumerate(sorted(int(x) for x in rng.choice(len(pool), size=plan["per_cell"], replace=False))):
                target = [pool[j] >> i & 1 for i in range(checks)]
                items.append({"id": f"{name}m{m}n{k}", "code": name, "least": m, "syndrome": target, "prompt": codes.text(name, target)})
    return items


def build(plan):
    rng = np.random.default_rng(plan["seed"])
    items = []
    for name, weight, count in plan["cells"]:
        n = codes.code(name)[0]
        seen = set()
        while len(seen) < count:
            error = tuple(sorted(int(b) for b in rng.choice(n, size=weight, replace=False)))
            if error in seen or not any(codes.syndrome(name, error)):
                continue
            seen.add(error)
            target = codes.syndrome(name, error)
            items.append({"id": f"{name}w{weight}n{len(seen) - 1}", "code": name, "weight": weight, "error": list(error), "syndrome": target, "prompt": codes.text(name, target)})
    return items


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("pilot", "registered"):
        sys.exit("usage: python build_sets.py pilot | registered")
    out = HERE / "data" / f"items-{sys.argv[1]}.json"
    if out.exists():
        sys.exit(f"data/{out.name} exists: a set is written once")
    pilot = lambda: json.loads((HERE / "data" / "items-pilot.json").read_text(encoding="utf-8"))["items"]
    items = build(PILOT) if sys.argv[1] == "pilot" else build_registered(REGISTERED, pilot())
    out.write_text(json.dumps({"items": items}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("written:", out.name)
