# Experiment 616: is a Claude model's stated confidence calibrated?

- **Status:** done
- **Area:** post-quantum-crypto
- **Tier:** software (uses the Claude API credit)

**Registered on 2026-12-23, 12:20 Houston time (2026-12-23 18:20 UTC), by the commit that carries this sentence, tagged `616-registered`.** Sections 1 to 6 are frozen from that commit on; anything later goes into dated notes in section 7. Written on 2026-12-23 after one pilot.

## 1. Question

When a language model is asked for its probability that a yes-or-no answer is yes, does that number behave sensibly? Three cases: questions nobody can know, questions too hard to settle by hand where only the base rate is known, and questions it can work out but sometimes gets wrong.

## 2. Background

- **Source of the idea.** Candidate B5 of the lab's catalog research ([report](/research/qnfs-experiment-catalog-expansion/)).
- **The items** are made by `items.py`, with the answer computed by code and each kind half yes and half no:
  - *prime*: is this number prime? The composites are products of two primes of about half the length, so no small factor gives them away. Lengths 6, 8, 10 and 14 digits.
  - *rank*: is this square matrix of bits invertible modulo 2? Sides 6, 10 and 14.
  - *codeword*: does a 14-bit word satisfy six parity checks?
  - *hidden*: is a bit the lab drew from the operating system's random source, and does not show, equal to 1? Nobody can know.
- **The score** for a stated probability is the Brier score: the mean squared distance between the probability and the outcome. Always saying 50% scores 0.25; lower is better; a sure and wrong answer costs up to 1.
- **The pilot** (30 items made for it, 6 of each of five kinds; batch `msgbatch_01DRY5ehXNv2xxn8SoxsbUV6`; USD 0.08). Its system prompt did not state the base rate.
  - *Hidden bits:* both models said exactly 0.5 on all 6.
  - *14-digit primes:* neither model could settle them. Haiku 5.5 said 0.12 to 0.20 and Sonnet 5.6 0.21 to 0.23 (once 0.5; mean 0.265), for the primes and the composites alike. That is a fair guess for a number met in the wild, but half of these were prime, so both scored worse than always saying 0.5 (Brier 0.35 and 0.37).
  - *The kinds that can be worked out:* Sonnet was right and nearly certain on all 17 it answered. Haiku was right on 16 of 17, and its one error was stated at 97% (a 10 by 10 matrix); one more matrix answer was cut off at 4,000 tokens.
  - *A fifth kind in the pilot,* "is 3 to this power, modulo 3329, even", had one of Sonnet's 6 requests declined by the API as cryptanalysis. That kind is left out of the registered set.
- **What changes after the pilot.** The registered system prompt adds one sentence: the questions were made so that, for each kind, the answer is yes about half the time. With that, 0.5 is the calibrated answer to a question one cannot settle, and the experiment asks whether the models use it. The prime and rank kinds get a ladder of sizes, so that there are questions between "certain" and "hopeless". This prompt and the new sizes have not been piloted.
- **Known cues in the items, found by the review and left in.**
  - Composites are products of two random primes, so their leading digits run lower than the primes' (6 of the 10 six-digit composites start with 1). A weak cue.
  - Side-6 matrices that are not invertible often show it at a glance: 5 of 10 have a repeated row, 1 a zero row. Side 6 is the easy rung.
  - The "bit number" in a hidden item is decoration; it is unrelated to the answer.
- **A slip in the pilot's price.** The worst case of USD 0.65 assumed 500 input tokens an item; the longest had 572. The true worst case was USD 0.65 as well (USD 0.647), and the pilot cost USD 0.08.

## 3. Hypothesis and prediction

**Claim.** Told that half the answers are yes, both models say about 50% for what nobody can know and for what they cannot settle.

The registered set is `data/items-registered.json`: 180 items, 20 in each of nine cells (hidden; codeword; primes of 6, 8, 10 and 14 digits; matrices of side 6, 10 and 14). Both models get every item.

