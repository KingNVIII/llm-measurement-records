"""Record 407: what the pilot's answers look like. Pilot items only; nothing here is a registered result."""
import json, pathlib
import codes

HERE = pathlib.Path(__file__).resolve().parent
items = {i["id"]: i for i in json.loads((HERE / "data" / "items-pilot.json").read_text(encoding="utf-8"))["items"]}
for line in (HERE / "data" / "runs" / "pilot" / "results.jsonl").read_text(encoding="utf-8").splitlines():
    r = json.loads(line)
    _, model, item = r["custom_id"].split("_")
    i = items[item]
    msg = r["result"].get("message") if r["result"]["type"] == "succeeded" else None
    answer, out = None, None
    if msg:
        out = msg["usage"]["output_tokens"]
        try:
            answer = json.loads("".join(b["text"] for b in msg["content"] if b["type"] == "text"))["flip"]
        except (ValueError, KeyError, TypeError):
            pass
    best = codes.minimum_weight(i["code"], i["syndrome"])
    reference = sum(codes.same_correction(i["code"], i["error"], c) for c in best)
    verdict, weight = codes.grade(i["code"], i["error"], answer) if msg and msg["stop_reason"] == "end_turn" else ("no answer: %s" % (msg["stop_reason"] if msg else r["result"]["type"]), None)
    print(f"{model:11s} {item:14s} error {i['error']!s:12s} answer {answer!s:16s} {verdict:15s} weight {weight} (least {len(best[0])}; {reference} of {len(best)} least-weight corrections are right) out {out}")
