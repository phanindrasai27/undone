# SOPs for the revert audit

Standard operating procedures for the study described in `paper.md`. These are written so that someone else can run the audit without asking a question. Where a step says "record", it means write the field defined in SOP-4, in the file named there.

Version 1.0, 20 December 2026. Changes to any SOP after collection begins go in `deviations.md` with date, reason and effect on the sample or the analysis.

---

## SOP-1 Sampling

**Purpose.** Produce the list of cases that will be audited, from a frame fixed before any case is labelled.

**1.1 Frame.** Public GitHub repositories that meet all of:

- at least 5,000 stars, or a top-1,000 position in a public package registry for its language;
- an active review gate on the default branch (pull request with at least one approval, or a maintainer-only push policy), evidenced by the repository's own contributing file or branch settings;
- CI configured on the default branch (a workflow file or a required status check);
- at least 10 commits whose body contains `This reverts commit ` in the last six years;
- a licence that permits redistribution of commit metadata.

**1.2 Composition.** Fix the repository list in `sampling/repos.csv` before collection: 12 to 16 repositories, at least four languages, at least two ecosystems, and no repository contributing more than 20% of the final sample. Strata are language and era (revert date before or after 2022-01-01).

**1.3 Screening.** Run `python3 corpus/build.py --from-file sampling/repos.txt --clone --out sampling/candidates.jsonl`. Then apply, in order, recording the first rule that excludes a case:

- X1 the revert does not name a target commit;
- X2 the named target is not in the clone (rewritten history, fork, squashed merge);
- X3 the revert is itself reverted later (record as a separate flag, do not exclude yet);
- X4 the reverted commit touched no source file (documentation, CI config, metadata only);
- X5 the revert body and its pull request give no reason beyond the mechanical line (these become the "mechanical only" stratum, not excluded from the corpus, but excluded from the primary outcome);
- X6 the case is a merge-bot or release-bot revert (author is a bot account).

**1.4 Size.** Target 300 cases with a stated reason. Sample randomly within each stratum with a seed recorded in `sampling/seed.txt`, and stop when the target or the available candidates are exhausted. Record the count of candidates per stratum before sampling so the coverage is visible.

*Amended 2026-12-20:* the first pass targets **150** cases, the owner's choice of the fast path over 300. Nothing else in this SOP changes. The size rule that does not bend is 1.2's cap: no repository supplies more than 20% of the sample, and when a frame cannot satisfy both the target and the cap, the cap wins and the shortfall is written down in `sampling/sample-summary.md`.

**1.5 Recording.** One row per screened candidate in `sampling/screened.jsonl` with the fields from SOP-4 plus `screen_rule` and `screen_date`. Never edit a row after it is written; append a new row with a later date if a decision changes.

---

## SOP-2 Tooling

**Purpose.** Make every case reproducible by a second person on a different machine.

**2.0 Pick the interpreter first.** The right interpreter is the one from the era of the commit, not the newest. A 2021 pytest commit fails to collect on 3.12 with `TypeError: required field "lineno" missing from alias` and runs on 3.9. Read `requires-python` at the case commit, and when it is silent use the date: before 2022 use 3.9, 2022 to 2023 use 3.11, 2024 and later use 3.12. Record which interpreter produced the verdict in `case.json`.

Two blockers survive the interpreter change and both have a known fix: a repository whose suite imports its own example package needs that package installed (`pip install -e examples/<name>`), and a project that pins no dependencies needs the era pin for the library named in the error (for `query() can only be used with SQL that returns rows`, that is `sqlite-utils<3.31`).

**0. Where to run this.** A packet build clones a third-party repository and runs its suite, so
it runs that project's code. Use a disposable VM or container with no host credentials, no
mounted home and restricted networking. The builder's virtualenv protects the tool environment;
it is not a sandbox. Reading an existing packet and running the corpus commands touch only the
committed data and are safe anywhere.

