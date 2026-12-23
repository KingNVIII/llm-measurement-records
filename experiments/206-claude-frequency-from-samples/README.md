# Experiment 206: can a Claude model estimate a tone's frequency from printed samples?

- **Status:** done
- **Area:** signals-frequency
- **Tier:** software (uses the Claude API credit)

**Registered on 2026-12-23, 10:33 Houston time (2026-12-23 16:33 UTC), by the commit that carries this sentence, tagged `206-registered`.** Sections 1 to 6 are frozen from that commit on; anything later goes into dated notes in section 7. Written on 2026-12-23 after one pilot on tones made for the pilot only. No registered tone had been sent to a model, and no fit or answer for a registered tone had been looked at, when this was written.

## 1. Question

Given the samples of one noisy sine wave as printed decimal numbers and the sampling rate, how close does a language model's frequency estimate, made without tools, come to the statistical limit and to a least-squares fit on the same numbers? Is a small model (Claude Haiku 5.5) worse at it than a mid-sized one (Claude Sonnet 5.6), and how?

## 2. Background

- **Source of the idea.** Candidate B3 of the lab's catalog research ([report](/research/qnfs-experiment-catalog-expansion/)). It guessed a model would be at least five times worse than the limit.
- **The limit.** For one real sine wave of unknown amplitude, frequency and phase in white Gaussian noise, no unbiased estimator has a frequency variance below, approximately and for frequencies away from 0 and $f_s/2$, $12 / (\eta\, N (N^2-1))$ in (radians per sample)$^2$, with $\eta = A^2/(2\sigma^2)$ the signal-to-noise ratio and $N$ the number of samples; times $(f_s/2\pi)^2$ for hertz$^2$. Read in M. Fowler's lecture notes on the examples of chapter 3 of Kay's *Fundamentals of Statistical Signal Processing: Estimation Theory* ([notes](https://ws2.binghamton.edu/fowler/fowler%20personal%20page/EE522_files/EECE%20522%20Notes_08%20Ch_3%20CRLB%20Examples%20in%20Book_revised.pdf), page 12: "Freq. Accuracy: Decreases as 1/N3, Decreases as as 1/SNR", and "To convert to Hz2 multiply by (Fs /2π)2"; secondary). The formula on that page is typeset as an image and was pieced together from its extracted parts; the book itself was not read. An [NPTEL lecture](https://archive.nptel.ac.in/content/storage2/courses/117103018/module2/lec4/1.html) gives the same definition of $\eta$ and the $1/N^3$ behaviour (secondary).
- **The lab's check of the limit.** `signals.py` fits a sine wave by least squares, which is the maximum-likelihood estimate in this noise. On 300 made-up tones at each size its error was 0.313, 0.108 and 0.038 Hz at 32, 64 and 128 samples and 20 dB; the formula gives 0.305, 0.108 and 0.038 Hz. At 0 dB the bound is ten times larger: 3.05, 1.08 and 0.38 Hz.
- **A model has no fitting routine.** It sees about 30 to 130 numbers with four decimals and must reason its way to a frequency: count zero crossings, compare neighbouring samples, or carry out a fit by hand.
- **The pilot's result (2026-12-23, batch `msgbatch_01Hr7GJ6mGwutz43i9YQ1qNC`, 32 requests, USD 0.07).** Pilot items only; nothing here is a registered result.
  - *Sonnet 5.6* answered all 16. On the nine tones at 20 dB its errors were of the size of the bound: at 128 samples +0.009, +0.004 and -0.031 Hz against a bound of 0.038 Hz and least-squares errors of -0.045, +0.018 and -0.010 Hz. At 0 dB it stayed within 2 Hz, like the fit. It used 450 to 1,400 output tokens an answer on the tones.
  - *Haiku 5.5* was within 1 Hz on six of the eight 20 dB tones it answered (seven of all eleven tones it answered), but was off by 21 Hz once and by about 200 Hz twice (one at 0 dB), and one answer was cut off at the 6,000-token limit.
  - *The folding questions* were all answered exactly by both models: too easy to measure anything.
  - *What it means for the design.* The research note's guess that a model would be at least five times worse than the bound looks wrong for Sonnet 5.6. The registered set should measure how close to the bound each model gets and how often it is grossly wrong, on tones only.
- **Lessons applied.** From [406](/experiments/406-claude-small-circuit-probabilities/): give the small model a large output limit and count cut-off answers as wrong, said before the run. From record 710 of the space lab: drop tasks the pilot shows to be at ceiling.

## 3. Hypothesis and prediction

**Claim.** Claude Sonnet 5.6 estimates a tone's frequency from printed samples at close to the statistical limit, and Claude Haiku 5.5 misses far more tones than it does.

The registered set is 180 tones: 30 in each of six cells (32, 64 or 128 samples; 20 dB or 0 dB), sampled at 1,000 per second, frequencies between 60 and 440 Hz. Each model answers each tone once. An answer is a **miss** if it is more than one transform bin ($f_s/N$: 31.25, 15.625 or 7.8125 Hz) from the true frequency, or if there is no usable answer. "Bound" below means the limit of section 2 for the tone's cell.

- **P1. Sonnet 5.6 is near the limit at 20 dB.** In each of the three 20 dB cells it misses at most 2 of 30 tones, and its median absolute error is at most 2 bounds.
- **P2. Haiku 5.5 misses more tones than Sonnet 5.6.** Over all 180 tones, among the tones exactly one of the two models misses, Haiku's misses outnumber Sonnet's with a one-sided exact sign test giving $p < 0.01$.
- **P3. Haiku 5.5 is not near the limit even at 20 dB.** In the 64-sample and the 128-sample cell at 20 dB its median absolute error is above 2 bounds.
- **P4. Sonnet's error shrinks with more samples.** At 20 dB its median absolute error in hertz at 32 samples is at least 4 times that at 128 samples (the bound shrinks 8 times).
- **P5. At 0 dB Sonnet lands where the fit lands.** On at least 68 of the 90 tones at 0 dB, Sonnet's answer is within 2 bounds of the least-squares fit's answer for the same numbers.

**Where the predictions come from.** The pilot only: three tones a cell in four cells. Sonnet's errors there were 0.22 to 0.34 Hz at 32 samples, 0.004 to 0.23 Hz at 64 and 0.004 to 0.03 Hz at 128, with no miss in 12 tones; its answers at 0 dB were within 0.61 Hz of the fit's (bound 1.08 Hz). Haiku missed 4 of 12 (one of them a cut-off answer), and its other errors at 64 and 128 samples at 20 dB were 0.17 to 0.80 Hz: 1.6 bounds once, 5 to 8 bounds otherwise. The cell of 32 samples at 0 dB was not in the pilot; there even the fit may miss a tone, and P5 may fail for that reason. Three tones a cell is thin, so every one of these can fail.

## 4. What would prove it wrong

- **P1:** in any 20 dB cell Sonnet misses 3 or more tones, or its median absolute error is above 2 bounds.
- **P2:** $p \ge 0.01$.
- **P3:** in the 64-sample or the 128-sample cell at 20 dB Haiku's median absolute error is 2 bounds or less.
- **P4:** the ratio is below 4, or Sonnet has no median at 32 samples (half its answers there missing).
- **P5:** fewer than 68 of the 90.
- **The claim** is supported if P1 and P2 both hold, and not supported otherwise.
- **How answers count.** A missing answer (cut off at the output limit, not in the format, not a frequency, refused) is a miss and counts as infinitely far off in a median. Nothing is asked again.
- **Void, not falsified:** more than 5% of the 360 requests come back without any message (errored, expired, cancelled, or absent from the results); or the scoring code or the tones differ from the frozen ones.
- **What no verdict here says.** Anything about other signals (two tones, drift, coloured noise), other number formats or lengths, or the models with tools. A median near the bound is not a claim that the model is an efficient estimator: 30 tones a cell fix a median to within some tens of percent, and the least-squares fit's own median absolute error is about 0.67 bounds, so "at most 2 bounds" admits an estimator about three times worse than the fit. The bound is the limit for unbiased estimators; at 0 dB and 32 samples no method attains it.

## 5. Method

1. **Tones.** `build_sets.py registered` wrote `data/items-registered.json` once from NumPy's default generator with seed 20601 (the pilot used 20600; a test checks that no tone is shared). Amplitude 1, random phase, white Gaussian noise; frequencies drawn uniformly between 60 and 440 Hz, redrawn if within 0.15 of a bin of a bin centre; samples printed with four decimals. The file holds each tone's true frequency; the requests do not (tested).
2. **Requests.** `scripts/frequency-206.mjs --send full`: one batch of 360 requests through the Claude API's batch service. System prompt `prompts/system.txt`; the user message is the tone's text and the question; the answer format is one number, `frequency_hz` (`prompts/schema.json`). No tools, effort "medium", thinking left at the API's default (the models reason in hidden thinking, which counts against the output limit), output limit 10,000 tokens for Haiku 5.5 and 4,000 for Sonnet 5.6 (the pilot's largest answers: 6,000, cut off, and 1,375).
3. **Frozen at registration** by SHA-256 in `frozen-hashes.json`: the four prompt files, the tones, `signals.py`, `score.py` and the sending script. Sending refuses if one differs; scoring refuses if `signals.py`, `score.py` or the tones differ, which are the files that decide a score.
4. **Scoring.** `python score.py --results data/runs/full/results.jsonl`, once; it refuses if `data/result.json` exists. For every tone it also computes the least-squares fit of `signals.py` on the printed numbers.
5. **Tests.** `test_signals.py` (15) and `test_score.py` (13) on made-up tones and made-up answers: the fit is exact on clean tones and at the bound in noise; each prediction is shown to hold and to fail, with its boundary; missing answers, the void rule, repeated or foreign requests and the frozen check are exercised. `scripts/frequency-206.test.mjs` checks the requests of both sets, the price and the four sending guards without sending.
6. **Reported besides the verdicts:** per cell and model, misses, missing answers, median absolute error and the root-mean-square error of the answers that are not misses, in bounds; the same for the fit; output tokens and cost; the model ids the API reports.

**Before registration**

1. *Done, 2026-12-23.* An independent review of this text and the code by a separate agent that saw no registered answer. It found the text and `score.py` in agreement and the statistics right. Fixed because of it: one wrong sentence about the pilot in section 2 (Haiku within 1 Hz on six of eight, not seven of nine), wording in sections 2 to 5, a guard against an oversized number in an answer, and tests it asked for. One of those new tests then found a real fault: `score.py` could not have written its result file. Fixed before registration.
2. *Done, 2026-12-23.* Deliberate one-line changes to `score.py` and `signals.py`. The reviewer made 77: 60 were caught, 6 of the 17 others change a verdict or a stated rule and are caught by tests added since, and 11 are left (comparisons at an exact boundary that floating-point values cannot hit, three figures that are only reported, and two harmless changes to how tones are drawn and the fit is started). The author's own 41, the reviewer's 6 among them, are all caught.
3. *Done, 2026-12-23.* The founder was given the price (about USD 0.85 expected, at most USD 4.50; the dry run's worst case is USD 4.33) and chose "Haiku + Sonnet, 180 tones", to be sent once the record has passed an independent review.

## 6. Safety, legal and cost check

- **Scope label: API only.** Requests go to the Claude API from the lab's qnfs-lab workspace; nothing else is contacted. The tones are random numbers made here.
- Personal data: none. Radio: none.
- Money: the pilot cost USD 0.07. The registered batch: about USD 0.85 expected from the pilot's token use, worst case USD 4.33 if every request used its whole output limit, inside the workspace's December cap of USD 12.
- Licences: Python, NumPy and the Anthropic SDK are already in the lab's environment. The two lecture notes were read, not copied.

## 7. Data

**Dated note, 2026-12-23, 10:40 Houston time: the registered batch and the one scoring run.**

- **Sent** once, 2026-12-23: batch `msgbatch_0191haeCz3C5hjFoaQGQydha`, 360 requests. All 360 came back with a message; the API reported the model ids `claude-haiku-5-5` and `claude-sonnet-5-6`.
- **Usable answers:** Sonnet 5.6 180 of 180; Haiku 5.5 179 of 180 (one answer cut off at the 10,000-token limit, counted as a miss as registered).
- **Tokens and cost:** mean output 2,168 tokens an answer for Haiku and 1,029 for Sonnet; USD 1.18 at batch prices (Haiku 0.11, Sonnet 1.07), against USD 0.85 expected and USD 4.33 at worst.
- **Scored** once with the frozen `score.py`; `data/result.json` is its output, unedited. Raw results are in `data/runs/full/`.
- **Went wrong:** nothing in sending or scoring.
- **Seen before scoring:** the token counts and stop reasons above, and nothing of the answers.

## 8. Analysis

Per cell of 30 tones: misses (more than one bin off, or no answer) and the median absolute error in bounds.

| Cell | Bound (Hz) | Fit: median | Sonnet 5.6: misses | Sonnet 5.6: median | Haiku 5.5: misses | Haiku 5.5: median |
|---|---|---|---|---|---|---|
| 32 samples, 20 dB | 0.305 | 0.62 | 0 | 1.34 | 2 | 3.6 |
| 64 samples, 20 dB | 0.108 | 0.61 | 0 | 1.66 | 9 | 9.2 |
| 128 samples, 20 dB | 0.038 | 0.81 | 0 | 2.11 | 5 | 23.1 |
| 32 samples, 0 dB | 3.047 | 0.56 | 1 | 1.28 | 14 | 6.9 |
| 64 samples, 0 dB | 1.077 | 0.90 | 0 | 0.96 | 17 | 18.3 |
| 128 samples, 0 dB | 0.381 | 0.48 | 1 | 1.64 | 17 | 141.6 |

- **P1.** Sonnet missed no tone at 20 dB. Its median error was 1.34 and 1.66 bounds at 32 and 64 samples and 2.11 bounds at 128 samples, over the limit of 2.
- **P2.** Haiku missed 64 of 180 tones, Sonnet 2. Tones only Haiku missed: 63; only Sonnet: 1; $p = 4\times10^{-18}$.
- **P3.** Haiku's median error was 9.2 bounds at 64 samples and 23.1 at 128 (20 dB).
- **P4.** Sonnet's median error was 0.409 Hz at 32 samples and 0.081 Hz at 128: a ratio of 5.1, where the bound shrinks 8 times.
- **P5.** At 0 dB Sonnet's answer was within 2 bounds of the fit's on 69 of 90 tones (27, 23 and 19 by cell): one above the limit of 68.
- **Sonnet against the fit.** The fit's median error was 0.5 to 0.9 bounds. Sonnet's was about twice that in five cells and equal to it in one (64 samples at 0 dB). Its root-mean-square error among the answers that were not misses was 2.4, 3.9 and 9.5 bounds at 20 dB: a few answers per cell were well off without being a whole bin off, more so with longer records.
- **Haiku.** More samples did not help it: at 0 dB it missed 14, 17 and 17 of 30, and at 128 samples and 0 dB more than half its answers were over a bin away.

## 9. Result

| Prediction | Result | Verdict |
|---|---|---|
| P1: Sonnet at 20 dB, at most 2 misses and a median of at most 2 bounds in each cell | 0 misses; medians 1.34, 1.66, 2.11 | **falsified** |
| P2: Haiku misses more tones than Sonnet, $p < 0.01$ | 63 against 1 | **holds** |
| P3: Haiku's median above 2 bounds at 64 and 128 samples, 20 dB | 9.2 and 23.1 | **holds** |
| P4: Sonnet's median error at 32 samples at least 4 times that at 128 | 5.1 times | **holds** |
| P5: Sonnet within 2 bounds of the fit on at least 68 of 90 tones at 0 dB | 69 | **holds** |

- **The claim is not supported,** because P1 failed, by 0.11 bounds in one cell. Its second half stands plainly: the small model missed a third of the tones and the mid-sized one about 1 in 100.
- **What P1's failure means.** "Close to the statistical limit" was too strong. Without tools Sonnet 5.6 never lost the tone at 20 dB, and its typical error was 1.3 to 2.1 bounds, about twice the least-squares fit's. It does not keep pace with the bound as the record grows: from 32 to 128 samples the bound falls 8 times and Sonnet's error 5 times.
- **P5 held by one tone.** It should be read with P1: Sonnet lands near the fit most of the time, not reliably.
- **The pilot misled in one direction.** Its three tones at 128 samples all came out inside one bound. Thirty show a median of 2.1.
- **The research card was wrong** in the other direction: it guessed "at least five times the bound" for a model; Sonnet 5.6 is at about two.

## 10. What we learned and what is next

- **Learned.** A mid-sized language model, given 32 to 128 printed samples and no tools, estimates a tone's frequency to within about two Cramér-Rao bounds, roughly twice the error of the optimal fit, and almost never grossly wrong, at 20 dB and at 0 dB alike. A small model given the same text is grossly wrong on a third of tones, and longer records make it worse, not better.
- **Learned about method.** A threshold set from three pilot tones a cell failed by a hair. The review had pointed out that "2 bounds" already allowed three times the fit's error; the data sat right at that edge. A pilot of 10 tones in the hardest cell would have cost a few cents more and placed the threshold properly.
- **Limits.** One run per tone, two models, one signal family, four-decimal samples, "medium" effort with hidden thinking. Medians of 30 carry an uncertainty of some tens of percent, so "2.11 against 2" is a miss of the registered line, not evidence of a real difference between 64 and 128 samples.
- **Next.** The founder has chosen a second registered run of the same design on Opus 5.6 and Fable 5.2 (new tones, after 1 January when the monthly cap resets), to see whether a larger model closes the factor of two. Its thresholds will come from this record's 180 tones.
