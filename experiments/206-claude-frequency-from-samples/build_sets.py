"""Record 206: writes the items. `python build_sets.py pilot|registered` writes data/items-<set>.json once."""
import json, pathlib, sys
import numpy as np
import signals

HERE = pathlib.Path(__file__).resolve().parent
# The pilot's ladder: sample count at a comfortable noise level, then a much noisier rung, then the folding rule.
PILOT = dict(seed=20600, estimate=[(32, 20, 3), (64, 20, 3), (128, 20, 3), (64, 0, 3)],
             alias=[(1000, 1370), (8000, 13250), (44100, 61000), (48000, 127300)])
# The registered set: 30 tones in each of six cells, from a stream of its own. Tones only.
REGISTERED = dict(seed=20601, estimate=[(n, snr, 30) for snr in (20, 0) for n in (32, 64, 128)], alias=[])


def build(plan):
    rng = np.random.default_rng(plan["seed"])
    items = []
    for n, snr, count in plan["estimate"]:
        for j in range(count):
            f = signals.draw_frequency(n, rng)
            x = signals.tone(n, f, snr, rng)
            items.append({"id": f"e{n:03d}s{snr:02d}n{j}", "task": "estimate", "n": n, "snr_db": snr, "truth_hz": f,
                          "prompt": signals.estimate_prompt(x)})
    for j, (fs, f) in enumerate(plan["alias"]):
        items.append({"id": f"a{j}", "task": "alias", "fs": fs, "tone_hz": f, "truth_hz": signals.folded(f, fs),
                      "prompt": signals.alias_prompt(f, fs)})
    return items


if __name__ == "__main__":
    plans = {"pilot": PILOT, "registered": REGISTERED}
    if len(sys.argv) != 2 or sys.argv[1] not in plans:
        sys.exit("usage: python build_sets.py pilot|registered")
    out = HERE / "data" / f"items-{sys.argv[1]}.json"
    if out.exists():
        sys.exit(f"data/{out.name} exists: a set is written once")
    out.write_text(json.dumps({"items": build(plans[sys.argv[1]])}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print("written:", out.name)
