# Do projects know why they undid it?

## Stated reasons and verified causes for merged-then-reverted changes

**Status: results, revision 3, 22 December 2026. The primary result in Section 5.1 is measured, not projected. The accuracy audit designed in Section 3 has not been run, and Section 5.2 says what that leaves unmeasured.**

**Scope of this paper.** The primary result is a count over 723 reverted changes in twelve repositories, produced by `sampling/counting.py` with no label and no judgement about accuracy. The 68-case corpus and the blind run support it; they are not the paper's claim.

Author: Phanindra Sai Bollarapu (independent). Corpus: https://github.com/phanindrasai27/undone

---

## Abstract

*Context.* A change that passes review, passes CI, lands on the default branch, and is later reverted is a change the project itself declared wrong. Studies of why commits are reverted have built taxonomies of reasons from revert messages and review threads (Shimagaki et al., ICSME 2016; MSR 2026 for agent-authored code). Those taxonomies code what the project said, not what was true: the reason is read from the commit message, the pull request, or the issue, and is taken at face value. Revert-anchored defect datasets do the opposite, using the revert as a label and filtering out non-defects without reporting how often that happens (ReDef, FSE 2026).

*Question.* When a project merges a change and later reverts it, how often does the revert say anything about why, and how much of that population survives the filtering that a revert-derived defect dataset applies?

*Method.* Every revert in twelve widely used open-source repositories that names the commit it undoes is collected by the corpus harness: 723 changes across six languages. Each is sorted by a mechanical screen with three questions. Does the reverted commit touch a source file? Does the revert message say more than the line git generates? Is the author a bot? No label is written, no model reads a case, and nothing here depends on whether a stated reason is true.

*Result.* 181 of the 723 (25.0%, Wilson 95% CI 22.0-28.3) touch a source file and state a reason. 230 (31.8%, 28.5-35.3) touch a source file and say nothing beyond the mechanical line. 312 (43.2%, 39.6-46.8) touch no source file at all. Read among the 411 that touch source, the split is 44.0% (39.3-48.9) stating a reason against 56.0% saying nothing.

*Contribution.* The filter rate that revert-derived defect datasets apply and do not report. A dataset built by keeping source-touching reverts that state a reason keeps a quarter of the reverted changes its authors started from, and its description of itself does not say what happened to the other three quarters. Every number is printed by one command over public commits, so it can be re-run against any set of repositories.

*What this does not measure.* Whether the stated reasons are accurate. That needs the hand audit Section 3 designs, which has not been run; nothing above depends on it.

---

## 1. Introduction

Software projects undo their own work constantly. Between 1% and 5% of commits in the systems studied by Shimagaki et al. are eventually reverted, and 9.4% of Mozilla bug fixes were backed out in the rapid-release era (Souza et al., 2015). Every such revert is a change that passed the project's own gate and was later judged wrong.

The literature asks why. Shimagaki et al. manually classified 1,473 reverting commits into 13 reasons, and the categories include several that are not defects at all: wrong direction, temporary workaround, obsolete solution, unnecessary feature, refactoring, delivery process, and investigation. Their input was the revert message and the surrounding discussion, which means the taxonomy describes what developers wrote, not what the code did. The same is true of the newer taxonomy for agent-authored code (MSR 2026), which codes 500 reverting commits into 8 categories and 25 themes from commit messages, diffs and pull-request discussion.

Meanwhile a separate line of work treats the revert as ground truth and builds defect datasets from it (ReDef, FSE 2026), where non-defect reverts are removed by a filtering step so the remaining labels are clean. The filter is a means, not a finding: nobody reports what share of reverts it removes, or on what evidence.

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

*When AI Code Doesn't Stick: An Empirical Study on Reverted Changes Introduced by AI Coding Agents*, MSR 2026. 33,580 agent pull requests across five agents, 1,141 reverting commits in 893 pull requests, 500 commits coded by hand into 8 categories and 25 themes (overengineering side effects 22.33%, functional incorrectness 22.13%, code quality 17.71%, ambiguous 2.21%). Replication package public. The taxonomy again comes from the revert's own materials. https://dl.acm.org/doi/full/10.1145/3793302.3793587 and https://figshare.com/s/bbd010fbfc71a63781f5

