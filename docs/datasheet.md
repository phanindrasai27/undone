# Datasheet: undone

The questions a reviewer asks before trusting a dataset, answered in the order they ask them.
Every number here is one a command in this repository prints; where the record is incomplete,
this page says so instead of filling the gap.

## What the unit is

One **reverted change**: a commit that passed review, passed CI, landed on a project's default
branch, and was later undone by a commit whose body names it. The verdict comes from git, not
from an opinion about what bad code looks like. A fixture is that pair plus the labels a person
wrote from the record.

| | count | where |
|---|---|---|
| reverted changes | 68 | `fixtures/reverts.jsonl` |
| control changes (no revert names them) | 54 | `fixtures/clean.jsonl` |
| repositories | 11 | `corpus/clones.json` |
| reverted changes with a stated reason (tier A) | 8 | `fixtures/reverts.jsonl` |

`python3 corpus/verify.py`, run against the clones, prints one line per class with every row
verified: `<n>/<n> revert fixtures verified` and `<n>/<n> clean fixtures verified`, where n is the
number of rows in that file. The reverted changes span 2017-03-31 to 2026-12-13; the
controls span 2013-06-09 to 2025-05-31.

## How the 68 were found, and where that record stops

`corpus/build.py` is the harness. It walks a clone's history for commit bodies containing
`This reverts commit <sha>`, resolves each target, and emits a candidate with the git-derived
fields filled and the labels empty. Over the 11 pinned repositories today it finds:

| step | count |
|---|---|
| candidate reverts | 133 |
| candidates touching at least one source file, by the harness's own rule | 90 |
| shipped as fixtures | 68 |
| source-touching candidates not shipped | 31 |

The 68 are a **curated subset, not an enumeration**, and the reason each of the 31 was left out
is not recorded per case. What the exclusions look like, from reading them: repeated
revert-and-re-apply cycles of a single change (four candidates name one commit in
lm-evaluation-harness), reverts whose own body is "changes made to `<sha>`" or a later
re-application, and reverts of merge commits. Naming the rule for each excluded candidate is
the largest documentation gap in the corpus, and the first thing a later version should fix.

What is enforced, on every push, is narrower and checkable: each shipped revert exists in its
clone, its body names the target it reverts, the target exists, the pair is reachable from the
pinned head, no two fixtures are the same change, and a control has no revert naming it
anywhere in the clone's history. `corpus/verify.py` is the code that enforces it.

What counts as source is one rule, in `corpus/source_rule.py`, imported by the builder, the
scorers and the mining harness: code files by extension, minus test files, with configuration and
documentation excluded. A CI workflow, a lockfile and `pyproject.toml` are declarations and
instructions, not program source, so a revert that only edits them touched no source file. Nine
of the 68 reverted changes and 12 of the 54 controls fall on that side of the line and stay in the
corpus: a revert is still a revert, and a control is still a change no revert names, but neither
is evidence about program source, and no catch rate should count them as if it were.

## How the 54 controls were chosen

Six per repository, from nine of the eleven repositories, drawn by hand from commits that touch
a source file and that no revert names anywhere in the clone's history. Twelve of the 54 touch
only configuration or documentation files under the rule stated above; they are kept, because a
control's job is to be a change no revert names, and the number is stated so that nobody counts
them as source changes. `deepeval` and
`fastmcp` have no controls. The sampling rule beyond those two constraints is not recorded, and
the dates are spread across each repository's history rather than taken from one window.

A control is weaker evidence than it looks: no revert means nobody undid it, not that it was
correct. A false-alarm rate computed on this set is a floor.

## What a tier means

| tier | n | meaning | what you may say about it |
|---|---|---|---|
| A | 8 | the revert states a reason | the project said why, so the why can be checked |
| B | 60 | reverted, no stated reason | the change was undone; you do not know why |
| C | 0 | reverted, and it looks like housekeeping | nothing, and there are none |
| D | 54 | a source change with no revert in its history | it was not undone, which is weaker than it looks |

Tier B means "no stated reason" as judged by the person who wrote the label, not "an empty
revert body". Fifteen of the 60 tier-B reverts carry body text that was not read as a reason (a
list of reverted subjects, a changelog line, a version bump), and at least one of them reads
like a reason to a fresh eye. A second labeller should settle that disagreement; `verify.py`
prints the count on every run rather than hiding it.

`catchable_by` exists only on tier A, because it is a claim about the stated reason:

| value | n | meaning |
|---|---|---|
| `suite_run` | 3 | the project's own suite, run at that commit, would have failed |
| `downstream_suite` | 1 | only a downstream project's suite caught it |
| `static_check` | 1 | a type checker or linter would have failed on it |
| `none_not_a_defect` | 3 | the change was not wrong; it was undone for taste, layering or redundancy |
| `unknown` | 60 | tier B: no reason was stated, so nothing is claimed |

