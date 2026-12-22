# Do projects know why they undid it?

## Stated reasons and verified causes for merged-then-reverted changes

**Status: protocol draft, revision 2, 20 December 2026. No results yet. Every result in Section 5 is a placeholder with its expected shape stated.**

**Scope of this study.** 150 reverted changes, one labeller, a 60 minute time box per case. This is a small study that stands on its own, not a preliminary version of a larger one. Section 3.9 states what that costs and what it does not change.

Author: Phanindra Sai Bollarapu (independent). Corpus: https://github.com/phanindrasai27/undone

---

## Abstract

*Context.* A change that passes review, passes CI, lands on the default branch, and is later reverted is a change the project itself declared wrong. Studies of why commits are reverted have built taxonomies of reasons from revert messages and review threads (Shimagaki et al., ICSME 2016; MSR 2026 for agent-authored code). Those taxonomies code what the project said, not what was true: the reason is read from the commit message, the pull request, or the issue, and is taken at face value. Revert-anchored defect datasets do the opposite, using the revert as a label and filtering out non-defects without reporting how often that happens (ReDef, FSE 2026).

*Question.* For changes that a project merged and then reverted with a stated reason, how often does the stated reason match the cause that can actually be verified from the code, the tests, and the linked discussion, and what fraction of these reverts were never defects at all?

*Method.* A hand-verified audit of 150 reverted changes sampled from popular open-source repositories. For each case a labeller records the stated reason from the revert and its linked discussion, then independently establishes the verified cause by checking out the reverted commit, running the project's test suite at the reverted commit and at its parent, running static checks, and reading the follow-up history. The two records are made blind to each other and compared.

*Analysis.* The primary outcome is the proportion of stated-reason reverts whose verified cause is not a defect, reported with a Wilson 95% interval. Secondary outcomes are a stated-reason by verified-cause contingency table, the catchability of each case by an automated check, and agreement between two labellers on an overlapping subsample.

*Contribution.* A measurement that the existing taxonomies assume and the existing datasets discard: whether the reason a project gives for undoing a change survives verification. The protocol, the coding scheme and the corpus are public before any result exists.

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

This is a complete study at n = 150. It answers the primary question with an interval that is wide enough to be honest and narrow enough to be useful, and it can be finished by one person in evenings.

It is not a preliminary version of a bigger study, and it should not be described as one. A later study with 300 or more cases and two coders would be a separate paper with its own protocol, its own sample and its own registration; the only thing it inherits is the codebook and the tooling, both of which are public precisely so that the second study does not rebuild them. If the larger study never happens, this one still stands.

What is fixed here and would stay fixed: the primary outcome, the two codebooks, the packet format, the exclusion rules. What changes with scale: the width of the interval, the number of strata that can be compared, and whether reliability can be measured rather than asserted.

## 4. Data availability

The corpus is public at https://github.com/phanindrasai27/undone under MIT: fixture metadata (commit hashes, subjects, paths, reproduction commands), the control set, the verifier, the deterministic scorers, and the harness that finds candidates. Code is not copied; only facts about public commits are stored. The audited sample, the two label files, the adjudication log and the analysis scripts will be released with the paper, and archived with a DOI at submission.

Ethics: public repositories only, no human subjects, no private data. Quoted revert messages are attributed to their public commit.

---

## 5. Results

*No results yet. Placeholders below state the expected shape, not values.*

**Table 1. Sample.** Cases screened, included, excluded by rule, by repository and language. Expected columns: repository, language, candidates found, stated-reason cases, mechanical-only cases, included, excluded (with rule id).

**Table 2. Stated reason by verified cause.** A 10 by 9 contingency table with row percentages and Wilson intervals on the diagonal cells of interest. Expected shape: a heavy diagonal if messages are reliable, a diffuse table if they are not.

**Table 3. Catchability.** Cases by catchable_by, with the share that a suite run, a static check, review, or nothing could have caught, and the interval on each.

**Table 4. Agreement.** Cohen's kappa per field on the overlap subsample, raw agreement, and the adjudication count.

**Table 5. Sensitivity.** Primary outcome recomputed with inconclusive and disputed cases counted as defects, and as non-defects.

---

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
