# Do projects know why they undid it?

## Stated reasons and verified causes for merged-then-reverted changes

**Status: results, revision 5, 25 December 2026. The primary result in Section 5.1 is measured, not projected. The accuracy audit designed in Section 3 has not been run, and Section 5.2 says what that leaves unmeasured.**

**Scope of this paper.** The primary result is a count over 744 reverted changes in twelve repositories, produced by `sampling/counting.py` with no label and no judgement about accuracy. The 68-case corpus and the blind run support it; they are not the paper's claim.

Author: Phanindra Sai Bollarapu (independent). Corpus: https://github.com/phanindrasai27/undone

---

## Abstract

*Context.* A change that passes review, passes CI, lands on the default branch, and is later reverted is a change the project itself declared wrong. Studies of why commits are reverted have built taxonomies of reasons from revert messages and review threads (Shimagaki et al., ICSME 2016; MSR 2026 for agent-authored code). Those taxonomies code what the project said, not what was true: the reason is read from the commit message, the pull request, or the issue, and is taken at face value. Revert-anchored defect datasets do the opposite, using the revert as a label and filtering out non-defects. ReDef (arXiv:2509.09192) reports how large that filter is, as one number with one reason: its defective pool fell from 6,257 revert-anchored commits to 3,164, about half, and the paper's account of the loss is that the revert messages did not say enough about why. It does not report what the discarded half is made of, and it does not split the discard by the reason a revert gave.

*Question.* When a project merges a change and later reverts it, how often does the revert say anything about why, and how much of that population survives the filtering that a revert-derived defect dataset applies?

*Method.* Every revert in twelve widely used open-source repositories that names the commit it undoes is collected by the corpus harness: 744 changes across six languages. Each is sorted by a mechanical screen with three questions. Does the reverted commit touch a source file? Does the revert message say more than the line git generates? Is the author a bot? No label is written, no model reads a case, and nothing here depends on whether a stated reason is true.

*Result.* Over the 744 reverted changes counted here in twelve repositories, 217 (29.2%, Wilson 95% CI 26.0-32.5) touch a source file and state a reason why; of the 493 that touch source, 44.0% (39.7-48.4) state one, and the other 276 say nothing beyond the line git wrote. The population is every commit in those repositories whose subject begins with `Revert` or whose message carries the line git writes when you run `git revert`, dated on or after 2020-01-01: 1,082 commits, of which the harness reaches 747 and keeps 744 in that window. Over the union, 278 both touch source and state a reason, 25.7% of all 1,082 (23.2-28.4) and 36.9% of the 754 that touch source (33.5-40.4), against 29.2% and 44.0% over the set the harness keeps. The union figures were measured in December 2026 and have not been recomputed since the source rule was made single; Section 5.4 says what that leaves owed. The intervals describe variation among reverts inside these twelve projects. The projects were chosen, not sampled, so the intervals say nothing about another set of projects.

Two limits belong here rather than in a limitations section. The 744 are a fixed list committed at `sampling/candidates.jsonl`, and it is what the documented rescan writes over the pinned clones, not the reverts these repositories contain: the list this paper counted before this revision held a revert, rails `8ceb72f0`, whose revert date and committer date are both 2019-12-20 (`git show -s --format=%cd 8ceb72f0c43d4264ea74206363e06ce118e03fbf`), outside the window the command filters on, so the command cannot produce it and this list does not hold it. The 22 reverts the earlier list lacked are in it now, and they move no share by more than 1.5 points. And a second frame of fourteen repositories used nowhere else, screened the same way, puts 38 of 142 at 26.8% (20.2-34.6) against 25.7% over the union: at that size it cannot show a movement, only that the result is not an artefact of the first frame.

*Contribution.* The composition of what such a filter discards, split by the reason the revert gave. ReDef reports the size of its own loss; it does not report what the loss is made of. A dataset that keeps source-touching reverts stating a reason keeps 217 of 744 reverted changes, and of the 527 it drops, 276 are source-touching reverts that say nothing at all: they are discarded as unlabelled, not as non-defects, and no description of such a dataset tells a reader that. Every number is printed by one command over public commits, so it can be re-run against any set of repositories.

*What this does not measure.* Whether the stated reasons are accurate. That needs the hand audit Section 3 designs, which has not been run; nothing above depends on it.

---

## 1. Introduction

Software projects undo their own work constantly. Between 1% and 5% of commits in the systems studied by Shimagaki et al. are eventually reverted, and 9.4% of Mozilla bug fixes were backed out in the rapid-release era (Souza et al., 2015). Every such revert is a change that passed the project's own gate and was later judged wrong.

The literature asks why. Shimagaki et al. manually classified 1,473 reverting commits into 13 reasons, and the categories include several that are not defects at all: wrong direction, temporary workaround, obsolete solution, unnecessary feature, refactoring, delivery process, and investigation. Their input was the revert message and the surrounding discussion, which means the taxonomy describes what developers wrote, not what the code did. The same is true of the newer taxonomy for agent-authored code (MSR 2026), which codes 500 reverting commits into 8 categories and 25 themes from commit messages, diffs and pull-request discussion.

Meanwhile a separate line of work treats the revert as ground truth and builds defect datasets from it (ReDef, arXiv:2509.09192), where non-defect reverts are removed by a filtering step so the remaining labels are clean. That work does report the size of the loss: ReDef's defective pool fell from 6,257 revert-anchored commits to 3,164, about half, and its stated cause is revert messages that did not say enough about why. What it does not report is the composition of the discarded half, or how the discard splits by the reason a revert gave. This paper measures that split.

This paper measures the gap directly. The question is not what developers say, or which reverts are usable as defect labels, but how far the two diverge.

Why it matters in practice:

1. **Revert messages are used as evidence.** Post-incident reviews, defect datasets, and increasingly agent-written summaries all treat a revert message as a statement of cause. If a third of them are wrong, every downstream artifact inherits that error.
2. **Catchability is being assumed.** A common argument for merge-time checks is that the checks would have caught what the project later undid. That claim is only true for the subset where the undo was caused by a defect a check can see. The rest are design reversals, requirement changes and housekeeping.
3. **Agent-written code is judged by revert rates.** Recent work compares revert rates between agent and human pull requests (MSR 2026; a December 2026 practitioner study). If the reasons behind those reverts differ in kind, a rate comparison conflates defects with preference changes.

The study is designed to be executable by one person with a day job, in evenings, over months, with a written protocol that fixes the sampling, the recording format and the analysis before any case is labelled. Section 6 states the venue plan, which treats this document as a Stage 1 registered report rather than a finished paper.

---

## 2. Related work

### 2.1 Why changes get reverted

