# Pre-registration: stated reasons and verified causes, 60 cases

Written before any case was labelled and before any case's diff was read for labelling. The
point of this file is that the sample cannot be shaped by what the labels turn out to say. Any
change to it after this point is recorded in the deviations section at the bottom, with a date
and a reason, rather than edited in place.

## Question

When a project reverts a merged change and says why, how often is the stated reason an accurate
description of what was wrong? And of the cases where it is, what could have caught the change
before merge: the project's own suite, a downstream project's suite, a static check, or nothing
because the change was never a defect.

## The frame, fixed before the draw

The frame is `sampling/screened.jsonl`, the 723 reverted changes found in eleven repositories
and screened on 2026-12-20 under the rules in `paper/SOPs.md`:

| rule | cases | meaning |
|---|---|---|
| eligible | 181 | a source change, a stated reason beyond the mechanical line, not a bot |
| X4 | 312 | the reverted change touched no source file |
| X5 | 230 | the revert gives no reason beyond `This reverts commit ...` |
| X6 | 0 | the revert is a bot's |

The 181 eligible cases are the frame. They come from `spring-projects/spring-boot` (50),
`rails/rails` (42), `Homebrew/brew` (20), `django/django` (15), `pytest-dev/pytest` (13),
`prometheus/prometheus` (11), `vuejs/core` (8), `clap-rs/clap` (8), `tokio-rs/tokio` (6),
`fastlane/fastlane` (5) and `cli/cli` (3), in Ruby (67), Java (50), Python (28), Go (14), Rust
(14) and TypeScript (8).

Two cases share a reverted commit with another case. Before the draw, the case with the earlier
`revert_date` is kept and the other dropped, so the frame is 179 distinct changes.

## The draw

60 cases from the 179, drawn with

    random.Random(20261222).sample(sorted(cases, key=lambda c: c["case"]), 60)

The remainder of the same permutation is the replacement list, used in order. A drawn case that
hits a post-draw exclusion is replaced by the next case on that list, so the sample stays at 60
and no replacement is chosen by hand.

## Post-draw exclusions, in this order

Applied blind to anything the labels will say, and reported case by case in the paper:

1. the reverted commit or the revert commit cannot be fetched from the remote;
2. the reverted change touches no source file in the clone, which contradicts the screening;
3. the revert body does not name the commit it reverts;
4. the case duplicates another drawn case by reverted commit.

## The overlap, and what it measures

12 of the 60 (20%) are drawn with `random.Random(20261223)` from the cases that sit early
enough in the queue to be repeated at least fifteen screens later, and each appears a second
time exactly fifteen positions after its first, so the repeat is not obviously the same case. This study has **one labeller**, so the statistic is **intra-rater stability**, not
inter-rater agreement: the same person answering the same case twice, separated by other work.
It measures whether the scheme is stable, not whether it is right. The paper says so where it
reports the number, and the absence of a second labeller is listed as a limitation.

**Threshold, fixed now:** Cohen's kappa on the primary field must be at least 0.6. If it is
below that, the paper reports the field as unstable, keeps the numbers with that caveat, and the
disagreements are re-read against the full packet and reported as an adjudication count.

## What a labeller sees, and answers

One case per screen: the repository, the change's subject and date, the revert's subject and
body, the change's diff, and any pull request or issue text the record carries. Nothing about
the corpus, the tier, the catchable label, or what any check says.

Two questions, each one tap, plus an optional note:

| field | answers |
|---|---|
| `reason_accuracy` | `accurate` / `partly` / `not_a_defect` / `cannot_tell` |
| `catchable_by` | `project_suite` / `downstream_suite` / `static_check` / `none_not_a_defect` / `cannot_tell` |

A case that cannot be decided from what is on the screen is skipped with a reason, and the skip
is analysed as its own category rather than dropped.

## Order, and the one rule that matters

The queue is the draw order, with the repeats inserted by the rule above. It is not ordered by
any prediction of the answer, and no model sees a case before the labeller does. No model writes
a label. A model-written label would make the corpus measure the model, which is the one thing
this dataset exists to avoid.

## Analysis, fixed in advance

- Primary outcome: the share of cases where the stated reason is not accurate (`partly` plus
  `not_a_defect`), with a 95% Wilson interval.
- Secondary: the distribution of `catchable_by`, and the cross-tabulation of the two fields.
- Skips and `cannot_tell` are reported as their own categories, and the primary outcome is also
  reported with them counted both ways, so a reader can see what the choice does.
- No optional stopping: exactly 60 cases, one pass.

## Sessions

72 screens: 60 cases plus 12 repeats. Eight sessions of nine screens, about fifty minutes each,
in the order the queue gives them. The interface saves after every answer, so a session can end
at any screen and the next one resumes there.

## Deviations

- **2026-12-22, before any label existed.** The overlap draw is restricted to cases in the first
  45 of the queue, because a repeat has to sit at least fifteen screens after its first
  appearance and a case near the end has no room. The first version of the draw placed three
  repeats four to eleven screens later instead; no labels existed, so the rule was fixed rather
  than the placement excused.
- **2026-12-25, before any label existed.** The counting frame was rebuilt from the documented
  command over the pinned clones, and `sampling/screened.jsonl` now holds 744 rows rather than the
  723 the frame above was written with: the earlier list lacked 22 in-window reverts the command
  finds and carried one, rails `8ceb72f0`, whose dates fall in 2019, outside the window. No share
  moved by more than 1.5 points; the largest was 0.8, on the share of source-touching reverts that
  state a reason. The registered frame is left as it was written; the audit it was registered for
  has not been run.
- **2026-12-25, the repository count.** The frame above says eleven repositories. It has held twelve
  since `0283931` on 20 December, the commit that widened the frame from the nine repositories in
  `1177e21` to the twelve in the file today; that commit's message says eleven and its file holds
  twelve, and no version of `sampling/candidates.jsonl` has ever held eleven. Why the count is
  what it is is not recorded anywhere in the tree, so this entry states the difference and does not
  explain it.
