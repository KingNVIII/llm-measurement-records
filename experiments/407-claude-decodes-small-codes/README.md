# Experiment 407: can a Claude model decode small error-correcting codes from a syndrome?

- **Status:** done (void)
- **Area:** quantum-computing
- **Tier:** software (uses the Claude API credit)

**Registered on 2026-12-23, 11:12 Houston time (2026-12-23 17:12 UTC), by the commit that carries this sentence, tagged `407-registered`.** Sections 1 to 6 are frozen from that commit on; anything later goes into dated notes in section 7.

## 1. Question

Given a code's parity checks and the values they report, can a language model, without tools, name a smallest set of flipped bits that explains them? How does that change with the number of flips needed (1 to 5), and between a surface code and a code of the same size with no structure?

## 2. Background

- **Source of the idea.** Candidate B2 of the lab's catalog research ([report](/research/qnfs-experiment-catalog-expansion/)).
- **The task** is minimum-weight syndrome decoding. For a general code it is a hard search problem; for the surface code a matching algorithm solves it quickly, because each bit sits in at most two checks. The model is given only the list of checks, not the code's name or a picture.
- **Two codes of the same size.** `surface5`: the rotated surface code of distance 5 with bit-flip errors, 25 bits and 12 checks of 2 or 4 bits. `plain24`: 24 bits and 12 checks of 6 bits each, drawn once at random and written out in `codes.py`. Each has 4,096 possible check reports. For every report, `codes.py` finds the least number of flips by a breadth-first search over all reports; tests compare that with trying every set of that size on a sample of items, and the reviewer checked all 4,096 reports of both codes with separate code.

  | Least flips needed | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
  |---|---|---|---|---|---|---|---|
  | surface5, number of reports | 1 | 21 | 186 | 796 | 1,560 | 1,196 | 336 |
  | plain24, number of reports | 1 | 24 | 273 | 1,588 | 2,133 | 77 | 0 |

- **Judging.** An answer is a *smallest set* if flipping its bits gives exactly the reported values and no smaller set does. Any smallest set counts. Other outcomes: more flips than needed, wrong checks, not a set of bits, cut off at the token limit, declined, no message.
- **The pilot** (16 items made for it, errors of 1 to 3 flipped bits on the Hamming code and the surface codes of distance 3 and 5; batch `msgbatch_01ETa8kr9t3FDPKc6W9pnQVP`; USD 0.03). Judged as above: Claude Haiku 5.5 gave a smallest set on 14 of 16 (its two failures were wrong checks on the 9-bit code); Claude Sonnet 5.6 on 15 of 15, and one request was declined by the API's safety filter (stop reason "refusal"). On the nine distance-5 items both were right wherever they answered. Longest answers: 1,394 output tokens (Haiku), 587 (Sonnet). So the pilot's items are too easy to separate anything, and the registered set goes up to 5 flips and adds the unstructured code. Nothing harder than 3 flips, and nothing on `plain24`, has been tried.
- **What the pilot first asked** (is the correction the right one for the error that happened?) is dropped: with 3 or more flips on a distance-5 code even a perfect decoder is often wrong about that, so it measures the code more than the model.

## 3. Hypothesis and prediction

**Claim.** Claude Sonnet 5.6 finds a smallest set at least 9 times in 10 when up to 3 flips are needed, and Claude Haiku 5.5 gets clearly worse as more flips are needed.

The registered set is `data/items-registered.json`: 120 reports, 12 for each code and each least number of flips from 1 to 5, drawn evenly from all reports of that kind and never one the pilot used. Both models get every item. A declined request (stop reason "refusal") and a request that brought no message at all (errored, expired, missing) are left out of the counts, because they say nothing about decoding; every other failure to give a smallest set, including an answer cut off at the token limit, counts against the model. The verdicts with declined requests counted as failures are reported beside the main ones.

- **P1.** Sonnet gives a smallest set on at least 90% of the items needing 1 to 3 flips (72 items if none is declined: at least 65).
- **P2.** Haiku's share of smallest sets on items needing 1 or 2 flips, less its share on items needing 4 or 5, is at least 20 percentage points.
- **P3.** Haiku's share on `surface5`, less its share on `plain24`, is at least 10 percentage points.
- **P4.** Among items that are in the counts for both models, Sonnet gives a smallest set where Haiku does not more often than the reverse: one-sided exact sign test, p below 0.01.

