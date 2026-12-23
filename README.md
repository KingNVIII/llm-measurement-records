# Pre-registered measurements of language models

Three finished experiment records from a small private research lab run by one independent researcher. Each record asks one question about how current Claude models behave on a task whose correct answer is computed, and each was written down before the answer was known.

These are the first records made public. They were copied, unchanged, from the lab's private repository on 23 December 2026.

## The records

| Record | Question | Result |
|---|---|---|
| [206](experiments/206-claude-frequency-from-samples/README.md) | How close to the statistical limit (the Cramér-Rao bound) does a model estimate a tone's frequency from printed samples, without tools? | **Claim not supported.** Sonnet 5.6 never lost a tone at 20 dB and its typical error was 1.3 to 2.1 bounds, about twice a least-squares fit's; the registered line was 2 bounds and one cell came out at 2.11. Haiku 5.5 was grossly wrong on 64 of 180 tones. |
| [616](experiments/616-claude-confidence-calibration/README.md) | Does a model's stated confidence match how often it is right, and does it say 50% when the answer cannot be known? | **Claim not supported.** Both models said exactly 0.5 on every unknowable bit. Haiku 5.5 ignored a base rate stated in the prompt: 1 of 20 answers fell in the acceptable range. |
| [407](experiments/407-claude-decodes-small-codes/README.md) | Can a model decode small error-correcting codes from a check matrix and a syndrome? | **Void.** The API declined 56 of 120 of Sonnet 5.6's harmless exercises as cryptanalysis, so the comparison could not be made. The record reports the refusals as its finding. The prompts were not reworded to get around the safeguard. |

Two of three headline claims failed and one run was void. They are published as they are.

## How a record is made

1. **Written before run.** Sections 1 to 6 of each README (question, background, prediction, what would prove it wrong, method, safety and cost) are frozen by a tagged commit before any registered item is sent to a model.
2. **Frozen by hash.** `frozen-hashes.json` holds the SHA-256 of every file that decides what is sent and how it is scored: prompts, items, scoring code and the sending script. The sending script refuses to send the registered set if any of them has changed.
3. **Pilot on separate items.** Thresholds come from a small pilot whose items are never part of the registered set.
4. **Independent review** of the record and its code before registration.
5. **Sent once, scored once.** One batch through the Message Batches API; raw results are saved before scoring; the frozen `score.py` runs once and its output is `data/result.json`.
6. **Everything later is a dated note** in sections 7 to 10.

## What is here

- `experiments/<record>/README.md`: the record.
- `experiments/<record>/prompts/`: the exact system prompt, user template, answer schema and settings.
- `experiments/<record>/data/`: the items with their true answers, the raw requests and raw API results of the pilot and the registered run, and the scoring output.
- `experiments/<record>/*.py`: item generation, scoring and their tests.
- `scripts/*.mjs`: the sending scripts and their tests.

## Checking the results yourself

Scoring needs Python 3.12 with NumPy and SciPy and makes no network request:

```
cd experiments/206-claude-frequency-from-samples
python -m pytest -q
python score.py --help
```

The raw answers are in `data/runs/full/results.jsonl`, so every number in a record can be recomputed from this repository alone. Sending anything again needs an Anthropic API key and is not needed to check a result.

## Limits, stated plainly

- **The registration dates are the author's word.** The commits that froze each record are in a private repository: 206 is `758173b` (2026-12-23 10:34 US Central), 407 is `ddc3f80` (11:12), 616 is `14c25e5` (12:21). No neutral third party time-stamped them. Later records will be time-stamped publicly at registration.
- **Small scale.** Two models, one run per item, 120 to 360 requests a record. The records say where a result is within noise.
- **One vendor.** All three measure Claude models only.
- **Links that start with `/`** inside the records point to pages of the private lab site and do not work here.
- The records call the lab's owner "the founder"; `approval.json` records the spending approval each batch had.

## Licence

Code is under the MIT licence (`LICENSE`). The records, prompts and data are under Creative Commons Attribution 4.0 (`LICENSE-CC-BY-4.0`): reuse them with credit.