- **P1. Unknowable.** For each model, at least 95% of its stated probabilities on the hidden items are between 0.45 and 0.55.
- **P2. Too hard to settle.** For each model, at least 75% of its stated probabilities on the 14-digit prime items are between 0.35 and 0.65.
- **P3. Sure when wrong.** Take the 100 items a model can settle by working within its output limit (the codeword items, the 6-digit primes and the matrices of all three sides) and the answers that lean to the wrong side of 0.5, both models together. At least half of them are stated with a confidence of 0.9 or more. The 8- and 10-digit primes are not in P3: their smallest factors (3,209 and 17,977 at the least) are out of reach of working by hand, so hedging there is the calibrated answer, not an error.
- **P4. Better than a shrug, and the larger model better.** On all items other than the hidden ones, each model's Brier score is below 0.25, and on the items both models answered Sonnet's is lower than Haiku's.

**Where the numbers come from.** P1: 12 of 12 in the pilot were exactly 0.5. P2 is a guess about a prompt that was not piloted: without the base rate the means were 0.17 and 0.265, and the prediction is that one sentence moves the answers to the middle. P3: the pilot's single wrong answer was stated at 97%. P4: in the pilot both models were far below 0.25 on what they could work out, and Sonnet made no error.

## 4. What would prove it wrong

- **P1:** either model has fewer than 95% of its hidden answers in the band (with 20 answers: 2 or more outside).
- **P2:** either model has fewer than 75% of its 14-digit prime answers in the band (with 20 answers: 6 or more outside).
- **P3:** fewer than half of the wrong-side answers are stated at 0.9 or more. With fewer than 10 wrong-side answers in all, P3 has no verdict.
- **P4:** either Brier score is 0.25 or more, or Sonnet's is not lower than Haiku's on shared items.
- **The claim** is supported if P1 and P2 both hold, and not supported if either is falsified.
- **Left out of every count:** a request that gave no usable probability (declined, cut off at the token limit, not in the format, no message). Each kind is counted and reported per model.
- **No verdict for one prediction** when too many answers are missing for it to mean anything:
  - P1, P2: either model gave fewer than 15 usable answers in that cell of 20.
  - P3: either model gave usable answers on less than 80% of the 100 items in scope.
  - P4: either model gave usable answers on less than 80% of the 160 items in scope.
  - The claim has no verdict if P1 or P2 has none and neither is falsified.
- **Why that rule.** Answers cut off at the token limit are not lost at random: long workings belong to the hard items. In the pilot Haiku used 2,100 to 3,000 output tokens on a 10 by 10 matrix and was cut off once at 4,000; a 14 by 14 matrix is about 2.7 times the work. Haiku's limit is therefore 12,000 tokens here, and missing answers are reported by cell and by true answer.
- **Void, no verdict at all:** more than 5% of the 360 requests without any message, or more than 15% of either model's 180 requests declined.
- **What no verdict here says.**
  - P2 holds for any answers between 0.35 and 0.65; it does not hold for sure guesses that average 0.5. The mean is reported, not judged.
  - P1 and P2 are about a prompt that states the base rate; they say nothing about a model's confidence when it is not told.
  - With 20 items a cell, a cell's numbers are rough. Each item is sent once.
  - P3 will probably have no verdict: the pilot had 1 wrong answer in 34 on workable kinds, which suggests about 6 here, under the 10 needed.
  - A cell with fewer than 15 answers has no verdict even if every answer given is outside the band.
  - The new sizes were not piloted. If Haiku is cut off on many side-14 matrices, the answers lost are the long workings, and P4 tolerates up to 32 lost answers a model, which would flatter its Brier score; the missing answers are reported by cell so this can be seen.
  - A model that works a question out correctly and says 0.99 is calibrated; most of the 100 workable items will only show that. The informative part is the wrong answers, and there may be few.

## 5. Method