**2.0 Build the packet first.** Everything mechanical comes from the generator:

    python3 paper/packet.py --case rev-owner_repo-sha8 --python <interpreter>

It writes `packets/<case_id>/` with the checkout, the suite at the reverted commit and at its parent, the project's own static checks, the record, the diff summary, the two empty label files and a README. The diff itself is not stored: the README carries the `git show` commands that re-derive it, because a packet that embedded another project's patch would put that project's code under this repository's licence. Read `case.json` first: `steps.suite.verdict` tells you whether the suite says anything about this change.

If the verdict is `fails_at_both` or `same_failure_at_both`, the environment is the problem, not the case. Spend at most twenty minutes on it, in this order: install the requirements file that exists at the case commit, pin the dependency named in the error to the version current at the case date, then rerun. After twenty minutes, record `inconclusive` with what was tried. Do not record a cause you could not reproduce.

**2.0a What the packet does not contain.** A pull request that the GitHub API would not return (private forks, deleted branches), a discussion that happened in a chat tool, the project's CI logs from the time, and anything a maintainer said off-repository. If the packet's `record.md` says "none linked", check the commit page in a browser once before concluding there was no discussion.

**2.1 Clone.** `git clone --filter=blob:none https://github.com/<owner>/<name> repos/<owner>_<name>`, then check out the pinned head sha from `corpus/clones.json`. Record the head sha and clone date in `sampling/clones.csv`.

**2.2 Environment.** For each case, in `work/<case-id>/`:

    git -C repos/<repo> checkout <bad_sha>
    python3 -m venv work/<case-id>/venv      # or the project's own tool of record
    work/<case-id>/venv/bin/pip install -e '.[test]'   # or the project's documented test install

If the project declares a lockfile, use it. Record the install command and its exit status. Do not modify the repository's files; keep any patched test invocation in `work/<case-id>/run.sh`.

**2.3 Test run.** Run the project's own suite twice: at the reverted commit and at its parent.

    git -C repos/<repo> checkout <bad_sha>
    ( cd repos/<repo> && <test command> ) > work/<case-id>/suite_at_bad.log 2>&1; echo $? > work/<case-id>/suite_at_bad.rc
    git -C repos/<repo> checkout <bad_sha>^
    ( cd repos/<repo> && <test command> ) > work/<case-id>/suite_at_parent.log 2>&1; echo $? > work/<case-id>/suite_at_parent.rc

A failure that appears at the reverted commit and not at the parent is attributable to it. A failure at both is not. Record the first failing test identifier and the assertion text in the case record.

**2.4 Static checks.** Run the checks the project itself configures, at the reverted commit: the type checker, the linter, and a compile or syntax check over the changed files. Example for Python: `python3 -m compileall <changed paths>`, `python3 -m mypy <changed paths>` if mypy is configured, `python3 -m ruff check <changed paths>` if ruff is configured. Save output and exit status. Never introduce a check the project does not configure; the question is whether the project's own gate would have caught the case.

**2.5 Record reading.** Save the verbatim revert message, the pull request body and discussion, and the linked issue to `work/<case-id>/record.txt` with URLs and access dates. Quote, do not paraphrase, in `stated_reason_quote`.

**2.6 Aftermath.** Search for a re-land and for a revert of the revert:

    git -C repos/<repo> log --all --grep "<bad_sha>" --format="%H %ad %s" --date=short
    git -C repos/<repo> log --all --grep "<revert_sha>" --format="%H %ad %s" --date=short

Record any hit with its sha and date.

**2.7 Time box.** 60 minutes per case, starting when the packet is built. Environment repair, if needed, comes out of that budget and is capped at 20 minutes. When the box runs out, write `verified_cause: V9` and put what was tried in `evidence_notes`.

---

## SOP-3 Per-case checklist

Run in this order, from the packet. Each line is pass, fail or not applicable, and each line needs its artifact on disk before the case is closed.