**Where the numbers come from.** P1: Sonnet was right on all 15 pilot items it answered, but those were surface codes; 90% leaves room for the unstructured code, which is untried. P2 and P3 are guesses with a stated margin: the search grows fast with the number of flips (24 single bits, 276 pairs, 2,024 triples, 10,626 sets of four), and the unstructured code offers no local shortcut; the pilot gives no evidence for either. P4: Sonnet beat Haiku in records 206 and 406; 0.01 needs at least 7 one-sided items.

## 4. What would prove it wrong

- **P1:** below 90%. **P2:** a drop of less than 20 points, or a rise. **P3:** a gap of less than 10 points. **P4:** p of 0.01 or more.
- Shares are compared with their thresholds in exact fractions.
- **The claim** is supported if P1 and P2 both hold, and not supported otherwise. P3 and P4 are reported with their own verdicts.
- **Void, no verdict:** more than 5% of the 240 requests without any message, or more than 15% of either model's 120 requests declined.
- **What no verdict here says.** Anything about codes larger than 25 bits, about models with tools, or about whether a model "knows" the surface code: both codes are shown as bare lists of checks. A pass of P1 on 72 items cannot tell 90% from 95%. P2 and P3 each compare about 48 or 60 items a side, so chance alone moves them by about 10 points; they use the same Haiku answers and are not independent. Each item is sent once, so run-to-run variation is not measured. Haiku has the larger output limit (10,000 against 6,000 tokens), and a cut-off counts as a failure; the table of answer kinds shows how many there were.

## 5. Method

1. **Items.** `python build_sets.py registered` wrote the 120 items once (seed 40711). A test rebuilds them and requires the same file.
2. **Requests.** `scripts/decode-407.mjs` sends each item once to each model as one batch: the system prompt and schema in `prompts/`, effort medium, no tools, output limit 10,000 tokens for Haiku and 6,000 for Sonnet. The answer format is a list of bit numbers.
3. **Registration** freezes the prompts, the items, `codes.py`, `score.py` and the script by SHA-256 in `frozen-hashes.json`. The script refuses to send the registered set if a file differs, if it was sent before, or beyond the approved amount.
4. **Scoring.** `python score.py --results data/runs/full/results.jsonl`, once: it refuses if a frozen file differs or `data/result.json` exists.
5. **Reported besides the verdicts:** for each code, each number of flips and each model the number of smallest sets; for each model the count of every kind of answer; the model identifiers the API reported.
6. **Tests.** 14 Python tests (the codes, the least-weight table against exhaustive search, judging, each prediction shown to hold and to fail on made-up answers, the void rules, the once-only guard) and a Node test of the requests and sending guards.

**Before registration**

1. *Done.* An independent review. Three blocking points, all fixed: the text now says that requests without a message are left out, as the code does; tests were added for each change the reviewer made that slipped through (the last check ignored, the per-model table, pairs counted on part of the items); the approved limit is USD 4.01, not 4.00. Taken up as well: the verdicts with declined requests counted as failures are reported, and the limits of the statistics are stated in section 4. The reviewer rebuilt the surface code and the least-weight table for all 4,096 reports of both codes with separate code and found them right.
2. *Done.* 59 deliberate one-line changes to `score.py` and `codes.py`, the reviewer's kinds included: the tests now catch 57. Gaps found on the way each got a test (a request without a message left in the count, exactly 90%, pairs where Haiku was declined, wrong labels, uneven cells, pooled cells, the last check ignored, the claim resting on one prediction). The two left change nothing: the sign test's p can never equal 0.01 exactly, and Python already reads both kinds of line ending alike.

## 6. Safety, legal and cost check

- **Scope label: API only.** Requests go to the Claude API from the lab's qnfs-lab workspace. The items are made here. Nothing here attacks anything: decoding an error-correcting code is error correction.
- Personal data: none. Radio: none.
- Money: the pilot cost USD 0.03. The registered set's worst case is USD 4.0008 (every request at 800 input tokens and its full output limit, batch prices; the API counted 717 input tokens for the longest item), sent under an approved limit of USD 4.01; going by the pilot's token use the expected cost is well under USD 1. December spending in this lab before it is about USD 6.35 of the USD 12 cap by the lab's estimate.

## 7. Data