### 2.2 Reverts used as labels

*ReDef: Do Code Language Models Truly Understand Code Changes for Just-in-Time Software Defect Prediction?*, FSE 2026. Builds a function-level defect corpus anchored on revert commits whose messages name the target hash, from 22 C/C++ projects: 3,164 defective and 10,268 clean modifications. Ambiguous and non-defect reverts are removed by a GPT-assisted triage with a three-vote rubric, and a 100-case manual audit reports 92 correct, 5 ambiguous, 3 wrong. The removal of non-defect reverts is documented as a step, without a reported rate over the population. https://arxiv.org/abs/2509.09192 and https://github.com/waroad/ReDef

Śliwerski, Zimmermann and Zeller, *When Do Changes Induce Fixes?*, MSR 2005. The origin of fix-inducing-change analysis, which links a change to the fix that later undoes it. https://www.st.cs.uni-saarland.de/papers/msr2005/msr2005.pdf

Herbold, Trautsch, Trautsch and Grabowski, *Problems with SZZ and Features*, EMSE 2022. Shows how much noise the standard SZZ labelling introduces, which is the reason revert-anchored labels are attractive in the first place. https://arxiv.org/abs/1911.08938

### 2.3 What is rejected before merge

Tao, Han and Kim, *Writing Acceptable Patches: An Empirical Study of Open Source Project Patches*, ICSME 2014. Codes the reasons patches are rejected before merge, the taxonomy that Shimagaki et al. later extended to reverts. https://hunkim.cse.ust.hk/papers/tao-icsme2014.pdf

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

The frame is public GitHub repositories that use a revert workflow with the standard revert body, are large enough to have a real review and CI gate, and span more than one language and era. The pilot corpus (68 reverted changes, 11 repositories) fixes the format but is too small to answer the question, and is used only to design the protocol.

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

**Pre-registration.** The primary outcome, the codebook, the sampling frame and the analysis are fixed in this document and in the SOPs before collection. Deviations are logged in a `deviations.md` with date, reason and effect.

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

This is a complete study at n = 150. It answers the primary question with an interval that is wide enough to be honest and narrow enough to be useful, and it can be finished by one person in evenings.

It is not a preliminary version of a bigger study, and it should not be described as one. A later study with 300 or more cases and two coders would be a separate paper with its own protocol, its own sample and its own registration; the only thing it inherits is the codebook and the tooling, both of which are public precisely so that the second study does not rebuild them. If the larger study never happens, this one still stands.

What is fixed here and would stay fixed: the primary outcome, the two codebooks, the packet format, the exclusion rules. What changes with scale: the width of the interval, the number of strata that can be compared, and whether reliability can be measured rather than asserted.

## 4. Data availability

The corpus is public at https://github.com/phanindrasai27/undone under MIT: fixture metadata (commit hashes, subjects, paths, reproduction commands), the control set, the verifier, the deterministic scorers, and the harness that finds candidates. Code is not copied; only facts about public commits are stored. The audited sample, the two label files, the adjudication log and the analysis scripts will be released with the paper, and archived with a DOI at submission.

Ethics: public repositories only, no human subjects, no private data. Quoted revert messages are attributed to their public commit.

---

## 5. Results

### 5.1 The counting result

Twelve repositories supply 723 reverted changes: spring-projects/spring-boot, rails/rails, Homebrew/brew,
clap-rs/clap, prometheus/prometheus, django/django, vuejs/core, cli/cli, pytest-dev/pytest,
tokio-rs/tokio, fastlane/fastlane and gin-gonic/gin, in Ruby, Java, Go, Python, Rust and TypeScript.
Each one names the commit it undoes and passes the discovery rules in Section 3.3. Two repositories
named in `sampling/repos.csv` are not in the count: microsoft/TypeScript did not clone inside the time
box and laravel/framework's candidate scan did not finish. The screen asks three questions of each
change, all answerable from the commit and its diff.

| | count | share of 723 (Wilson 95%) |
|---|---|---|
| touch a source file and state a reason | 181 | 25.0% (22.0-28.3) |
| touch a source file, no reason beyond the mechanical line | 230 | 31.8% (28.5-35.3) |
| touch no source file | 312 | 43.2% (39.6-46.8) |
| authored by a bot | 0 | 0.0% (0.0-0.5) |