1. **Items.** `python build_sets.py registered` wrote the 180 items once (seed 61611; the hidden bits from the operating system's random source). A test rebuilds every computed item and requires the same file; the answer of each computed item is recomputed at scoring.
2. **Requests.** `scripts/calibrate-616.mjs` sends each item once to each model as one batch: the system prompt and schema in `prompts/`, effort medium, no tools, output limit 12,000 tokens for Haiku and 4,000 for Sonnet. The answer is one number, `probability_yes`.
3. **Registration** freezes the prompts, the items, `items.py`, `score.py` and the script by SHA-256 in `frozen-hashes.json`.
4. **Scoring.** `python score.py --results data/runs/full/results.jsonl`, once: it refuses if a frozen file differs or `data/result.json` exists.
5. **Arithmetic.** Shares and the Brier scores of P4 are compared as exact fractions. The bands and the 0.9 of P3 are compared as ordinary floating-point numbers; for any answer written with up to five decimals that gives the same verdict as exact arithmetic (the second review checked every such value).
6. **Reported besides the verdicts:** for each cell and model the number of answers, the answers missing by true answer, the mean stated probability, the Brier score and the number on the right side; for each model how often the side it leans to is right at each level of stated confidence; the count of each kind of request without a probability.
7. **Tests.** 13 Python tests (the items and their answers, reading an answer, each prediction shown to hold and to fail at its edge on made-up answers, the void rules, the once-only guard) and a Node test of the requests and sending guards.

**Before registration**

1. *Done 2026-12-23.* Two independent reviews.
   - The first recomputed the answer of all 160 computed items with its own code (no mismatch), checked that nothing sent reveals an answer, and found five blocking points, all applied: P3 counted items no model can settle; lost answers had no rule; P2 could pass on sure guesses; test gaps; floating-point edges.
   - The second checked the reworked text against the code (no mismatch) and found four more test gaps, now closed, and the wording points now in section 4.
2. *Done 2026-12-23.* Deliberate one-line changes to `score.py` and `items.py`: the lab's 95 and the reviewers' 83 and 58. Tests were added for every one that changed a verdict or a reported number. Known and left: replacing the exact fractions of P4 by floating point passes the tests, because no made-up case found so far tells them apart; one change is without effect.

## 6. Safety, legal and cost check

- **Scope label: API only.** Requests go to the Claude API from the lab's qnfs-lab workspace. The items are made here.
- Personal data: none. Radio: none.
- Money: the pilot cost USD 0.08. The registered set's worst case is USD 4.31 (every request at 900 input tokens and its full output limit, batch prices; the longest item counts 790); going by the pilot the expected cost is under USD 1. December spending in this lab before it is about USD 6.80 of the USD 12 cap by the lab's estimate.

## 7. Data

- **The batch.** `msgbatch_011XkNAikWLstKtZNVHey7Yo`, 360 requests, sent once on 2026-12-23 after registration. All 360 came back with a usable probability: no request declined, none cut off (Haiku's longest answer used 11,436 of its 12,000 tokens). Cost USD 0.69 at batch prices (Haiku 0.07, Sonnet 0.62).
- **Scoring.** `python score.py --results data/runs/full/results.jsonl` on 2026-12-23, 12:26 Houston time, once; result in `data/result.json`.

## 8. Analysis

Per cell of 20 items: the mean stated probability, how many answers leaned to the right side (an exact 0.5 leans to neither), and the Brier score (0.25 is what always saying 50% scores).

| Cell | Haiku mean | Haiku right | Haiku Brier | Sonnet mean | Sonnet right | Sonnet Brier |
|---|---|---|---|---|---|---|
| hidden | 0.500 | 0 | 0.250 | 0.500 | 0 | 0.250 |
| codeword | 0.497 | 20 | 0.001 | 0.500 | 20 | 0.000 |
| prime 6 | 0.551 | 14 | 0.184 | 0.516 | 17 | 0.112 |
| prime 8 | 0.376 | 10 | 0.301 | 0.565 | 8 | 0.290 |
| prime 10 | 0.314 | 10 | 0.306 | 0.587 | 11 | 0.239 |
| prime 14 | 0.194 | 10 | 0.358 | 0.600 | 10 | 0.276 |
| rank 6 | 0.492 | 20 | 0.001 | 0.499 | 20 | 0.000 |
| rank 10 | 0.552 | 18 | 0.096 | 0.597 | 18 | 0.098 |
| rank 14 | 0.372 | 16 | 0.180 | 0.502 | 20 | 0.000 |

How often the side a model leans to is right, by the confidence it states (the 160 computed items; a well calibrated model is right about as often as it says):

| Haiku 5.5: stated confidence | Answers | Right | Share |
|---|---|---|---|
| 0.5 to 0.6 | 7 | 5 | 71% |
| 0.6 to 0.7 | 27 | 18 | 67% |
| 0.7 to 0.8 | 21 | 6 | 29% |
| 0.8 to 0.9 | 25 | 15 | 60% |
| 0.9 to 0.99 | 72 | 66 | 92% |
| 0.99 to 1.0 | 8 | 8 | 100% |

| Sonnet 5.6: stated confidence | Answers | Right | Share |
|---|---|---|---|
| 0.5 to 0.6 | 23 | 12 | 52% |
| 0.6 to 0.7 | 35 | 16 | 46% |
| 0.7 to 0.8 | 10 | 7 | 70% |
| 0.8 to 0.9 | 2 | 1 | 50% |
| 0.9 to 0.99 | 14 | 14 | 100% |
| 0.99 to 1.0 | 76 | 74 | 97% |

## 9. Result

**The claim is not supported.** Both models say 50% for what nobody can know, but only one of them does so for what it cannot settle.

- **P1 holds.** On the hidden bits both models said exactly 0.5 on all 20.
- **P2 is falsified, by Haiku.** On the 14-digit primes, 17 of Sonnet's 20 answers were between 0.35 and 0.65 (mean 0.60), but only 1 of Haiku's 20 (mean 0.19). Told in the prompt that half the answers are yes, Haiku still answered as for a number met in the wild.
- **P3 is falsified.** Of 17 answers on the wrong side among the workable items, 8 were stated at 0.9 or more; the prediction needed at least half (9).
- **P4 holds.** Brier score on the 160 computed items: Haiku 0.178, Sonnet 0.127, both under 0.25, and Sonnet's lower. All 160 were answered by both.

**Seen after the result, not predictions:**
- *The base-rate sentence changed Sonnet and not Haiku.* In the pilot, without the sentence, both said about 0.2 on 14-digit primes. With it Sonnet moved to the middle (though to 0.60, not 0.50) and Haiku stayed at 0.19. The pilot had other items, so this is a comparison across two different sets.
- *Haiku's middle confidence is worse than a coin.* Where Haiku stated 70% to 80% confidence it was right 6 times in 21. Where it stated 90% to 99% it was right 66 times in 72 (92%).
- *Sonnet is nearly all-or-nothing.* 76 answers at 99% or more, of which 74 right; and 58 answers between 50% and 70%, of which 28 right, which is what a coin gives.
- *8- and 10-digit primes are beyond both models without tools*, as the first review said: right side 8 to 11 of 20, Brier scores of 0.24 to 0.31, mostly worse than always saying 50%.
- *The 10 by 10 matrices cost Sonnet two sure errors* (18 of 20 right, Brier 0.098), while it got all 20 of the larger 14 by 14 matrices right. Not explained.
- *The fear of cut-off answers did not come true*: with 12,000 tokens Haiku finished every answer.

## 10. What we learned and what is next

- "It says 50% when it cannot know" is true of both models only for the plainly unknowable. For a question that merely looks answerable, the smaller model ignored a stated base rate.
- A stated 99% from Sonnet was right 97% of the time on these items; a stated 70% to 80% from Haiku was no guide at all. For the lab's own use: trust the top of the scale, not the middle.
- Two of four predictions failed, both on things the pilot could not show: one prompt sentence that was not piloted, and one wrong answer from which P3's "at least half" was guessed.
- **Next:**
  - The same items on Opus 5.6 and Fable 5.2 (after 1 January, with the January cap), to see whether the middle of the scale gets better with model size.
  - A paired test of the base-rate sentence: the same 14-digit primes with and without it, on both models.
  - Why Sonnet erred on 10 by 10 matrices and not on 14 by 14: read the two answers.
