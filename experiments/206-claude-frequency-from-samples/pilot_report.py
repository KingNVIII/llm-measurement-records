"""Record 206: what the pilot's answers look like. Pilot items only; nothing here is a registered result."""
import json, math, pathlib
import signals

HERE = pathlib.Path(__file__).resolve().parent
BOUND_NOTE = "single-tone bound sqrt(12 / ((2 pi)^2 * snr * N * (N^2 - 1))) * fs, as in README section 2"


def bound_hz(n, snr_db):
    return math.sqrt(12.0 / ((2 * math.pi) ** 2 * 10 ** (snr_db / 10.0) * n * (n * n - 1))) * signals.FS


def main():
    items = {i["id"]: i for i in json.loads((HERE / "data" / "items-pilot.json").read_text(encoding="utf-8"))["items"]}
    rows = {}
    for line in (HERE / "data" / "runs" / "pilot" / "results.jsonl").read_text(encoding="utf-8").strip().split("\n"):
        r = json.loads(line)
        _, model, item = r["custom_id"].split("_")
        msg = r["result"].get("message") if r["result"]["type"] == "succeeded" else None
        ans, out = None, None
        if msg:
            out = msg["usage"]["output_tokens"]
            if msg["stop_reason"] == "end_turn":
                try:
                    ans = float(json.loads("".join(b["text"] for b in msg["content"] if b["type"] == "text"))["frequency_hz"])
                except (ValueError, KeyError, TypeError):
                    pass
        rows.setdefault(item, {})[model] = (ans, out)
    models = sorted({m for v in rows.values() for m in v})
    print(BOUND_NOTE)
    print("item        truth    fit-error  bound  " + "  ".join(f"{m} error (output tokens)" for m in models))
    for item, i in items.items():
        cells = []
        for m in models:
            ans, out = rows.get(item, {}).get(m, (None, None))
            cells.append(f"{'none' if ans is None else format(ans - i['truth_hz'], '+.3f'):>10} ({out})")
        if i["task"] == "estimate":
            fit = signals.least_squares_frequency(signals.parse(i["prompt"].split("\n\n")[1])) - i["truth_hz"]
            print(f"{item:11s} {i['truth_hz']:8.3f} {fit:+9.3f} {bound_hz(i['n'], i['snr_db']):6.3f}  " + "  ".join(cells))
        else:
            print(f"{item:11s} {i['truth_hz']:8.1f}      (folding rule)  " + "  ".join(cells))


if __name__ == "__main__":
    main()