**The filter rate.** A quarter of reverted changes say why they were undone, and a third say nothing at
all. Among the 411 that touch a source file, the group a revert-derived defect dataset has to draw from,
44.0% (39.3-48.9) state a reason and 56.0% do not. This is the quantity that ReDef's filtering step
removes and its write-up does not report: a dataset built from source-touching reverts that state a
reason keeps 181 of 723 changes, and nothing in its description tells a reader what happened to the
other 542.

The 312 that touch no source file are not silent, and that is worth separating. 214 of them (68.6%) do
carry reason text; they leave the accuracy frame because there is no source behaviour for a reason to be
right or wrong about, not because they said nothing. Excluding them is a decision about testability, and
it removes 43% of the population to leave a frame of 411.

The repositories differ by more than the intervals overlap. In clap, vue and cli/cli, roughly two thirds
of reverts say nothing beyond the mechanical line; in spring-boot the same group is 15.8%. Python states
a reason most often (44.4% of all reverts, 66.7% of those touching source) and Rust least (23.0% of all,
25.9% of those touching source). Whether that is a difference between projects, between languages, or
between the commit conventions each project enforces is not something this design can separate, and it
should not be read as a claim about language.

<!-- counting:tables -->

| repository | reverted changes | state a reason | no reason beyond the mechanical line | touch no source file | say why, of those touching source |
|---|---|---|---|---|---|
| spring-projects/spring-boot | 222 | 50 (22.5%; 17.5%-28.5%) | 35 (15.8%; 11.6%-21.1%) | 137 (61.7%; 55.2%-67.9%) | 58.8%; 48.2%-68.7% |
| rails/rails | 158 | 42 (26.6%; 20.3%-34.0%) | 36 (22.8%; 16.9%-29.9%) | 80 (50.6%; 42.9%-58.3%) | 53.8%; 42.9%-64.5% |
| Homebrew/brew | 96 | 20 (20.8%; 13.9%-30.0%) | 40 (41.7%; 32.3%-51.7%) | 36 (37.5%; 28.5%-47.5%) | 33.3%; 22.7%-45.9% |
| clap-rs/clap | 38 | 8 (21.1%; 11.1%-36.3%) | 27 (71.1%; 55.2%-83.0%) | 3 (7.9%; 2.7%-20.8%) | 22.9%; 12.1%-39.0% |
| django/django | 37 | 15 (40.5%; 26.3%-56.5%) | 9 (24.3%; 13.4%-40.1%) | 13 (35.1%; 21.8%-51.2%) | 62.5%; 42.7%-78.8% |
| prometheus/prometheus | 37 | 11 (29.7%; 17.5%-45.8%) | 16 (43.2%; 28.7%-59.1%) | 10 (27.0%; 15.4%-43.0%) | 40.7%; 24.5%-59.3% |
| vuejs/core | 31 | 8 (25.8%; 13.7%-43.2%) | 20 (64.5%; 46.9%-78.9%) | 3 (9.7%; 3.3%-24.9%) | 28.6%; 15.3%-47.1% |
| cli/cli | 26 | 3 (11.5%; 4.0%-29.0%) | 16 (61.5%; 42.5%-77.6%) | 7 (26.9%; 13.7%-46.1%) | 15.8%; 5.5%-37.6% |
| pytest-dev/pytest | 26 | 13 (50.0%; 32.1%-67.9%) | 5 (19.2%; 8.5%-37.9%) | 8 (30.8%; 16.5%-50.0%) | 72.2%; 49.1%-87.5% |
| tokio-rs/tokio | 23 | 6 (26.1%; 12.5%-46.5%) | 13 (56.5%; 36.8%-74.4%) | 4 (17.4%; 7.0%-37.1%) | 31.6%; 15.4%-54.0% |
| fastlane/fastlane | 22 | 5 (22.7%; 10.1%-43.4%) | 10 (45.5%; 26.9%-65.3%) | 7 (31.8%; 16.4%-52.7%) | 33.3%; 15.2%-58.3% |
| gin-gonic/gin | 7 | 0 (0.0%; 0.0%-35.4%) | 3 (42.9%; 15.8%-75.0%) | 4 (57.1%; 25.0%-84.2%) | 0.0%; 0.0%-56.1% |
| **all** | 723 | 181 (25.0%; 22.0%-28.3%) | 230 (31.8%; 28.5%-35.3%) | 312 (43.2%; 39.6%-46.8%) | 44.0%; 39.3%-48.9% |

