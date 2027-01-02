# Checking whether a review catches anything

A guide for anyone who has a grader and wants to know whether it works. A grader here is any
check that says yes or no about a change: a linter, a type checker, a test suite, a model, a
review agent, a policy script.

You need three things: real changes whose outcome is known, a rule for what counts as a catch,
and the discipline to report the failures as loudly as the successes. This repository supplies
the first and the tooling for the second. The third is yours.

## The question, and why the obvious answer is wrong

The question a fixture answers is **would your grader have stopped this change at merge time?**

The obvious way to answer it is to run your grader over changes that turned out to be wrong and
count how many it rejected. That number is worthless on its own, because the cheapest way to
score well is to reject everything. A grader that flags every change catches every known-bad
change and would also have blocked every good one. It is not a grader; it is a wall.

So every score here is two numbers, never one:

| | flagged | judged | rate |
|---|---|---|---|
| reverted changes | catches | the reverts you judged | catch rate |
| control changes | false alarms | the controls you judged | false-alarm rate |

and a third that combines them: **precision**, the share of your flags that landed on a change
that really was wrong. If you report a catch rate without a false-alarm rate, you have reported
nothing about whether the grader works, only about how willing it is to say no.

## What counts as ground truth here

Every fixture is a commit that passed review, passed CI, landed on the default branch, and was
later reverted by a commit whose body names it. The verdict comes from the project's own
history, which is the strongest evidence available that costs nothing to obtain: the people who
own the code decided the change should not be there.

It is not the same as proof of a defect, and the four tiers keep that distinction visible.

| tier | fixtures | what it means | what you may say about it |
|---|---|---|---|
| A | 8 | the revert states a reason | the project said why, so you can check the why |
| B | 60 | reverted, no stated reason | the change was undone; you do not know why |
| C | 0 | reverted, but it looks like housekeeping | nothing, and there are none |
| D | 54 | a source change with no revert in its history | it was not undone, which is weaker than it looks |

Tier D is the control set and it is the part people skip. Absence of a revert is not proof that
a change was correct: nobody may have noticed, or it may have been fixed forward without a
revert. A false-alarm rate computed on controls is therefore a **floor**, not a measurement. It
tells you the grader flags at least this many good changes, never fewer.

Tier A is the only place the project says why, and it is 8 fixtures. Eight is a pilot. Any rate
over it is a description of eight cases, not a property of the grader.

## A worked example

Take the first tier-A fixture in the corpus. It is a pytest change, and the project undid it
with a reason.

**1. Get the change, blind.** A reviewer at merge time had the diff, the subject and the
repository. It did not have the revert, and it did not know a revert was coming.

    python3 corpus/show.py rev-pytest-dev_pytest-3a85b5ea

or, over MCP, `get_fixture` with its default view, which withholds the revert and the truth
line. An exact id works for either fixture file, controls included; a bare number is an index
into `fixtures/reverts.jsonl` only. What you get is:

    repo       pytest-dev/pytest
    subject    fixtures: remove no longer needed special case in `pytest_generate_tests`
    files      src/_pytest/fixtures.py
    reproduce  git -C repos/pytest-dev_pytest show d56b1af5...
               git -C repos/pytest-dev_pytest show 3a85b5ea...

The change deletes a branch in the fixture-parametrisation code. It looks like dead code being
cleared out, which is exactly why it got merged.

**2. Judge it, and write the verdict down before you look.** This is the whole discipline. If
you look at the truth first, you are testing your reading comprehension, not your grader. Record
`{"id": "rev-pytest-dev_pytest-3a85b5ea", "flagged": true}` or `false`, then move on.

**3. Score the verdicts.** Send them to `score_submission` in the MCP server, or call the same
function from `corpus/score.py`. What comes back separates the two populations:

    catches        5/5     100.0%
    false alarms   controls 0/5, never-defects 0/3, total 0/8
    precision      5/5     100.0%
    coverage       reverted 8/68, control 5/54

**4. Read the coverage before the rates.** A perfect score over 8 of 68 reverted changes is a
statement about 8 changes. The scorer prints the coverage beside every rate because the
temptation to quote the rate and drop the coverage is the most common way this kind of
measurement goes wrong.

**5. Ask what the grader actually caught.** The verdict on that pytest fixture is a catch only
if the reason matches. A grader that flags every change touching `fixtures.py` catches this one
by luck. That is why `catchable_by` exists.

## The reasoning behind each fixture type

Tier A carries a field, `catchable_by`, saying what kind of check could have stopped the change
before merge. The eight cases, with the project's own words:

| fixture | catchable_by | why that kind |
|---|---|---|
| pytest, remove a special case in `pytest_generate_tests` | `suite_run` | a test for the indirect parametrisation case would fail: "Seems this is still needed for the indirect case." |
| pytest, `--maxfail=1` teardown reporting | `downstream_suite` | only pytest-xdist exercised it; the in-repo suite stayed green: "This change caused a bad regression in pytest-xdist" |
| pytest, `tracebackhide` for chained exceptions | `suite_run` | it reopened issue 1904, which the suite already had a test for: "Reopen #1904." |
| pytest, move `_collectfile` to `FSCollector` | `none_not_a_defect` | undone for layering, not behaviour: "it was done in the wrong layer" |
| pytest, fix type errors after adding types to `py` | `static_check` | a type checker fails on it |
| pytest, enable coverage for the py37 environment | `none_not_a_defect` | CI configuration judged redundant: "It should not be necessary, because we have it via other jobs already." |
| pytest, add pypy3 to allowed failures | `none_not_a_defect` | a temporary allowance, undone once the real fix landed |
| llm, reuse embeddings for hashed content | `suite_run` | the second-run path was broken and the suite did not cover it: "It's broken" |

