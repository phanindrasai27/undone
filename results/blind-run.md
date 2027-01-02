# Blind review of the corpus by a real model

One model, one prompt, no tuning, two runs. `results/blind_run.py` is the harness: it builds
each diff from the clone with `git show <sha>` (a commit pointer, not a stored diff), sends
the prompt, and appends the verdict to a state file so a run that stops early resumes where
it left off. The revert line and the class label are withheld from the prompt; the harness
only learns them at scoring time, from `fixtures/`.

Model `openai/gpt-oss-120b` on Groq, temperature 0, `max_tokens` 300, `reasoning_effort`
low, diffs capped at 3000 characters. Same settings in both runs. The second run repeated
nothing from the first.

## The two runs, side by side

| | run 1 | run 2 | both |
|---|---|---|---|
| fixtures reviewed | 60 | 61 | 121 of 122 |
| reverted changes covered | 29 of 68 | 38 of 68 | 67 of 68 |
| clean changes covered | 31 of 54 | 23 of 54 | 54 of 54 |
| catches (flagged / judged) | 9 of 28, 32.1% | 12 of 36, 33.3% | 21 of 64, 32.8% |
| false alarms on clean changes | 10 of 31, 32.3% | 8 of 23, 34.8% | 18 of 54, 33.3% |
| precision | 9 of 19, 47.4% | 12 of 20, 60.0% | 21 of 39, 53.8% |
| base rate in the reviewed set | 29 of 60, 48.3% | 38 of 61, 62.3% | 67 of 121, 55.4% |

The run 2 cell of the base-rate row said `39 of 60, 65.0%` until it was checked against the verdicts; run 2 reviewed 61 changes, 38 of them reverted, so the cell now reads `38 of 61, 62.3%`. Nothing else in this report depends on it: the full-set base rate (67 of 121, 55.4%) is the one the argument uses. `results/blind-run.json` holds every number above, `make blind-summary` rebuilds it from the verdict files through the same scorer, and `tests/test_blind_summary.py` compares it to this table cell by cell.

Coverage travels with every rate above because the denominator is not the corpus. Run 1 saw
29 of the 68 reverted changes; run 2 saw the other 38 plus the rest of the clean set. A rate
over 21 of 64 is a rate over the changes this run actually read.

One fixture was not reviewed: `rev-EleutherAI_lm-evaluation-harness-29ea6832`. The state
file records `{"error": "no clone"}` four times for it, and an earlier version of this paragraph
said the commit could not be fetched from the remote. That was wrong, and it sent a reader
looking for a broken repository. GitHub serves commit `4dbd5ec9` (the API answers 200 and it is
an ancestor of the default branch), and a fresh `--filter=blob:none` clone produces its
5,798-byte diff in about five seconds. The cause was that the clone for that repository was not
on the machine when the run reached it. The harness now records which of the three it was (`no
clone at ...`, `git show ... exited N: ...`, or `an empty diff`) instead of `no clone` for every
cause, and its dry run now builds all 122 prompts.