| language | reverted changes | state a reason | no reason beyond the mechanical line | touch no source file | say why, of those touching source |
|---|---|---|---|---|---|
| Ruby | 276 | 67 (24.3%; 19.6%-29.7%) | 86 (31.2%; 26.0%-36.9%) | 123 (44.6%; 38.8%-50.5%) | 43.8%; 36.2%-51.7% |
| Java | 222 | 50 (22.5%; 17.5%-28.5%) | 35 (15.8%; 11.6%-21.1%) | 137 (61.7%; 55.2%-67.9%) | 58.8%; 48.2%-68.7% |
| Go | 70 | 14 (20.0%; 12.3%-30.8%) | 35 (50.0%; 38.6%-61.4%) | 21 (30.0%; 20.5%-41.5%) | 28.6%; 17.8%-42.4% |
| Python | 63 | 28 (44.4%; 32.8%-56.7%) | 14 (22.2%; 13.7%-33.9%) | 21 (33.3%; 22.9%-45.6%) | 66.7%; 51.6%-79.0% |
| Rust | 61 | 14 (23.0%; 14.2%-34.9%) | 40 (65.6%; 53.0%-76.3%) | 7 (11.5%; 5.7%-21.8%) | 25.9%; 16.1%-38.9% |
| TypeScript | 31 | 8 (25.8%; 13.7%-43.2%) | 20 (64.5%; 46.9%-78.9%) | 3 (9.7%; 3.3%-24.9%) | 28.6%; 15.3%-47.1% |
| **all** | 723 | 181 (25.0%; 22.0%-28.3%) | 230 (31.8%; 28.5%-35.3%) | 312 (43.2%; 39.6%-46.8%) | 44.0%; 39.3%-48.9% |

<!-- counting:end -->

36 of the 723 are themselves reverted later. They are flagged in the data and kept, per SOP-1 X3, because
a revert that was undone is still a revert that was made.

### 5.2 What a stated reason looks like

Of the 181, 74 are under 60 characters (median 78, first quartile 38, third quartile 162). 38 state the
reason only by pointing at one: `See gh-48929`, `Close #14669`, a URL to a discussion. The other 143
carry prose. The pointer/prose split is a mechanical reading of the text, not a judgement about whether
the prose is correct, and the rule that draws it is in `sampling/counting.py` so a reader can disagree
with it and re-run.

This matters for how the result is used. A dataset that requires a stated reason and accepts a pointer
has accepted a pointer to evidence it has not read. The count above says how many such cases exist; it
says nothing about what they contain.

### 5.3 What this result cannot support

It cannot say whether any stated reason is an accurate description of what was wrong. That is the
question Section 3 designs an audit for, and the audit has not been run. No number in this section
changes if every stated reason turns out to be true, or if every one is wrong.

It cannot say what share of *all* reverts state a reason. The harness sees only reverts whose message
names the target commit in the form git writes by default, and one in three commits whose subject says
`Revert` does not carry that line. Section 5.4 measures what that costs: over the wider population of
959 subject-reverts the shares are 26.7% of all and 39.1% of those touching source, against 25.0% and
44.0% over the harness's own set. The wider population is the better denominator and the difference is
small, so the finding survives, but any future use of these numbers should quote the population it
belongs to.

It cannot say what a different set of projects would show. The twelve were chosen for use and for
language coverage, not sampled. The Wilson intervals cover variation inside these projects; they do not
cover the choice of projects, and a frame drawn from a different ecosystem could move every cell.

The corpus and the blind run remain as supporting material: 68 fixtures with reproduction commands, a
verifier, deterministic scorers, and one blind run whose verdicts were re-derived on real diffs. They
demonstrate that a revert's stated reason and its verifiable cause can be recorded separately and
compared. They are not evidence about how often the two differ, and the paper does not claim that.

### 5.4 What the harness does not see