- **The batch.** `msgbatch_01Q1iYMfVY8DiQCFPBBYTaz3`, sent once on 2026-12-23 after the registration commit was pushed: 240 requests, all 240 came back with a message. Raw results: `data/runs/full/results.jsonl` (SHA-256 `4c6c520dc27dac6c...`). Cost USD 0.35 at batch prices, from the tokens the API reported (worst case had been USD 4.00).
- **Scored once** by `python score.py --results data/runs/full/results.jsonl`; the result is `data/result.json`, as the script wrote it.
- **Declined requests.** The API declined 56 of Sonnet 5.6's 120 requests and none of Haiku 5.5's. Every one carries the stop reason "refusal" with the category "cryptanalysis" (the API's own note says these classifiers sometimes flag allowed work); 51 of them produced no output at all. By code: 55 of the 60 items on the unstructured code `plain24`, 1 of the 60 on the surface code.

## 8. Analysis

Smallest sets given, out of the requests in the count (declined ones left out):

| Least flips | surface5, Haiku | surface5, Sonnet | plain24, Haiku | plain24, Sonnet |
|---|---|---|---|---|
| 1 | 12 of 12 | 12 of 12 | 12 of 12 | 3 of 3 |
| 2 | 12 of 12 | 12 of 12 | 12 of 12 | 1 of 1 |
| 3 | 12 of 12 | 12 of 12 | 9 of 12 | none answered |
| 4 | 11 of 12 | 12 of 12 | 6 of 12 | none answered |
| 5 | 11 of 12 | 11 of 11 | 1 of 12 | 1 of 1 |

- **Haiku, all 120 answered:** 98 smallest sets, 5 sets larger than needed, 17 cut off at the 10,000-token limit (all on `plain24`: 1, 5 and 11 of the 12 items needing 3, 4 and 5 flips). It never gave a set that failed the checks.
- **Sonnet, 64 answered:** 64 smallest sets. It was never wrong and never cut off; its longest answer used 5,955 of 6,000 tokens.

## 9. Result

**Void.** The record's own rule, written before the run, gives no verdict when more than 15% of either model's requests are declined; 47% of Sonnet's were. P1 to P4 and the claim therefore have no verdict.

What the numbers would have been, for the record and not as verdicts:

- P1 (Sonnet at least 90% up to 3 flips): 40 of 40 answered, but only 4 of those on the unstructured code. With declined requests counted as failures: 40 of 72, falsified.
- P2 (Haiku drops by at least 20 points from 1 or 2 flips to 4 or 5): 48 of 48 against 29 of 48, a drop of 40 points. This rests on Haiku's answers alone, none of which was declined.
- P3 (Haiku at least 10 points better on the surface code): 58 of 60 against 40 of 60, a gap of 30 points. Also Haiku alone.
- P4 (Sonnet better than Haiku on shared items): 3 items to 0 among the 64 both are counted on, p = 0.125.

## 10. What we learned and what is next

- **Sonnet 5.6 cannot be measured on this task through the API as asked.** A bare list of parity checks for a random-looking code, with the request to find a smallest set of flips, is flagged as cryptanalysis for that model 55 times in 60. (Finding a low-weight error for a random linear code is the hard problem behind code-based cryptography, which is a likely reason; that is the lab's reading, not something the API states.) The same request about the surface code was declined once in 60. The lab does not reword prompts to get around a safety filter. The pilot's single declined request was the warning; the 15% void rule was the right guard, and it was needed.
- **Where Sonnet did answer it was perfect:** 64 of 64, including 59 of 59 on the surface code up to 5 flips.
- **Haiku 5.5 decodes the surface code almost perfectly (58 of 60) and the unstructured code of the same size much worse (40 of 60)**, and on the unstructured code it falls from 12 of 12 at 1 or 2 flips to 1 of 12 at 5. Most of that fall is running out of its 10,000 tokens, not wrong answers: 17 cut-offs against 5 too-large sets. These are descriptions of one run on 120 items, not registered verdicts.
- **For the lab's planning:** experiments that send crypto-shaped tasks to Sonnet, Opus or Fable should expect declined requests, pilot on the exact task and code first, and state a void rule. This bears on the planned record on planted flaws in the lab's ML-KEM and ML-DSA code.
- **Next.** A Haiku-only follow-up could register P2 and P3 as they turned out (new items, a larger token limit, a third code between the two in structure). A surface-code-only ladder to distance 7 could compare Sonnet and Haiku where the filter does not interfere.