Shimagaki, Kamei, McIntosh, Pursehouse and Ubayashi, *Why are Commits Being Reverted? A Comparative Study of Industrial and Open Source Projects*, ICSME 2016. Two proprietary and four open-source projects, 3,104 reverting commits extracted, 1,473 classified by hand into 13 reasons; 1% to 5% of commits are reverted; reverted commits linger a median of 1 to 35 days. The manual classification data is public. Their coding input is the revert message and review discussion. https://posl.ait.kyushu-u.ac.jp/~kamei/publications/Shimagaki_ICSME2016.pdf and https://github.com/yiu31802/icsme2016

Yan, Xia, Lo, Hassan and Li, *Characterizing and identifying reverted commits*, EMSE 2019. Identifies reverted commits from messages and content and builds a prediction model over 27 commit features on 125,241 commits from ten projects (AUC-ROC 0.756). Treats "will be reverted" as the target, not the reason. https://yanmeng.github.io/papers/EMSE19Meng.pdf

Souza, Chavez, Ferreira and Figueiredo, *Rapid Releases and Patch Backouts: A Software Analytics Approach*, IEEE Software 2015. Maps Mozilla backouts to bug reports across Firefox 3.6 to 27: 9.4% of bug fixes were backed out in the rapid-release period, and backouts are split into early (build or test failure) and late (discovered afterwards). This is the closest prior work to separating mechanical from discovered failure, and it does so for one project's backout workflow. https://rodrigorgs.github.io/files/souza2015.pdf

*When AI Code Doesn't Stick: An Empirical Study on Reverted Changes Introduced by AI Coding Agents*, MSR 2026. 33,580 agent pull requests across five agents, 1,141 reverting commits in 893 pull requests, 500 commits coded by hand into 8 categories and 25 themes: overengineering side effects 22.33%, functional incorrectness 22.13%, code quality 17.71%, dependency management 12.47%, and ambiguous revert 2.21%, the last covering the cases whose reason could not be determined. Replication package public. The taxonomy again comes from the revert's own materials. https://dl.acm.org/doi/full/10.1145/3793302.3793587 and https://figshare.com/s/bbd010fbfc71a63781f5

### 2.2 Reverts used as labels

*ReDef: Do Code Language Models Truly Understand Code Changes for Just-in-Time Software Defect Prediction?*, arXiv:2509.09192. Builds a function-level defect corpus anchored on revert commits whose messages name the target hash, from 22 C/C++ projects: 3,164 defective and 10,268 clean modifications. Ambiguous and non-defect reverts are removed by a GPT-assisted triage with a three-vote rubric, and a 100-case manual audit reports 92 correct, 5 ambiguous, 3 wrong. The size of that removal is reported: the defective pool falls from 6,257 to 3,164, and the paper's own account of the loss is that "the reasons for the reverts were not sufficiently specified". What is not reported is the composition of the discarded half, or how the discard splits by the reason a revert gave. The gap this paper measures is that composition, not the absence of a rate. https://arxiv.org/abs/2509.09192 and https://github.com/waroad/ReDef

Śliwerski, Zimmermann and Zeller, *When Do Changes Induce Fixes?*, MSR 2005. The origin of fix-inducing-change analysis, which links a change to the fix that later undoes it. https://www.st.cs.uni-saarland.de/papers/msr2005/msr2005.pdf

Herbold, Trautsch, Trautsch and Grabowski, *Problems with SZZ and Features*, EMSE 2022. Shows how much noise the standard SZZ labelling introduces, which is the reason revert-anchored labels are attractive in the first place. https://arxiv.org/abs/1911.08938

### 2.3 What is rejected before merge

Tao, Han and Kim, *Writing Acceptable Patches: An Empirical Study of Open Source Project Patches*, ICSME 2014. Codes the reasons patches are rejected before merge, the taxonomy that Shimagaki et al. later extended to reverts: they begin from its categories, adopt four of its rejection reasons and extend the classification with eight more, and their two most frequent revert reasons are also the most frequent patch-rejection reasons in Tao et al. https://hunkim.cse.ust.hk/papers/tao-icsme2014.pdf

The pull-request rejection literature (for example *Qualitatively Analyzing PR Rejection Reasons from Conversations in Open-Source Projects*, CHASE 2021, and later large-sample category studies) covers why a contribution is never merged. It is the mirror image of this study and shares its weakness: the reason is read from what people wrote.

### 2.4 What this study adds

None of the work above compares the stated reason with an independently verified cause and reports the disagreement as a result. The taxonomies record what was said. The datasets discard what was not a defect. This study counts the gap between the two, on a corpus where both records are made per case and kept separate.

---

## 3. Study design

This section records the audit the paper was designed around. It has not been run, and no result
in Section 5 comes from it. It stays in the paper because the counting result is only interpretable
against a stated plan for what an accuracy claim would require.

### 3.1 Unit of analysis and definitions

**Unit.** One reverted change: a commit C that landed on a repository's default branch and was later reverted by a commit R whose body contains a line of the form `This reverts commit <hash>` naming C. Cases where the revert names a different commit, or where the revert is itself reverted, are handled by the rules in SOP-1.

**Stated reason.** The reason the project gives for undoing C, taken from R's message, R's pull request, and any issue R links, quoted verbatim and coded. Empty when the revert says nothing beyond the mechanical line.

**Verified cause.** What the evidence shows actually went wrong, established without reference to the stated reason, by the procedure in Section 3.4.

**Defect.** A change that made the project behave incorrectly with respect to its own tests, its own type or lint gates, or a documented behaviour, where the incorrectness is reproducible at C.

**Never a defect.** A change that was correct at merge time and was undone for a reason outside correctness: a design or product decision reversed, a requirement change, a dependency or version constraint, a policy or release process step, or housekeeping.

### 3.2 Sampling frame

The frame is public GitHub repositories that use a revert workflow with the standard revert body, are large enough to have a real review and CI gate, and span more than one language and era. The pilot corpus (68 reverted changes, 11 Python repositories) fixes the format but is too small to answer the question, and is used only to design the protocol.

Target sample: 150 stated-reason reverts, that is cases in which R says something about why. Cases with a mechanical revert body only are recorded but are not part of the primary outcome, because there is no stated reason to compare. Sampling, stratification and the repository list are fixed in SOP-1 before collection starts; any change is logged as a deviation.

### 3.3 Case discovery

`corpus/build.py` walks a repository's history for revert commits, resolves the named target, and emits one candidate record per revert with the git-derived fields filled and the judgement fields empty. Candidate records are screened against the inclusion rules, then enter the labelling queue. No label is ever written by the tool.

### 3.4 Verification protocol