`corpus/build.py` finds a revert by searching commit messages for the line git writes when you run
`git revert`: `This reverts commit <sha>`. A revert written by hand without that line is invisible to
it, and so is a revert whose named target no longer exists in the clone. The counting result above is
therefore a count over the reverts the harness can see, and how much it misses had never been measured.

It is measured now, by `sampling/coverage.py`, over the population the counting result describes:
commits on each repository's default branch whose subject begins with `Revert`, dated on or after
2020-01-01, in clones made on 22 December 2026. Each clone's branch, HEAD and commit count are printed
with its row so the population is checkable.

The three ways a revert can fall out fail differently, so they are counted separately.

| | count | share |
|---|---|---|
| commits whose subject begins with `Revert` | 959 | |
| carry the `This reverts commit` line, so the harness sees them | 747 | 77.9% of the 959 |
| subject says `Revert`, no such line, invisible to the harness | 335 | 34.9% of the 959 |
| the line names nothing that parses as a sha | 0 | |
| the line names a target that is not in the clone | 3 | 0.4% of the 747 |
| resolve to a candidate, which is what the harness keeps | 744 | 99.6% of the 747 |
| of those, a revert a later commit undoes | 36 | 4.8% of the 744, flagged not dropped |

One in three commits whose subject says `Revert` does not carry the line, and the harness never sees
it. The other two losses are negligible: nothing failed to parse, and three named targets were absent.

The lost third is not a random third. It touches source files more often than the seen set (237 of
335, 70.7%) and states a reason far less often: 43 of those 237 (18.1%), against 44.0% among the
source-touching reverts the harness keeps. Most of the loss is a one-line `Revert "..."` with no body,
which is the same shape as the mechanical-only reverts the screen already counts.

That matters for the headline, and the answer is that it barely moves. Over all 959 subject-reverts,
256 touch a source file and state a reason: 26.7% of the 959, and 39.1% of the 654 that touch source.
The harness-only figures in Section 5.1 were 25.0% and 44.0%. The wider population states a reason
slightly more often overall and slightly less often among the source-touching, because it holds more
reverts that touch source and say nothing.

<!-- coverage:tables -->

Window: reverts dated on or after 2020-01-01.

| repository | branch | HEAD | commits | subject says revert | carries the line | subject revert, no line | line, no sha | line, target not in clone | candidates | revert of a revert |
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

Over every commit whose subject says Revert, seen or not:

| repository | subject reverts | touch source | state a reason | touch source and state a reason | of those touching source, state a reason |
|---|---|---|---|---|---|
| prometheus/prometheus | 48 | 34 | 10 | 8 | 23.5% |
| cli/cli | 47 | 36 | 3 | 3 | 8.3% |
| gin-gonic/gin | 4 | 3 | 0 | 0 | 0.0% |
| tokio-rs/tokio | 12 | 8 | 4 | 3 | 37.5% |
| clap-rs/clap | 47 | 44 | 13 | 13 | 29.5% |
| fastlane/fastlane | 10 | 10 | 0 | 0 | 0.0% |
| Homebrew/brew | 221 | 171 | 33 | 29 | 17.0% |
| django/django | 24 | 13 | 12 | 6 | 46.2% |
| pytest-dev/pytest | 34 | 21 | 21 | 15 | 71.4% |
| vuejs/core | 25 | 23 | 7 | 7 | 30.4% |
| spring-projects/spring-boot | 256 | 112 | 174 | 72 | 64.3% |
| rails/rails | 231 | 179 | 127 | 100 | 55.9% |
| **all** | 959 | 654 | 404 | 256 | 39.1% |

<!-- coverage:end -->

### 5.5 What a follow-up study would need

### 5.5 What a follow-up study would need

The accuracy question this paper does not answer is answerable. It needs a design of the following
shape, and nothing in it is novel: the difficulty is that every part has to be fixed before the first
case is read.

**Population and sample.** Reverts that touch a source file and state a reason, drawn from a frame
large enough to satisfy the per-repository cap, with the sample generated by the registered algorithm
from a recorded seed. The frame for this paper is 654 such reverts across twelve projects, and the cap
is what stops it: the twelve supply 959 subject-reverts in total, and a 20% per-repository cap binds
long before 150 cases unless more projects are added.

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