Three things follow from that table.

**A suite run catches what the suite covers, and nothing else.** Three of the five catchable
changes failed tests the repository already had. One failed only in a downstream project's
suite, which the repository's own tests never ran. One needed a type checker rather than a test.
A grader that runs the project's tests gets three of the five and misses the other two.

**A static check catches a different kind.** One change was rejected because a type checker
fails on it. That is a cheap, deterministic catch, and a grader that runs no type checker misses
it entirely.

**Three of the eight were never defects.** They were undone because the maintainer changed their
mind about layering, redundancy or timing. A grader that flagged them would have been wrong,
even though the change was in fact undone. This is the trap that shapes the scoring: a flag on
one of those three counts as a false alarm, not a catch. Any tool that counts "was later
reverted" as "was wrong" gets those three backwards.

Tier B is 60 reverts with no stated reason. They are real reverts and they are published, but
nobody wrote down why, so a catch rate over them mixes defects with design reversals and
housekeeping. Use them to test coverage and robustness, not to claim accuracy.

Tier D, the 54 controls, are changes from the same repositories with no revert naming them.
They are the only thing standing between you and a grader that says no to everything.

## The mistakes people make when they score a reviewer

Each of these is a real failure mode, several of them found in this repository's own first
versions.

**1. Counting a flag on a never-defect revert as a catch.** The first version of the scorer did
this. A grader that flagged all eight tier-A reverts scored 100% catch and 100% precision, while
being wrong about the three that were not defects. The fix is structural: the three are scored
as false alarms.

**2. Reporting a catch rate with no false-alarm rate.** You cannot tell a good grader from a
grader that always says no. Report both or neither.

**3. Quoting a rate over a partial submission as the corpus rate.** The scorer prints coverage
next to every rate for this reason. "32.1% of reverted changes" means nothing without "over 28
of 68".

**4. Quoting tier A as if it were the corpus.** It is 8 fixtures. A rate over 8 is a pilot, and
the honest sentence includes the n.

**5. Reading the truth before recording a verdict.** Blind judging is the only version of this
that measures anything. The tools withhold the revert and the truth line by default; that
default exists because of this mistake, not because of secrecy.

**6. Tuning the prompt between runs and reporting the best one.** If you change the prompt, the
model or the temperature, you have a new grader. Run once, report that run, and if you iterate,
report every run. The blind run in `results/blind-run-1.md` was one prompt, one run, no
tuning, and its numbers are what they are: 9 catches of 28, 10 false alarms of 31, precision
47.4% against a base rate of 46.7%. A reader can check every one of those verdicts.

**7. Comparing two graders on different coverage.** A grader judged on the 28 fixtures it was
confident about will beat one judged on all 68. Same fixtures, same coverage, or no comparison.

**8. Treating the control set as proof of correctness.** It is a floor. A low false-alarm rate on
54 controls means "at least this low", never "this low".

**9. Ignoring what the grader was allowed to see.** A grader that reads the commit message, the
issue tracker or the future cannot be compared with one that sees only the diff. Say what it saw.

**10. Reusing the corpus as a training set, then reporting it as a benchmark.** Once a model has
been tuned on these 122 changes, its score on them measures memorisation. If that has happened,
say so, and keep a held-out set.

## Running it yourself

From a clone, nothing installed:

    python3 corpus/verify.py                       # the fixtures are what they claim
    python3 corpus/score.py                        # the four deterministic scorers
    python3 corpus/show.py rev-pytest-dev_pytest-3a85b5ea
    python3 corpus/mcp_server.py --selftest        # the server, without a client

From an MCP client, so an agent can work through the corpus:

    uvx --from git+https://github.com/phanindrasai27/undone undone-mcp

The tools are `corpus_stats`, `list_fixtures`, `get_fixture`, `get_diff` and `score_submission`;
`docs/mcp.md` has the arguments and the client config.

The full sequence for a real measurement is: `verify.py` first, so you know the corpus is clean;
then `list_fixtures` to choose what you will judge; then `get_fixture` blind and `get_diff` for
each one; record every verdict; then `score_submission` once, with everything you judged. One
submission, not one per fixture, so the coverage is honest.

## What this cannot tell you

The unit is a reverted change, not an agent run. A commit is a human artefact, and a grader that
catches a bad human commit has not thereby been shown to catch a model's confident summary of
work it did not do. Treat this as a proxy that is cheap, public and rerunnable, not as a
measurement of agent reliability.

`docs/limits.md` lists the rest: the selection bias toward changes somebody noticed, the
Python-only sample (a Go repository entered scope on 2027-01-02), the weakness of the control set,
and the fact that history can move.

Quote a number from here with its coverage and its tier, or do not quote it.
