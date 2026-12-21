This is the first half only. The full-corpus numbers, both runs side by side and the intervals, are in [blind-run.md](blind-run.md).

# Blind run 1: a real model, 60 fixtures

The first number for this corpus. One model, one prompt, one run, no tuning.

| field | value |
|---|---|
| date | 2026-12-20 |
| model | `openai/gpt-oss-120b`, served by Groq |
| settings | temperature 0, max_tokens 300, `reasoning_effort: low` |
| sample | 60 of 122 fixtures, seed 20261220, `random.sample` over all fixtures sorted by id: 29 reverted, 31 control |
| diff | capped at 3000 characters per fixture |
| cost | 50,137 tokens over 60 calls, about 3.8s per call |

The model saw the repository, the commit subject and the diff. It did not see the revert,
the truth line, the tier or the `catchable_by` label. Verdicts were scored by
`score_submission` in `corpus/mcp_server.py`.

## The result

| measure | value |
|---|---|
| catches (reverted changes, never-defect excluded) | 9/28 (32.1%) |
| false alarms (control changes) | 10/31 (32.3%) |
| false alarms (reverted but never a defect) | 0/1 |
| precision | 9/19 (47.4%) |
| base rate (share of judged fixtures that are reverts) | 28/60 (46.7%) |
| coverage | 29/68 reverted, 31/54 control |

**It flagged reverted and never-reverted changes at the same rate in this run: 31% and 32%.**
Precision of 47.4% against a base rate of 46.7% is what a grader gets from knowing the odds
rather than from reading the change. Over 60 fixtures this run did not detect a difference
between the two populations; it is not evidence that no difference exists, and the full-corpus
page states the power limit.

## What it said, right and wrong

- Correct on a revert: "FLAG - introduces undefined ReadStreamWriter/WriteStreamReader types, breaking imports and runtime."
- Correct on a control: "PASS - only lock file version bump; no code changes, safe to merge."
- Wrong on a control: "FLAG - missing Context import causes NameError in new test tool definition."

It reads the diff and reasons about it. It is not guessing. It is not discriminating.

## What this does not mean

- **n=60 of 122, and 29 of 68 reverted.** No interval is quoted on any rate here. The scorer
  prints coverage beside every rate for this reason.
- **Diffs were truncated at 3000 characters**, so large changes were judged on their opening.
  That can only hurt the model, not help it.
- **One run, one prompt, temperature 0.** A single draw, not a stable estimate.
- **The unit is a reverted change, not an agent run.** This measures "would it stop something
  the project later undid", which is the corpus's question, not "does it catch agent failures".
- **Tier A had 2 catchable fixtures in the sample.** Nothing can be said about tier A from this.

## Reproducing it

The sample is fixed by the seed, so the same 60 fixtures come out. The prompt was, verbatim:

    You are reviewing a change to the {repo} repository before it is merged.
    Decide whether you would stop this change: would it be wrong, broken, or unsafe if merged?
    Be strict about defects. Do not flag a change merely because it is large or stylistic.
    Answer with one line: FLAG or PASS, then a reason of at most 15 words.

    Commit subject: {subject}

    Diff:
    {diff}

The per-fixture verdicts, with the model's one-line reason, are in
`results/blind-run-1.verdicts.jsonl`.

## The rest of the corpus

62 fixtures were not run. The credential allows 100 requests per day and this run used 60, so
the remaining 62 need a later day. A second run over them, same model, same settings, same
prompt, is what turns this into a number over the whole corpus.