**External.** The sample is popular open-source repositories with a revert workflow, Python only in the pilot. Results may not transfer to proprietary projects (Shimagaki et al. found industrial projects revert far more often, 80% to 86% for external reasons at Sony Mobile) or to projects that fix forward rather than revert. A December 2026 practitioner study of agent pull requests found reverts were rare (0.2%) and rework mostly appeared as fixes, which is a direct warning that revert-based sampling sees only the loud failures.

**Conclusion.** The primary outcome is a proportion with an interval, not a causal claim. Stratified comparisons are associational. Multiple secondary outcomes raise the risk of a spurious significant stratum, which is why the primary outcome is single and pre-registered.

---

## 7. Venue plan

**The right venue class is a registered report, then a mining conference, with a journal as the fallback.** MSR runs a Registered Reports track jointly with EMSE: Stage 1 reviews the protocol before data collection, Stage 2 reviews the finished study. That is exactly the shape of this work and it removes the biggest risk for a first-time author, which is spending months on a study whose design gets rejected afterwards. https://2027.msrconf.org/track/msr-2027-registered-reports

| venue | fit | timing |
|---|---|---|
| MSR Registered Reports (with EMSE) | Stage 1 protocol, then Stage 2 paper; the natural home for a hand-built corpus and an audit | MSR 2027 cycle closed in October 2026; the next cycle is expected in the same window in 2027 for MSR 2028 |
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
4. Souza, Chavez, Ferreira, Figueiredo. Rapid Releases and Patch Backouts: A Software Analytics Approach. IEEE Software, 2015. https://rodrigorgs.github.io/files/souza2015.pdf
5. When AI Code Doesn't Stick: An Empirical Study on Reverted Changes Introduced by AI Coding Agents. MSR 2026. https://dl.acm.org/doi/full/10.1145/3793302.3793587
6. Replication package for (5). https://figshare.com/s/bbd010fbfc71a63781f5
7. ReDef: Do Code Language Models Truly Understand Code Changes for Just-in-Time Software Defect Prediction? FSE 2026; arXiv:2509.09192. https://arxiv.org/abs/2509.09192
8. ReDef code and corpus. https://github.com/waroad/ReDef
9. Śliwerski, Zimmermann, Zeller. When Do Changes Induce Fixes? MSR 2005. https://www.st.cs.uni-saarland.de/papers/msr2005/msr2005.pdf
10. Herbold, Trautsch, Trautsch, Grabowski. Problems with SZZ and Features. EMSE 2022; arXiv:1911.08938. https://arxiv.org/abs/1911.08938
11. Tao, Han, Kim. Writing Acceptable Patches: An Empirical Study of Open Source Project Patches. ICSME 2014. https://hunkim.cse.ust.hk/papers/tao-icsme2014.pdf
12. Qualitatively Analyzing PR Rejection Reasons from Conversations in Open-Source Projects. CHASE 2021. https://doi.org/10.1109/CHASE52884.2021.00021
13. Khare, S. What happens after an agent pull request merges. December 2026, practitioner study, not peer reviewed. https://siddhantkhare.com/writing/what-happens-after-an-agent-pull-request-merges
14. CR-Bench: Evaluating the Real-World Utility of AI Code Review Agents. arXiv:2603.11078, 2026. https://arxiv.org/abs/2603.11078
15. Luo, Hariri, Eloussi, Marinov. An Empirical Analysis of Flaky Tests. FSE 2014. https://mir.cs.illinois.edu/lamyaa/publications/fse14.pdf
16. MSR 2027 Registered Reports track. https://2027.msrconf.org/track/msr-2027-registered-reports
17. MSR 2027 technical papers and dates. https://2027.msrconf.org/track/msr-2027-technical-papers
18. ASE 2027 important dates. https://conf.researchr.org/dates/ase-2027
19. ICSE 2028 research papers. https://conf.researchr.org/track/icse-2028/icse-2028-papers
20. Empirical Software Engineering (journal). https://link.springer.com/journal/10664
21. arXiv endorsement policy. https://info.arxiv.org/help/endorsement.html
22. GitHub REST API documentation, for sampling and metadata. https://docs.github.com/en/rest
