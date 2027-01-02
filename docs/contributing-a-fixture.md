# Contributing a fixture

One reverted commit is the whole unit of work. Twenty minutes, most of it reading a revert and
its pull request. This page says what a submission has to contain, how it is checked, and what
gets rejected, so nobody spends an evening on a case that will be closed.

## What a fixture is

A commit that passed review, passed CI, landed on a project's default branch, and was later
undone by a commit whose body says `This reverts commit <sha>`. That is the whole of it. The
project's own history is the ground truth; nothing here depends on an opinion about what bad
code looks like.

Two consequences, and they are the rules that reject most submissions:

- **The revert body has to name the commit.** A revert that says "Revert the last change" or
  "revert the feature" is not a fixture, because there is no record to check the pair against.
- **The reverted change has to touch a source file.** A change that only edited documentation,
  a lockfile or a changelog is not a case anyone can score.

The rule is about the file, not the ecosystem: any language `corpus/build.py` recognises as source
is in scope, Go included since 2027-01-02. The shipped rows are Python, and a Go row is the first
of the others.

## What a submission contains

One row appended to `fixtures/reverts.jsonl`, following the data dictionary in
`fixtures/README.md`, and nothing else. The git-derived fields (shas, dates, subjects, paths,
`revert_reason`) come from `corpus/build.py`; the four fields a person writes are:

| field | what it is |
|---|---|
| `tier` | `A` when the revert body states a reason, `B` when it does not, `C` for housekeeping |
| `catchable_by` | for tier A: `suite_run`, `downstream_suite`, `static_check`, or `none_not_a_defect`; `unknown` for tier B and C |
| `catchable_why` | one sentence of evidence for that label |
| `truth` | one line: what was wrong, and where the record says so |
| `contributor` | the name you want printed by `python3 corpus/contributors.py` |

`truth` states the defect, not the technique that should catch it. A truth line that names a
scorer measures the scorer.

## The commands that verify it

From a clone, in this order. The first one needs nothing and answers in a second:

    python3 corpus/verify.py --lint        # shape, ids, duplicates, labels, contributor

Then the clone-backed check, which is what proves the pair is real:

    python3 corpus/build.py --from-manifest     # once, every repository in corpus/clones.json
    python3 corpus/verify.py                    # the commit exists, the revert names it,
                                                # both are on the pinned default branch
    make test                                   # the counts, the manifest, the data dictionary

The pull request runs the same things: `fixture-guard` lints the submitted row in under a
minute and comments with the rule that failed, and `corpus.yml` re-derives it against the
repository. Neither job runs the submitted code; the row is read as data.

## What gets rejected

- **A pair the revert body does not name.** Nothing to check the fixture against.
- **A duplicate.** If either commit is already a fixture, the row is closed. `--lint` says which
  fixture it collided with.
- **A tier that disagrees with the revert's own words.** Tier A with an empty `revert_reason`,
  or tier B with a `catchable_by` that claims a reason exists, is rejected rather than fixed
  for you: the label is the contribution.
- **A `truth` line written after running a check.** The label comes from the record, before any
  scorer exists. A fixture whose truth was written to match a technique measures the technique.
- **A control that a revert names.** A control is a change nobody undid. If any revert in the
  repository's history names it, it is not a control, and the guard searches the repository for
  that revert rather than taking the row's word for it.
- **A row with no `contributor`.** The credits list is generated from that field, and a fixture
  nobody is named for is a fixture nobody is credited for.
- **A row that only moves a number.** If a fixture is added or removed, the counts on the front
  page, `fixtures/manifest.json` and `results/` move in the same pull request. `make test` fails
  when they do not.
- **A pull request that edits a label to make a score look better.** The label is the data. Say
  what the evidence is, in the issue, and let it be decided there.

## How long a review takes

The mechanical checks answer in under a minute, on the pull request, with the rule that failed.
A person reads the revert and the row after that. Expect a first reply within two days; the
usual reply is a question about the tier rather than the formatting. Merges are merge commits,
so your commit stays yours and your name stays in the data.