The label is written from the revert and the change before any scorer exists, and no scorer may
edit it. That rule is the reason the corpus is worth anything, and `tests/test_fixtures.py`
holds the data to it.

## What is excluded

- **Bot reverts.** A revert authored by a bot is not a judgement by the project.
- **Reverts that name no commit.** Without `This reverts commit <sha>` in the body there is no
  ground truth to check against.
- **Documentation-only and housekeeping changes.** Kept out as fixtures, with the loose
  definition of "source" noted above.
- **Re-applications.** A revert whose body says "changes made to `<sha>`" is the project
  redoing work, not undoing a merged change.
- **Anything a stranger cannot reach.** The clones are pinned to public commits; a deleted or
  private upstream is a fixture that can no longer be re-derived, and `verify.py` reports it as
  drift rather than hiding it.
- **Agent runs.** There are none in the corpus, and none can be: see below.

## Known biases

- **Eleven Python repositories, and one Go repository in scope.** 317 of the 436 file entries
  in the shipped rows are `.py`. There is no Rust, Java, C or TypeScript repository in this set,
  so nothing here speaks to those ecosystems. `prometheus/prometheus` entered scope on
  2027-01-02 and has no row yet; when its first row lands these become twelve repositories, 69
  reverted changes, and a file-entry count that includes `.go`.
- **pytest is 27 of the 68**, so one project's review culture is 40% of the corpus.
- **Somebody had to notice and undo it.** Changes that were wrong and unnoticed, or fixed
  forward without a revert, are invisible here, and reverts skew toward changes that broke
  something loudly.
- **A commit is not an agent run.** The corpus measures whether a grader would have stopped a
  human-authored change that a project later reverted. It does not reproduce the failure modes
  of an agent, such as a confident summary of work it did not do.
- **Tier A is 8.** Any catch rate over catchable fixtures is a description of five cases.
- **Recent years dominate**: 19 of the 68 reverted changes are from 2025 and 2026, because the
  pins are recent and the harness reads the current default branch.

## What this corpus must not be used to claim

- That a grader catches "most bad changes". Tier A is 8 cases and 5 of them are catchable.
- That a grader is safe because it produced few false alarms. The control set is a floor.
- That reverted changes are defects. Three of the eight stated-reason reverts were never
  defects at all.
- That the rate generalises past Python, past these eleven projects, or past 2017-2026. One Go
  row, when it lands, does not make it generalise past Python either.
- That a catch rate over tier B means anything. Sixty of the 68 have no stated reason, and
  nobody has labelled them.

## The other corpus in this repository

`packets/` holds 30 working packets for the audit in `paper/`, drawn from a wider sampling frame
recorded in `sampling/`: 147 cases across eleven repositories including `rails/rails`,
`spring-projects/spring-boot`, `Homebrew/brew`, `django/django`, `prometheus/prometheus`,
`vuejs/core`, `clap-rs/clap`, `tokio-rs/tokio`, `fastlane/fastlane` and `cli/cli`, in Ruby,
Java, Python, Rust, Go and TypeScript. That is a working set for the paper, not a shipped
benchmark, and it is not the 68 in `fixtures/`. Nothing in the README's counts refers to it.
The packets store pointers (two commit shas and the commands that re-derive the diff), not
copies of other projects' code.

## What is safe to run, and what is not

Scoring and lint over the committed corpus need nothing and touch nothing outside the
repository: `python3 corpus/verify.py --lint`, `python3 corpus/score.py` (with the clones),
`python3 corpus/show.py <n>`, `python3 corpus/contributors.py`, the MCP server, `make test`.

Building a packet is a different kind of operation. It clones a third-party repository and runs
its test suite, so it runs that project's code. The builder keeps the run inside a per-packet
virtualenv with a redirected HOME and a filtered environment, and `make isolation` proves the
tool environment survives it, but a virtualenv is not a sandbox: the code runs as your user and
can reach the network and the filesystem. Build packets in a disposable VM or container with no
host credentials, no mounted home and restricted networking.

## Maintenance

The clones are pinned in `corpus/clones.json`; `corpus.yml` re-derives every fixture on every
push and weekly, and fails when `results/` no longer matches what the scorers produce. The
version lives in `VERSION` alone, and `tests/test_version.py` fails when `CITATION.cff`,
`fixtures/manifest.json`, the README status line or the server disagrees with it. Licence and
citation: `README.md`, `LICENSE`, `CITATION.cff`.