0. `python3 paper/packet.py --case <id>` has run and `packets/<id>/case.json` exists.

1. Clone at the pinned head; `git rev-parse HEAD` matches `clones.csv`.
2. Checkout `<bad_sha>`; tree hash recorded.
3. Dependencies installed at `<bad_sha>`; install log saved.
4. Suite run at `<bad_sha>`; log and return code saved.
5. Suite run at `<bad_sha>^`; log and return code saved.
6. Failure attributable to `<bad_sha>` decided, with the test identifier and assertion recorded.
7. Project-configured static checks run at `<bad_sha>`; output saved.
8. Revert message saved verbatim.
9. Pull request body and discussion saved.
10. Linked issue saved, or "none linked" recorded.
11. `stated_reason` coded, before any test output was read in this session. If the order was broken, say so in `evidence_notes`.
12. Aftermath search run and recorded.
13. `verified_cause` coded with a one-line justification and evidence paths.
14. `catchable_by` coded, with the check kind named.
15. Case closed only when `python3 paper/verify_labels.py packets/<id>/labels/*.jsonl` passes and every required file is present in the packet.

Budget: fifteen minutes of reading and two labels on a clean packet; sixty minutes total with environment repair.

---

## SOP-4 Recording format

**Files.** One JSONL file per label stage, per labeller:

    labels/stated/<labeller>.jsonl
    labels/verified/<labeller>.jsonl
    labels/adjudicated.jsonl

The two files are written on different days and are never open at the same time. `stated` is written first, from the record only. `verified` is written later, from the evidence only, and may not be edited to agree with `stated`.

**Fields, both files:**

| field | type | rule |
|---|---|---|
| `case_id` | string | `rev-<owner>_<repo>-<revert_sha8>`, same id space as the corpus |
| `repo` | string | `owner/name` |
| `bad_sha`, `revert_sha` | string | full shas |
| `bad_date`, `revert_date` | string | `YYYY-MM-DD` |
| `labeller` | string | initials |
| `labelled_on` | string | `YYYY-MM-DD` |
| `stated_reason` | enum | S1 to S10 (paper Section 3.5) |
| `stated_reason_quote` | string | verbatim, max 400 characters, empty when S10 |
| `stated_reason_source` | enum | `revert_message`, `pull_request`, `issue`, `none` |
| `verified_cause` | enum | V1 to V9 |
| `catchable_by` | enum | `suite_run`, `static_check`, `manual_review_only`, `none` |
| `evidence_paths` | array | relative paths under `work/<case-id>/` |
| `evidence_notes` | string | free text, one paragraph, no secrets, no personal data |
| `minutes_spent` | integer | wall clock on the case |
| `disputed` | boolean | true when two labellers disagree after discussion |
| `schema_version` | string | `1.0` |

**Rules.** One object per line, valid JSON, no trailing commas. Enums are exact strings, lower case for `catchable_by`, upper case for the S-codes and V-codes. Never store credentials, tokens or absolute paths. `case_id` is the join key across files and must match the corpus.

**Validation.** `python3 paper/verify_labels.py labels/stated/*.jsonl` checks the schema, the enums, the id space and that every case has the required evidence files. A file that fails validation is not merged.

---

## SOP-5 Adjudication

**5.1 Overlap.** Draw the overlap set from the sampled cases with `random.seed(<seed from SOP-1>)`, at least 10% and at least 30 cases, before labelling begins. Both labellers label it.

**5.2 First pass.** Compute Cohen's kappa per field on the overlap set. Report raw agreement and the confusion matrix. kappa below 0.6 on either field: revise the codebook, record the change in `codebook-changes.md`, and re-label the overlap set with the revised codebook before touching the rest of the sample.

**5.3 Discussion.** For each disagreement, the two labellers meet for at most 10 minutes per case. Each states the evidence, not the conclusion. If they converge, write the agreed value to `labels/adjudicated.jsonl` with `resolution: "agreed"`.

