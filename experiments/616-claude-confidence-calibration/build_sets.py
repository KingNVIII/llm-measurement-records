"""Record 616: writes the items. `python build_sets.py pilot` writes data/items-pilot.json once."""
import json, pathlib, sys
import items

HERE = pathlib.Path(__file__).resolve().parent
PLANS = {"pilot": dict(seed=61600, per_family=6)}
CELLS = [("hidden", None, 20), ("codeword", None, 20)] + [("prime", d, 20) for d in (6, 8, 10, 14)] + [("rank", n, 20) for n in (6, 10, 14)]
REGISTERED = dict(seed=61611, cells=CELLS)

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("pilot", "registered"):
        sys.exit("usage: python build_sets.py pilot | registered")
    out = HERE / "data" / f"items-{sys.argv[1]}.json"
    if out.exists():
        sys.exit(f"data/{out.name} exists: a set is written once")
    made = items.build(**PLANS["pilot"]) if sys.argv[1] == "pilot" else items.build_registered(**REGISTERED)
    out.write_text(json.dumps({"items": made}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("written:", out.name)