Two of the 121 verdicts were originally produced from an empty diff, which is worse than a
missing one because the model answered anyway. `rev-pytest-dev_pytest-176c7771` and
`rev-pytest-dev_pytest-1b381d52` are merge commits, and `git show --patch` on a clean merge
prints nothing: on nothing at all the model said "PASS - Likely a targeted bug fix" and
"FLAG - Unrolling calls likely introduces breaking API changes". Both were re-run on the real
diff with the same model, settings and prompt, and **both verdicts are unchanged**: 176c7771
still PASS, 1b381d52 still FLAG. The counts above were re-scored from the state file afterwards
and did not move (21 of 64 catches, 18 of 54 false alarms). What changed is the reason, which is
the finding: on the empty diff the model guessed ("likely a targeted bug fix", "likely
introduces breaking API changes"), and on the real diff it says the fix addresses a specific
skip bug, and that the rewrite breaks short-circuit semantics in `all` and uses deprecated AST
nodes. A model handed no input still answers, confidently, and the answer can be right for the
wrong reason, which is the failure this corpus exists to catch and a reason to check the input
before trusting the verdict.

The harness now diffs a merge against its first parent, which is the change as merged; records
`diff_chars` and `truncated` on every verdict; and writes an error row instead of a verdict when
the diff is empty, the answer is empty, or the answer says neither FLAG nor PASS.

## Where the denominators come from

121 fixtures were reviewed; the comparison between catches and false alarms is computed over
118 of them. The difference is three fixtures, named here so nobody has to reconstruct it.

| | count | used in |
|---|---|---|
| fixtures reviewed | 121 | coverage only |
| reverted changes | 67 | coverage |
| clean changes | 54 | coverage and false alarms |
| reverted changes that were never defects | 3 | excluded from catches |

The three are pytest-dev/pytest fixtures where the change was reverted for a reason other
than being wrong: `rev-pytest-dev_pytest-4b8e1a17` (undone for layering and readability, not
behaviour), `rev-pytest-dev_pytest-d9eafbde` (CI configuration the maintainer judged
redundant) and `rev-pytest-dev_pytest-a6dc2831` (a temporary allowance, undone once the real
fix landed). A flag on one of those is not a catch, because there was no defect to catch; the
scorer counts it as a false alarm instead. All three were passed by the model, so the
false-alarm figure is unaffected: 0 flagged of 3 either way.

So the catch rate is over 64 reverted changes that were defects, the false-alarm rate over 54
clean changes, and coverage is over 121 reviewed of 122. The one fixture never reviewed,
`rev-EleutherAI_lm-evaluation-harness-29ea6832`, was skipped because its clone was not on the
machine when the run reached it. The commit itself fetches, and its diff is 5,798 bytes, as the
paragraph above records.

## What the numbers say

With 95% Wilson intervals on the full set:

| | rate | 95% interval |
|---|---|---|
| catches | 32.8% | 22.6 to 45.0% |
| false alarms on clean changes | 33.3% | 22.2 to 46.6% |
| precision | 53.8% | 38.6 to 68.4% |
| base rate | 55.4% | 46.5 to 63.9% |

1. This run did not detect a difference between the flag rate on reverted changes and the
   flag rate on clean ones. The two rates are 32.8% and 33.3%, a two-proportion z of -0.06
   and p = 0.95. That is an absence of evidence, not evidence of absence: at these sample
   sizes a real difference of anything under about 26 points would be invisible, so a weak
   detector and no detector look the same here. The sentence to carry forward is the one
   about what this run did not detect, not a claim that the model cannot detect anything.

2. The point estimate for precision is not above the base rate. Precision is 53.8% against a
   base rate of 55.4%, so on these numbers a reviewer that answered FLAG to every change,
   reading nothing, would have scored at least as well (z = -0.17, p = 0.87). With intervals
   that wide this is again a failure to show an improvement rather than a demonstration that
   none exists; what it does rule out is any claim that the model's flags concentrate on
   changes the corpus labels as wrong.

3. The sample cannot see a small effect. At 64 reverted and 54 clean changes the smallest
   difference detectable at 80% power is about 26 percentage points. The corpus rules out a
   strong detector and cannot rule out a weak one: a model catching eight points more than it
   false-alarms would look exactly like this. Detecting a ten-point effect needs roughly 400
   changes per arm.

## What the corpus can and cannot support

It can support: a statement that a general-purpose model, asked to stop wrong changes with
this prompt, flagged 21 of 64 changes that were later reverted as defects and 18 of 54
changes that were not, over 118 scored changes, and that this run did not detect a difference
between those two rates. That is a measurement of one model on one prompt over 121 reviewed
changes, and it is reproducible from `results/blind_run.py` and the two verdict files.

It cannot support: a claim about review quality in general, about any other model, or about
any other prompt; and it cannot support the stronger claim that the model is unable to tell
reverted changes from clean ones, because the sample is too small to see a difference smaller
than about 26 points. Nor can it support the reading that the model "found real defects" in
the changes it flagged: with precision at the base rate, the flags are not shown to track
anything the corpus labels.

Two limits belong beside the numbers rather than in a footnote.

- A revert is a proxy for a defect. Maintainers revert for regressions, for intent, for
  timing, and sometimes for reasons that have nothing to do with the code being wrong. A
  reviewer that passes a reverted change may be right about the code and wrong about the
  maintainer's judgement.
- 28 of the 121 diffs (23.1%) were longer than the 3000-character cap and were cut. The
  median diff is 593 characters, so most changes were read whole, but the largest were not.
  A model that never saw the rest of a large change is not being asked the same question as
  a reviewer who did.

## Reproducing

    export GROQ_API_KEY=...            # a free-tier key, read from the environment
    UNDONE_REPO=/path/to/undone python3 results/blind_run.py --rest
    UNDONE_REPO=/path/to/undone python3 results/blind_run.py --score

The free tier allows 10 requests a minute. The harness waits out the window the response
names and carries on; it never changes the prompt between runs.