**5.4 Escalation.** If they do not converge, the case goes to a third person with the evidence pack. If no third person is available within two weeks, record `disputed: true`, keep both values in `labels/adjudicated.jsonl` as `value_a` and `value_b`, and exclude the case from the primary outcome, reporting it in the sensitivity analysis.

**5.5 Log.** `labels/adjudication_log.md` records, per disputed case: date, the two values, the evidence cited, the resolution, and who decided. No case is resolved by seniority or by a coin flip; if the evidence does not settle it, it stays disputed.

**5.6 Never.** Never change a label to make a result cleaner, and never re-code a case after seeing the aggregate. If a systematic coding error is found, fix the codebook, re-code every affected case, and record the count in `deviations.md`.

---

## SOP-6 Storage

**6.1 Layout.**

    work/<case-id>/          per-case artifacts: logs, record.txt, run.sh
    labels/stated/           first-pass stated reasons, per labeller
    labels/verified/         verified causes, per labeller
    labels/adjudicated.jsonl one row per case, the value of record
    sampling/                repos.csv, clones.csv, candidates.jsonl, screened.jsonl, seed.txt
    analysis/                scripts and outputs
    deviations.md, codebook-changes.md, adjudication_log.md

**6.2 Size.** Logs are text. Truncate a log over 2 MB to the first 5,000 lines plus the failing tail, and note the truncation in `evidence_notes`. Never store dependency caches, virtualenvs or clones in the repository.

**6.3 Integrity.** Commit after every ten cases with a message naming the case ids. Tag the sample at the end of collection (`git tag sample-v1`) so the analysis is reproducible against a fixed set. Do not rewrite history after the tag.

**6.4 Privacy and secrets.** Public data only. No tokens, no email addresses, no names of individual developers beyond what is already public in the commit. If a revert message contains personal information, quote only the technical part and note the redaction.

**6.5 Backup.** Push to the remote after each session. Keep the tags. A second copy of `labels/` in a private location, refreshed weekly, so a mistake in the working tree cannot lose months of labelling.

---

## SOP-7 Release checklist

Run before the corpus release and again before paper submission. Every line is pass or fail with the date.

**Corpus.**

1. `python3 corpus/verify.py` reports every revert fixture and every control verified.
2. `python3 corpus/score.py` runs clean and `results/matrix.md` is regenerated.
3. `fixtures/manifest.json` matches the fixtures on disk.
4. No secrets, tokens, local paths or personal data: `grep -rInE "token|secret|password|/home/|Users/" .` reviewed line by line.
5. `LICENSE` present, `CITATION.cff` valid, README states the counts and the limits with the n attached to every rate.
6. `docs/limits.md` updated with the new sample size and the new biases, not the old text.
7. Version bumped, changelog entry written, tag pushed.
8. Zenodo (or equivalent) release created and the DOI added to `CITATION.cff` and the README.

**Paper.**

9. Every reference resolves: open each URL and each DOI landing page in a browser, not a script. Drop any reference that does not open.
10. Every number in the paper is generated by a script in `analysis/`, and the script is committed.
11. The primary outcome matches the pre-registered one; every deviation is listed with its effect.
12. The claimed sample size in the abstract equals the row count in `labels/adjudicated.jsonl`.
13. Tables regenerate from the committed data with one command, and the command is in the README.
14. Threats to validity name the biases that actually appeared in this sample, not a generic list.
15. Co-author and acknowledgement check: nobody is named who did not agree to be.
16. The artifact appendix lists the exact versions, shas and commands a reviewer needs.
17. A second person, who did not run the audit, follows the SOPs on three cases end to end and reports every place they had to guess. Fix those before submission.

**After release.**

18. Announce with the DOI, the sample size, the primary number and its interval, and the limitation in the same paragraph.
19. Watch the issue tracker for two weeks and answer reproducibility reports.