For each case, in this order, with the evidence saved at every step (SOP-2 and SOP-3 give the exact commands and the checklist):

1. **Reproduce the state.** Clone at the pinned head, check out C, and record the tree hash.
2. **Build and test at C.** Install the project's declared dependencies at C and run the project's own test suite. Record the command, the exit status, the failing test identifiers and the first failing assertion. If the suite cannot be run at C, record why and continue to step 3.
3. **Compare with the parent.** Run the same suite at C's parent. A failure present in both is not attributable to C.
4. **Static checks.** Run the project's configured type checker and linter at C, plus a syntax/compile check over the changed files. Record diagnostics attributable to C.
5. **Read the record.** Read R's message, R's pull request and discussion, and the issue R links, if any. Record the stated reason verbatim before writing any verified-cause field.
6. **Trace the aftermath.** Search the repository's later history for a re-land of C, a follow-up fix naming the same code, or a revert of R. Record what happened; a re-land or a revert of R is evidence that the original revert was wrong or premature.
7. **Decide the verified cause.** Apply the decision rules in Section 3.5 and record the code, the evidence paths, and a one-line justification.
8. **Time box.** Sixty minutes per case, starting from the generated packet (Section 3.4a). If the cause cannot be established, record `inconclusive` with what was tried. Inconclusive cases are reported, not dropped silently.

### 3.4a The evidence packet

Most of the work in an audit like this is mechanical, and a person doing it by hand burns an hour per case on commands that never change. `paper/packet.py` builds one folder per case containing:

- the checkout, with the tree hash at the reverted commit and the clone's head;
- the project's own test suite, run at the reverted commit and at its parent, with logs, return codes and the identifiers of failing tests at each;
- a verdict on that pair: `suite_passed`, `fails_only_at_bad`, `same_failure_at_both`, or `fails_at_both`, the last two meaning nothing is attributable until the environment is rebuilt;
- the project's own static checks over the changed files, and nothing the project does not configure;
- the revert message, its pull request body, comments and reviews, and the text of any issue it names, all with URLs;
- the diff summary and the patch;
- the two label files, empty, in the schema of SOP-4, plus a README that says what to read and in what order.

The labeller opens the packet, reads, and writes two labels. On the three cases used to build the tool, that read took about fifteen minutes. The packet is also the artifact a reviewer or a second coder would use, because it contains the commands, not a summary of them.

What the packet cannot do, and what the labeller must still dig for, is stated in Section 6.

### 3.5 Labelling scheme

Two fields, recorded separately, in this order.

**Stated reason** (from the project's own words), one code per case:

- S1 build, compile or type failure
- S2 test failure
- S3 functional defect, wrong behaviour in use
- S4 incomplete fix or follow-up needed
- S5 wrong direction or approach
- S6 requirement, product or design change
- S7 dependency, version or compatibility
- S8 release, branching or process step
- S9 housekeeping, noise, temporary change
- S10 no reason given beyond the mechanical line

**Verified cause** (from the evidence), one code per case:

- V1 defect reproduced by the project's suite at C
- V2 defect caught by a static check at C
- V3 defect confirmed by manual reproduction, not covered by the suite
- V4 defect implied by a later fix or re-land, not reproducible now
- V5 not a defect: design or product decision reversed
- V6 not a defect: requirement or dependency change
- V7 not a defect: release, policy or housekeeping
- V8 not a defect: the revert was mistaken, and the change was re-landed
- V9 inconclusive after the time box

**Catchability.** Separately from the cause, record whether an automated check at merge time could have caught the case, and which kind: `suite_run`, `static_check`, `manual_review_only`, or `none`. This is the field that decides whether a merge-time gate claim holds for the case.

Rules that keep the two fields independent: the stated-reason field is written before any test is run and is stored in a separate file that is not opened while the verified-cause field is written. This is mechanical, not a matter of discipline (SOP-4).

### 3.6 Inter-rater plan

- Two labellers label an overlapping subsample of at least 10% of cases (minimum 30), drawn at random with a fixed seed.
- Both label the stated reason and the verified cause independently.
- Agreement is reported as Cohen's kappa per field, with raw agreement and the confusion matrix.
- kappa below 0.6 on either field sends the codebook back for revision, and the revised codebook is re-applied to the overlap set before the rest of the sample is labelled.
- Disagreements are resolved by discussion to a single adjudicated value, logged with the reason. Unresolved disagreements go to a third person; if none is available, the case is recorded as `disputed` and excluded from the primary outcome but reported in a sensitivity analysis.

**Without a second labeller.** The plan above needs a person who is not the author. If none is available, the study runs as a single-coder audit and pays for it in three places, all of which are stated rather than hidden:

1. There is no kappa, so reliability is asserted, not measured. The paper then reports a self-consistency check instead: 20 randomly chosen cases re-coded by the same coder at least four weeks later, blind to the first pass, with the disagreement count published. That is weaker evidence and is labelled as such.
2. Reviewers at MSR, EMSE or ASE will ask for the second coder. A single-coder label study is a common desk-reject reason at the top venues and a routine major-revision request at the journals. The realistic outcomes are a short paper or a workshop-length contribution, or a journal round that adds the second coder later.
3. The codebook's weak spots stay invisible until someone else applies it, which usually shows up as a revision request months later.

The cheapest fix, and the one recommended, is a second coder on 30 cases only: roughly six hours of their time, enough for a kappa on both fields, and it converts the limitation into a sentence. If that is not possible before submission, the abstract must say "single-coder" and the threats section must carry the cost.

### 3.7 Analysis and statistics

**Primary outcome.** The proportion of stated-reason cases whose verified cause is in V5 to V8 (never a defect), with a Wilson score 95% interval. The denominator is stated-reason cases with a conclusive verified cause; inconclusive and disputed cases are reported separately and included in a sensitivity analysis.

**Secondary outcomes.**

1. The full contingency table of stated reason (S1 to S10) by verified cause (V1 to V9), with row percentages and intervals.
2. Catchability: the share of cases catchable by a suite run, by a static check, by review only, and by nothing, with intervals.
3. Agreement between stated reason and verified cause collapsed to three classes (defect, not a defect, inconclusive): the mismatch rate.
4. Stratified comparisons by language, repository size and revert age, with a two-proportion test and a stated correction for multiple comparisons.

**Design precision, not a result.** At n = 300 and an observed never-a-defect share of 37%, the Wilson 95% interval is roughly 32% to 43%, about plus or minus 5.5 points. At n = 100 it is roughly plus or minus 9.5 points. This is why the target is 300 and not 100. No outcome value is assumed anywhere in the analysis plan.

**Pre-registration.** The primary outcome, the codebook, the sampling frame and the analysis are fixed in this document and in the SOPs before collection. Deviations are logged in the deviations section of `paper/preregistration.md` with date, reason and effect.

### 3.8 What would falsify the premise

If the never-a-defect share among stated-reason reverts is close to zero, then revert messages are reliable statements of cause, the existing taxonomies are safe to use as ground truth, and the contribution is a negative result worth reporting as such. If it is large, the taxonomies describe vocabulary rather than failure, and any downstream use of revert messages needs a verification step. Both outcomes are publishable and the protocol does not presuppose either.

---

## 3.9 Sequencing: what this study is, and what it is not

The registration for the audit is not in a state that can be cited. Three documents state three
sample sizes (60 in `paper/preregistration.md`, 150 here, 300 as the eventual target), and the drawn
sample did not hold the per-repository cap the SOP calls non-negotiable. None of that touches the
counting result, which is a census of what the repositories contain rather than a sample from a frame,
but it does mean this paper claims no registration. The count is the claim; it can be re-derived by
anyone with the clones.

The audit described above has not been run and no label file in this repository supports a claim that it has. What this paper does claim is the count in Section 5, which needs no labels. A later study that ran the audit at 300 or more cases with two coders would be a separate paper with its own protocol, its own sample and its own registration; the only thing it would inherit is the codebook and the tooling, both of which are public so that it does not have to rebuild them.

What is fixed here and would stay fixed: the primary outcome, the two codebooks, the packet format, the exclusion rules. What changes with scale: the width of the interval, the number of strata that can be compared, and whether reliability can be measured rather than asserted.

## 4. Data availability

The corpus is public at https://github.com/phanindrasai27/undone under MIT: fixture metadata (commit hashes, subjects, paths, reproduction commands), the control set, the verifier, the deterministic scorers, and the harness that finds candidates. Code is not copied; only facts about public commits are stored. No audit has been run, so there is no audited sample, no label file and no adjudication log to release. The counting inputs are: `sampling/screened.jsonl`, the candidates it was screened from, the clones pinned in `sampling/clones-counting.json`, and the scripts that produce every table in Section 5. Those are in the repository and will be archived with a DOI at submission. The follow-up study sketched in Section 5.5 would release its own sample, both label files, its adjudication log and its analysis scripts with its own paper.

Ethics: public repositories only, no human subjects, no private data. Quoted revert messages are attributed to their public commit.

---

## 5. Results

### 5.1 The counting result

Twelve repositories supply the 744 reverted changes counted here. The 744 are a fixed list at
`sampling/candidates.jsonl`, written by the documented rescan over the clones pinned in
`sampling/clones-counting.json` and not discovered from the repositories a second time; they are not
"the reverts in these repositories", because a revert whose named target is absent from the clone is
dropped and Section 5.4 measures how much that leaves out. The repositories are spring-projects/spring-boot, rails/rails, Homebrew/brew,
clap-rs/clap, prometheus/prometheus, django/django, vuejs/core, cli/cli, pytest-dev/pytest,
tokio-rs/tokio, fastlane/fastlane and gin-gonic/gin, in Ruby, Java, Go, Python, Rust and TypeScript.
Each one names the commit it undoes and passes the discovery rules in Section 3.3. Two repositories
named in `sampling/repos.csv` are not in the count: microsoft/TypeScript did not clone inside the time
box and laravel/framework's candidate scan did not finish. The screen asks three questions of each
change, all answerable from the commit and its diff.

The intervals below are Wilson 95% intervals for a binomial proportion, printed so that a cell can be
compared with another cell of the same kind. They are not evidence that these 744 changes are a sample
from a frame: the twelve repositories were chosen by hand, and there is no sampling frame behind them.
An interval here says how far a share could move under another draw of the same size from these same
twelve projects. It says nothing about another set of projects, and Section 5.3 states what that
leaves uncovered.

| | count | share of 744 (Wilson 95%) |
|---|---|---|
| touch a source file and state a reason | 217 | 29.2% (26.0-32.5) |
| touch a source file, no reason beyond the mechanical line | 276 | 37.1% (33.7-40.6) |
| touch no source file | 251 | 33.7% (30.4-37.2) |
| authored by a bot | 0 | 0.0% (0.0-0.5) |

**The filter rate.** More than a quarter of reverted changes say why they were undone, and more than
a third say nothing at all. Among the 493 that touch a source file, the group a
revert-derived defect dataset has to draw from, 44.0% (39.7-48.4) state a reason and 56.0% do not. ReDef reports the size of its own filter, about half its revert-anchored commits, with one reason
attached: revert messages that did not say enough. What it does not report, and what this measurement
supplies, is the composition of the loss. A dataset built from source-touching reverts that state a
reason keeps 217 of 744 changes. Of the 527 it drops, 276 are source-touching reverts whose message
says nothing beyond the line git wrote: the filter discards them without evidence either way, and no
description of such a dataset tells a reader that.

**What counts as source.** A source file is a file in a programming language, by extension, that is
not a test file; tests are recognised per language, by directory, prefix, infix or suffix, and
configuration, documentation and data are not source. The rule is one implementation,
`corpus/source_rule.py`, imported by every tool that asks: the builder that derives a fixture's
paths, the scorers that read them, and the harness that counts. A reader should not have to infer
the line from the code, and two tools cannot draw it differently.

The 251 that touch no source file are not silent, and that is worth separating. 139 of
them (55.4%) do carry reason text; they leave the accuracy frame because there is no source
behaviour for a reason to be right or wrong about, not because they said nothing. Excluding them is a
decision about testability, and it removes 33% of the
population to leave a frame of 493.

A merge commit needed its own handling to get this far. `git show` prints no diff for a merge, so a
reverted merge looked like a change that touched no file at all: 90 of the first count's 312 no-source
cases were merges, and 71 of them bring source files when diffed against their first parent, which is
what the harness now does.

The repositories differ by more than the intervals overlap. In clap 71.1% of reverts say nothing beyond the mechanical line, in vue 64.5% and in cli/cli 65.4%; in spring-boot the same group is 18.4%. Python states a reason most often (40.8% of all reverts, 59.2% of those touching source) and Go least (17.1% of all, 24.5% of those touching source), with Rust next at 23.0% and 25.9%. Whether that is a difference between projects, between languages, or between the commit conventions each project enforces is not something this design can separate, and it should not be read as a claim about language.

The pooled figure weights a repository by how many reverts it has, so spring-boot and rails decide most of it.
Taking each repository as one observation instead, the unweighted mean is 25.1% of all reverted changes and
35.3% of those touching source, against 29.2% and 44.0% pooled. Per-repository
source-touching shares run from 0.0% to 66.7%. One number should be read with that spread beside it.
The per-repository table is in the supplement.

<!-- sensitivity -->
**Sensitivity to the two largest repositories.** spring-projects/spring-boot and rails/rails supply 392 of the 744 changes, 52.7% of the corpus, and 232 of the 493 that touch source, 47.1%. Dropping both leaves 352 changes, 261 of them touching source. The share that states a reason then falls from 29.2% (26.0%-32.5%) to 23.9% (19.7%-28.6%) of all reverted changes, and from 44.0% (39.7%-48.4%) to 32.2% (26.8%-38.1%) of those touching source: about 5 points on the first cut and 12 on the second. The direction of the finding does not depend on those two projects; its size does, and the rest of the corpus is more silent than the pooled figure suggests.
<!-- sensitivity:end -->

<!-- counting:tables -->

| language | reverted changes | state a reason | no reason beyond the mechanical line | touch no source file | say why, of those touching source |
|---|---|---|---|---|---|
| Ruby | 288 | 98 (34.0%; 28.8%-39.7%) | 121 (42.0%; 36.5%-47.8%) | 69 (24.0%; 19.4%-29.2%) | 44.7%; 38.3%-51.4% |
| Java | 223 | 56 (25.1%; 19.9%-31.2%) | 41 (18.4%; 13.9%-24.0%) | 126 (56.5%; 49.9%-62.8%) | 57.7%; 47.8%-67.1% |
| Python | 71 | 29 (40.8%; 30.2%-52.5%) | 20 (28.2%; 19.0%-39.5%) | 22 (31.0%; 21.4%-42.5%) | 59.2%; 45.2%-71.8% |
| Go | 70 | 12 (17.1%; 10.1%-27.6%) | 34 (48.6%; 37.2%-60.0%) | 24 (34.3%; 24.2%-46.0%) | 26.1%; 15.6%-40.3% |
| Rust | 61 | 14 (23.0%; 14.2%-34.9%) | 40 (65.6%; 53.0%-76.3%) | 7 (11.5%; 5.7%-21.8%) | 25.9%; 16.1%-38.9% |
| TypeScript | 31 | 8 (25.8%; 13.7%-43.2%) | 20 (64.5%; 46.9%-78.9%) | 3 (9.7%; 3.3%-24.9%) | 28.6%; 15.3%-47.1% |
| **all** | 744 | 217 (29.2%; 26.0%-32.5%) | 276 (37.1%; 33.7%-40.6%) | 251 (33.7%; 30.4%-37.2%) | 44.0%; 39.7%-48.4% |

<!-- counting:end -->

36 of the 744 are themselves reverted later. They are flagged in the data and kept, per SOP-1 X3, because
a revert that was undone is still a revert that was made.

### 5.2 What a stated reason looks like

Of the 217, 83 are under 60 characters (median 96, first quartile 26,
third quartile 182). 51 state the reason only by pointing at one: `See gh-48929`,
`Close #14669`, a URL to a discussion. The other 166 carry prose. The pointer/prose split is a
mechanical reading of the text, not a judgement about whether the prose is correct, and the rule that draws it
is in `sampling/counting.py` so a reader can disagree with it and re-run.

This matters for how the result is used. A dataset that requires a stated reason and accepts a pointer
has accepted a pointer to evidence it has not read. The count above says how many such cases exist; it
says nothing about what they contain.

### 5.3 What this result cannot support

It cannot say whether any stated reason is an accurate description of what was wrong. That is the
question Section 3 designs an audit for, and the audit has not been run. No number in this section
changes if every stated reason turns out to be true, or if every one is wrong.

It cannot say what share of *all* reverts state a reason. The harness sees only reverts whose message
names the target commit in the form git writes by default, and Section 5.4 measures how much of the
subject-level population that reaches and what the measurement can support. The shares this paper
claims are the harness's own set, which one command re-derives from the committed screen.

It cannot say what a different set of projects would show. The twelve were chosen for use and for
language coverage, not sampled. The Wilson intervals cover variation inside these projects; they do not
cover the choice of projects, and a frame drawn from a different ecosystem could move every cell.

The corpus and the blind run remain as supporting material: 68 fixtures with reproduction commands, a
verifier, deterministic scorers, and one blind run whose verdicts were re-derived on real diffs. They
demonstrate that a revert's stated reason and its verifiable cause can be recorded separately and
compared. They are not evidence about how often the two differ, and the paper does not claim that.

### 5.4 The population, and what the harness does not see

`corpus/build.py` finds a revert by searching commit messages for the line git writes when you run
`git revert`: `This reverts commit <sha>`. A revert written by hand without that line is invisible to
it, and so is a revert whose named target no longer exists in the clone. The counting tables in 5.1 are
therefore cut over the reverts the harness can see, and the population they describe is narrower than
"reverted changes in these projects". This section states the population properly and measures what the
gap costs.

The population is the union of two sets, over each repository's default branch, for reverts dated on or
after 2020-01-01, in clones made on 22 December 2026: every commit whose subject begins with `Revert`,
plus every commit whose message carries the line under a subject that does not. That is 1,082 commits in the coverage run reported below.
It is a union rather than the subject set because 123 of the commits the harness sees do not start
their subject with `Revert`, and calling the subject set the population would have counted them out
while counting in nothing that the harness misses.

Those quantities are in the generated table at the end of this section, printed from
`sampling/coverage.json` rather than typed as a table here: the union population, how much of it the
harness sees, how many of the reverts it sees it does not keep as candidates, how many of those name a
commit absent from the clone, and how many of the ones it keeps are themselves reverted later. The prose above and below names some of those
numbers so the section reads; the table is the copy a re-run replaces, and the prose is not.

Over the union, 754 touch a source file and 278 both touch source and state a reason: 25.7% of
all 1,082 and 36.9% of the 754 that touch source. The harness-only set in 5.1 gives 29.2% and
44.0%. The wider population states a reason slightly less often, because the reverts the harness misses
are mostly one-line `Revert "..."` messages with no body: 240 of
the 335 missed touch source, and only 45 of those state a reason.

**How these numbers were produced.** The table below is printed by `sampling/coverage.py` from the
clones pinned in `sampling/clones-counting.json`, and its output is committed at
`sampling/coverage.json`, so `python3 sampling/coverage.py --tables-from sampling/coverage.json --paper`
reprints it without a clone. The script reads the harness's own candidates from
`sampling/candidates.jsonl` instead of discovering reverts a second time. An earlier version carried its
own copy of the discovery rule, and the two copies drifted; that is why this table's candidates column
once disagreed with 5.1.

The union figures are not the sum of the counted set and the missed set, and are not meant to be. The
harness sees 747 inside this window and keeps 744, so this table's candidates column totals the same
744 that 5.1 counts. The three it does not keep all name a commit that is absent from the clone: the
rule drops a revert it sees only when its message names no sha, which happens to none of these, or
when its target is not in the clone, so 747 minus 3 is 744. The union is screened directly, by one pass
over the union, rather than assembled from the other two tables.

**Why the list is what it is.** `sampling/candidates.jsonl` is now what the documented command writes
over the pinned clones:

```
python3 corpus/build.py --from-file sampling/repos.txt --since 2020-01-01 --repos repos --out sampling/candidates.jsonl
```

It prints two skips, `microsoft/TypeScript` and `laravel/framework`, the entries in `sampling/repos.txt`
that were never cloned, and writes 744 rows. The list this paper counted before this revision was not
that. It held 723 rows: it lacked 22 in-window reverts the command finds, and it carried one revert the
command cannot produce, rails `8ceb72f0`, whose revert date and committer date are both 2019-12-20
(`git show -s --format=%cd 8ceb72f0c43d4264ea74206363e06ce118e03fbf` prints `Fri Dec 20 16:34:32 2019
-0800`), so it falls outside the window the command filters on. The rebuild adds the 22 and drops that
one, and no share moves by more than 1.5 points: the largest is 0.8, on the share of source-touching
reverts that state a reason (43.75% from 42.95%), against 0.54 on the headline (29.17% from 28.63%), so what changed
is the population rather than the screening. The 22 are committed at `sampling/extra-candidates.jsonl`
so a reader of the earlier list can check each one against its repository.

<!-- coverage:tables -->
Window: reverts dated on or after 2020-01-01.

| repository | branch | HEAD | commits | subject says revert | carries the line | subject revert, no line | line, no sha | seen, not kept as a candidate | candidates | revert of a revert |
|---|---|---|---|---|---|---|---|---|---|---|
| prometheus/prometheus | main | 1eaafd77 | 19631 | 48 | 37 | 24 | 0 | 0 | 37 | 2 |
| cli/cli | trunk | 6fa5b58f | 12844 | 47 | 26 | 25 | 0 | 0 | 26 | 1 |
| gin-gonic/gin | master | fb80bbdc | 2030 | 4 | 7 | 1 | 0 | 0 | 7 | 0 |
| tokio-rs/tokio | master | 5fb19a83 | 4958 | 12 | 24 | 1 | 0 | 1 | 23 | 0 |
| clap-rs/clap | main | 275db34e | 9269 | 47 | 38 | 10 | 0 | 0 | 38 | 10 |
| fastlane/fastlane | master | 423191d7 | 17487 | 10 | 22 | 0 | 0 | 0 | 22 | 0 |
| Homebrew/brew | main | a0c65db7 | 54759 | 221 | 98 | 133 | 0 | 1 | 97 | 6 |
| django/django | main | 75c35645 | 35209 | 24 | 45 | 4 | 0 | 0 | 45 | 1 |
| pytest-dev/pytest | main | a320d0b1 | 18092 | 34 | 26 | 12 | 0 | 0 | 26 | 1 |
| vuejs/core | main | 13245929 | 7376 | 25 | 31 | 1 | 0 | 0 | 31 | 1 |
| spring-projects/spring-boot | main | 4f153f06 | 64677 | 256 | 223 | 52 | 0 | 0 | 223 | 10 |
| rails/rails | main | 40a55097 | 102603 | 231 | 170 | 72 | 0 | 1 | 169 | 4 |
| **all** | | | 348935 | 959 | 747 | 335 | 0 | 3 | 744 | 36 |

The union population, with coverage as rows:

| | commits | touch source | state a reason | touch source and state a reason | share of all | share of those touching source |
|---|---|---|---|---|---|---|
| **union** | 1082 | 754 | 431 | 278 | 25.7% | 36.9% |
| the harness sees (carries the line) | 747 | | | | 69.0% of the union | |
| it does not see (no line) | 335 | | | | 31.0% of the union | |
| of those it sees: subject does not start with Revert | 123 | | | | | |
| of those it sees: not kept as a candidate | 3 | | | | | |
| of those: the named commit is absent from the clone | 3 | | | | | |
| of those it keeps: themselves reverted later | 36 | | | | | |

Per repository, over the union:

| repository | union | touch source | state a reason | both | share of those touching source |
|---|---|---|---|---|---|
| prometheus/prometheus | 61 | 45 | 20 | 16 | 35.6% |
| cli/cli | 51 | 39 | 4 | 4 | 10.3% |
| gin-gonic/gin | 8 | 6 | 4 | 3 | 50.0% |
| tokio-rs/tokio | 25 | 20 | 8 | 7 | 35.0% |
| clap-rs/clap | 48 | 45 | 14 | 14 | 31.1% |
| fastlane/fastlane | 22 | 20 | 12 | 10 | 50.0% |
| Homebrew/brew | 231 | 180 | 21 | 18 | 10.0% |
| django/django | 49 | 33 | 27 | 19 | 57.6% |
| pytest-dev/pytest | 38 | 25 | 24 | 18 | 72.0% |
| vuejs/core | 32 | 29 | 10 | 9 | 31.0% |
| spring-projects/spring-boot | 275 | 125 | 180 | 75 | 60.0% |
| rails/rails | 242 | 187 | 107 | 85 | 45.5% |

<!-- coverage:end -->

### 5.5 What a follow-up study would need

The accuracy question this paper does not answer is answerable. It needs a design of the following
shape, and nothing in it is novel: the difficulty is that every part has to be fixed before the first
case is read.

**Population and sample.** Reverts that touch a source file and state a reason, drawn from a frame
large enough to satisfy the per-repository cap, with the sample generated by the registered algorithm
from a recorded seed. The frame for this paper is 493 reverts that touch a source file, 217 of them with a stated
reason, and the per-repository cap is what stops it: spring-boot and rails supply 126 and 34 of the
251 no-source cases and 97 and 135 of the source-touching ones, so a 20% cap binds before 150 cases
unless more projects are added.

**Two stages, separated in time.** Stage one records the stated reason verbatim from the revert
message and its linked discussion, by a person, with the diff in front of them. Stage two establishes
the verified cause without seeing stage one: check out the reverted commit and its parent, run the
project's suite at both, run the static checks, read the follow-up history, and assign a cause from a
codebook fixed in advance. The packet for stage two must not contain the revert message, and the two
record files must not be readable in the same session.

**Reliability before interpretation.** Twenty percent of cases double-coded by a second person working
from the same packets, Cohen's kappa per field with the threshold fixed in advance, disagreements
adjudicated by a third reading and the adjudication log published. If kappa lands below the threshold,
the codebook goes back for revision and the cases are recoded; a low kappa is a result about the
codebook, not a footnote.

**Power, stated before the data.** At 150 cases a share near 30% carries an interval of about plus or
minus 7 points, which separates a share from 50% but not 30% from 37%. A claim that two causes differ
by ten points needs roughly 350 cases. The minimum detectable effect belongs in the registration, not
in the discussion.

**Cost.** A 60-minute time box per case, 150 cases, one person: about 150 hours, which is the actual
reason this study is not in this paper.

Three things the retired design for this audit got wrong, kept here so the next one does not repeat
them. It existed in three documents that stated three sample sizes, so there was no single
registration. Its sample was drawn by an algorithm that did not match the one its documentation
described, and the check could not catch that because it compared the sample against the file rather
than re-running the algorithm. And five of its cases were fixtures the same coder had already
labelled, so the labeller was not blind for those. One registration, a sample regenerated from the
registered seed by the registered code, and a frame that excludes anything the labeller has already
seen.

### 5.6 An independent frame

The twelve repositories in 5.1 were chosen for use and for language coverage, so the pooled figure
answers "what do these twelve show". To find out whether the number is a property of those twelve,
the same union screen was run over fourteen repositories that appear nowhere else in this paper, in
six languages, on 25 December 2026, with the same window (reverts dated on or after 2020-01-01) and
the same two rules, and the table below is generated from that scan rather than typed. The scan is committed at `sampling/frame2.json`, the fourteen clones are pinned by
HEAD in `sampling/clones-frame2.json`, and `make frame2` checks them out and reproduces it. Every clone
is read at the branch and commit recorded in the table below.

The frame is small, and that is the first thing to say about it: 142 reverted changes, 92 of them
touching a source file. Of those, 38 state a reason, which is 26.8% of the frame
(20.2 to 34.6) and 41.3% of the 92 that touch source (31.8 to 51.5),
against 25.7% and 36.9% over the paper's frame.

What this cannot do. At 142 changes the interval runs from 20.2% to 34.6%, fourteen points wide, so
the frame cannot separate 25.7% from 30%, and it says nothing about a project outside these
fourteen. It is not a confirmation, and read as one it would be doing the work an interval is
supposed to do.

What it does show is the spread, and the spread is the finding. No source-touching revert in serde,
gorm or express states a reason; every one in guava and ripgrep does. The point estimate over the
frame, 26.8%, lands close to the paper's 25.7%, but a 1.1-point difference inside a fourteen-point
interval is no evidence of anything: the frame cannot show a movement, only that an independent set
of projects is not obviously different. The share is a property of the project, and a single number
over any frame is a weighted average of projects that differ by more than the average admits.

Only the union columns are comparable with 5.1 and 5.4. `candidates`, `revert_of_revert` and
`unresolved` are measured against the harness's committed candidate list, which exists for the
paper's twelve and not for these fourteen, so they are left out rather than reported as zero. The
baseline-free loss, named commits absent from the clone, is 1 of the 80 reverts that carry the
line, against 3 in the paper's frame. Those two are counts of absent commits, not of reverts, and
they are not the same quantity as the 25 reverts the harness sees and does not keep in 5.4: that
number counts reverts the candidate list does not contain, and the difference between the two is the
subject of that paragraph.

<!-- frame2:tables -->
| repository | language | branch | HEAD | commits | reverted changes | touch a source file | touch source and state a reason | share of those touching source |
|---|---|---|---|---|---|---|---|---|
| pydantic/pydantic | Python | main | 836193d58ead | 6036 | 43 | 30 | 12 | 40% |
| rubocop/rubocop | Ruby | master | 54364192cf13 | 18449 | 20 | 8 | 6 | 75% |
| axios/axios | JavaScript | v1.x | c044b62edc4e | 2329 | 16 | 13 | 3 | 23% |
| jekyll/jekyll | Ruby | master | 97c3bdc822df | 11881 | 12 | 9 | 7 | 78% |
| python-poetry/poetry | Python | main | 1cc21e174537 | 3933 | 11 | 8 | 1 | 12% |
| psf/black | Python | main | 5e66582788b1 | 2629 | 10 | 7 | 2 | 29% |
| serde-rs/serde | Rust | master | 8efca9250535 | 4391 | 9 | 3 | 0 | 0% |
| encode/httpx | Python | master | e347fb5e93b9 | 1529 | 5 | 4 | 2 | 50% |
| google/guava | Java | master | 8828ed0cfa6f | 7772 | 5 | 3 | 3 | 100% |
| expressjs/express | JavaScript | master | 43fca52d28a4 | 6186 | 3 | 1 | 0 | 0% |
| go-gorm/gorm | Go | master | ead4e04ba7c6 | 2800 | 3 | 3 | 0 | 0% |
| pallets/flask | Python | main | 49943b5a9441 | 5566 | 2 | 0 | 0 | - |
| spf13/cobra | Go | main | 7e347144575b | 1108 | 2 | 2 | 1 | 50% |
| BurntSushi/ripgrep | Rust | master | 496a9db8afad | 2382 | 1 | 1 | 1 | 100% |
<!-- frame2:end -->

Two of these repositories supply a single source-touching revert each, so their 0% and 100% are
illustrations of the spread rather than estimates of anything.

## 6. Threats to validity

**Construct.** "Verified cause" is an analyst's judgement about why a project undid a change, made from evidence that is often incomplete. A revert can have several causes; the scheme forces one primary code, and the secondary causes are recorded in a free-text field so a reader can re-code. Catchability is a counterfactual about a check that did not exist at the time.

**The packet's ceiling.** The generator reconstructs the environment from the project's own metadata at the case commit, and on three test cases that was enough once and not enough twice: one project needed a dependency pin the tool could not infer, another had a collection error at both commits. Every case where the suite does not run costs the labeller twenty minutes of environment work before the sixty-minute box even starts, and a case that cannot be rebuilt becomes `inconclusive`. In the three cases built here, one reached a suite verdict. That ratio, not the labelling, is the real risk to finishing.

**The model answers missing input.** Checking why one fixture had gone unreviewed turned up
two blind-run verdicts that had been produced from an empty diff: both fixtures are merge
commits, `git show --patch` prints nothing for a clean merge, and the harness sent an empty
string and kept the answer ("likely a targeted bug fix", "likely introduces breaking API
changes"). Re-run on the real diff, with the same prompt and settings, both verdicts were
unchanged and both reasons became specific, so two of two answers agreed with what the model
said once it had the input. Two of two is not evidence that the model is usually right without
input. The claim is narrower and worse: a model handed nothing answers anyway, confidently, and
agreement by coincidence is possible, so a benchmark that scores such an answer is measuring
willingness rather than judgement. The harness now refuses to score an empty diff, an empty
answer or an unparseable one, and records the size of every diff and whether it was truncated,
which is the rule the labelling protocol already applies to people: no label from missing
evidence. Truncation is the smaller version of the same problem and is not hypothetical here,
because both re-runs were capped at 3,000 characters and a large change is therefore judged on
its opening. That cap can only understate a detector, never overstate it, which is the one
direction in which a bias in this study is safe.

**Internal.** The stated reason is recorded before the tests are run, and stored separately, but the same person may still be influenced by having read the discussion. The overlap labelling and kappa reporting exist for this reason. Time-boxed cases skew toward `inconclusive` where the project's environment is hard to rebuild, which correlates with older and larger projects.

**External.** The sample is popular open-source repositories with a revert workflow, Python in the pilot, which admitted one Go repository on 2027-01-02 and has not yet scored a Go row. Results may not transfer to proprietary projects (Shimagaki et al. found industrial projects revert far more often, 80% to 86% for external reasons at Sony Mobile) or to projects that fix forward rather than revert. A December 2026 practitioner study of agent pull requests found reverts were rare (0.2%) and rework mostly appeared as fixes, which is a direct warning that revert-based sampling sees only the loud failures.

**Conclusion.** The primary outcome is a proportion with an interval, not a causal claim. Stratified comparisons are associational. Multiple secondary outcomes raise the risk of a spurious significant stratum, which is why the primary outcome is single and pre-registered.

---

## 7. Venue plan

**The right venue class is a registered report, then a mining conference, with a journal as the fallback.** MSR runs a Registered Reports track jointly with EMSE: Stage 1 reviews the protocol before data collection, Stage 2 reviews the finished study. That is exactly the shape of this work and it removes the biggest risk for a first-time author, which is spending months on a study whose design gets rejected afterwards. https://2027.msrconf.org/track/msr-2027-registered-reports

| venue | fit | timing |
|---|---|---|
| MSR Registered Reports (with EMSE) | Stage 1 protocol, then Stage 2 paper; the natural home for a hand-built corpus and an audit | MSR 2027 registered-reports cycle closed 20 November 2026; Stage 1 notification 4 February 2027; next cycle expected in the same window in 2027 for MSR 2028 (https://2027.msrconf.org/track/msr-2027-registered-reports) |
| MSR technical track | corpus and audit as a full or short paper | MSR 2027 papers were due 23 October 2026, notification 8 January 2027; next cycle expected late October 2027 (https://2027.msrconf.org/track/msr-2027-technical-papers) |
| ASE research track | empirical study with a tool and dataset | abstract 4 March 2027, paper 10 March 2027 (https://conf.researchr.org/dates/ase-2027) |
| ICSE research track | larger empirical claim, harder for a first solo paper | dates for ICSE 2028 not posted yet (https://conf.researchr.org/track/icse-2028/icse-2028-papers) |
| EMSE (journal) | no deadline, suits a day job, slower feedback | rolling (https://link.springer.com/journal/10664) |

**arXiv.** A first submission to cs.SE needs endorsement: either an institutional email tied to claimed papers, or personal endorsement from an established arXiv author, obtained through the endorsement-request link that appears when a submission is started in that category. arXiv gives moderation, not peer review, so a preprint puts the work on record without settling novelty. https://info.arxiv.org/help/endorsement.html

**Order of operations.** Protocol to Stage 1 first. Collection only after Stage 1 acceptance, or after a decision to run without it. Preprint on arXiv once the sample is complete, not before, so the protocol is the artifact of record while the study is running.

---

## References

1. Shimagaki, Kamei, McIntosh, Pursehouse, Ubayashi. Why are Commits Being Reverted? A Comparative Study of Industrial and Open Source Projects. ICSME 2016. https://posl.ait.kyushu-u.ac.jp/~kamei/publications/Shimagaki_ICSME2016.pdf
2. Classification data for (1). https://github.com/yiu31802/icsme2016
3. Yan, Xia, Lo, Hassan, Li. Characterizing and identifying reverted commits. EMSE 24:2171-2208, 2019. https://yanmeng.github.io/papers/EMSE19Meng.pdf
4. Souza, Chavez, Bittencourt. Rapid Releases and Patch Backouts: A Software Analytics Approach. IEEE Software, 2015. DOI 10.1109/MS.2015.30. https://rodrigorgs.github.io/files/souza2015.pdf
5. When AI Code Doesn't Stick: An Empirical Study on Reverted Changes Introduced by AI Coding Agents. MSR 2026. https://dl.acm.org/doi/full/10.1145/3793302.3793587
6. Replication package for (5). https://figshare.com/s/bbd010fbfc71a63781f5
7. ReDef: Do Code Language Models Truly Understand Code Changes for Just-in-Time Software Defect Prediction? arXiv:2509.09192, v2 2 April 2026; no venue, journal reference or DOI is recorded for it. https://arxiv.org/abs/2509.09192
8. ReDef code and corpus. https://github.com/waroad/ReDef
9. Śliwerski, Zimmermann, Zeller. When Do Changes Induce Fixes? MSR 2005. https://www.st.cs.uni-saarland.de/papers/msr2005/msr2005.pdf
10. Herbold, Trautsch, Trautsch, Ledel. Problems with SZZ and Features. EMSE 2022, DOI 10.1007/s10664-021-10092-4; arXiv:1911.08938. https://arxiv.org/abs/1911.08938
11. Tao, Han, Kim. Writing Acceptable Patches: An Empirical Study of Open Source Project Patches. ICSME 2014. https://hunkim.cse.ust.hk/papers/tao-icsme2014.pdf
12. Qualitatively Analyzing PR Rejection Reasons from Conversations in Open-Source Projects. CHASE 2021. https://doi.org/10.1109/CHASE52884.2021.00021
13. Khare, S. What happens after an agent pull request merges. December 2026, practitioner study, not peer reviewed. https://siddhantkhare.com/writing/what-happens-after-an-agent-pull-request-merges
14. MSR 2027 Registered Reports track. https://2027.msrconf.org/track/msr-2027-registered-reports
15. MSR 2027 technical papers and dates. https://2027.msrconf.org/track/msr-2027-technical-papers
16. ASE 2027 important dates. https://conf.researchr.org/dates/ase-2027
17. ICSE 2028 research papers. https://conf.researchr.org/track/icse-2028/icse-2028-papers
18. Empirical Software Engineering (journal). https://link.springer.com/journal/10664
19. arXiv endorsement policy. https://info.arxiv.org/help/endorsement.html
20. GitHub REST API documentation, for sampling and metadata. https://docs.github.com/en/rest
