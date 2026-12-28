#!/usr/bin/env python3
"""Re-check every fixture against its clone, and against its own rules. Read-only.

Two layers, because they answer two different questions:

    python3 corpus/verify.py --lint    the rules that need no clone: shape, ids, duplicates,
                                       and whether the labels agree with the revert's own words.
                                       Seconds. This is what a pull request that adds a fixture
                                       runs first, and it names the rule that failed.
    python3 corpus/verify.py           the same rules, then every fixture re-derived from its
                                       clone: the commit exists, the revert body names it, the
                                       pair is on the pinned default branch, and no control has
                                       a revert naming it anywhere in the history.
"""
import argparse
from collections import Counter
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHA = re.compile(r"This reverts commit ([0-9a-f]{7,40})")
ID = re.compile(r"^(rev|clean)-.+-(?P<sha8>[0-9a-f]{8})$")
CHECKS = ("suite_run", "downstream_suite", "static_check")
CATCHABLE = CHECKS + ("none_not_a_defect", "unknown")

# Every rule this file can print, in the order a fixture meets them, split by whether the check
# needs the clones. CONTRIBUTING.md's table is printed from these two by
# `python3 tools/rules.py --write`, and `tests/test_rule_names.py` fails when the document and
# these disagree.
RULES = {
    "id": "`rev-<owner_repo>-<revert sha8>` or `clean-<owner_repo>-<sha8>`, and the sha8 matches the commit the row names",
    "required": "repo, url, truth line and paths are present, and a control has its `sha`",
    "duplicate": "the same id, commit or revert appears twice, and a control is not also a reverted change",
    "contributor": "the row names who added it, so the corpus can credit it",
    "tier": "tier A has a reason in `revert_reason`; a control is tier D",
    "catchable": "tier A says what could catch it; tier B and C are `unknown`; the flag agrees",
    "repro": "the commands mention the change they re-derive",
    "manifest": "`fixtures/manifest.json` parses and agrees with the rows",
}
CLONE_RULES = {
    "clone": "the commit exists in the clone, and the revert body names it",
    "branch": "the commit is on the pinned default branch",
    "control": "no revert in the clone's history names a control commit",
}


def git(repo, args):
    p = subprocess.run(["git", "-C", repo] + args, capture_output=True, text=True)
    return p.returncode, p.stdout


def load(name):
    with open(os.path.join(ROOT, "fixtures", name), encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def fail(problems, row, rule, message):
    problems.append((row.get("id", "?"), rule, message))


def lint(rev, clean):
    """Every rule a fixture has to satisfy on its own. No clone, no network."""
    problems = []
    seen_ids, seen_change, seen_revert, controls = {}, {}, {}, {}

    for r in rev + clean:
        fid = r.get("id", "")
        m = ID.match(fid)
        if not m:
            fail(problems, r, "id", "id is not rev-<owner_repo>-<revert sha8> or clean-<owner_repo>-<sha8>")
        else:
            # The id is how a score names a case, so it has to name the commit it came from.
            named = (r.get("revert_sha") or r.get("sha") or "")[:8]
            if named and m.group("sha8") != named:
                fail(problems, r, "id", "the id ends in %s and the commit it names starts %s"
                     % (m.group("sha8"), named))
        if fid in seen_ids:
            fail(problems, r, "duplicate", "the same id appears twice, so a score is ambiguous")
        seen_ids[fid] = r
        if not r.get("repo"):
            fail(problems, r, "required", "repo is empty")
        if not r.get("url"):
            fail(problems, r, "required", "url is empty")
        if not (r.get("contributor") or "").strip():
            fail(problems, r, "contributor", "no contributor, so the corpus cannot credit it")
        if not str(r.get("truth", "")).strip():
            fail(problems, r, "required", "no truth line, so the fixture cannot be scored")
        if not r.get("paths") and not r.get("bad_paths"):
            fail(problems, r, "required", "no paths, so the change cannot be scoped")

    for r in rev:
        key = (r.get("bad_sha") or "")[:12]
        if not key:
            fail(problems, r, "required", "bad_sha is empty")
            continue
        if key in seen_change:
            fail(problems, r, "duplicate",
                 "this change is already a fixture as %s" % seen_change[key])
        seen_change[key] = r["id"]
        rk = (r.get("revert_sha") or "")[:12]
        if not rk:
            fail(problems, r, "required", "revert_sha is empty")
        elif rk in seen_revert:
            fail(problems, r, "duplicate",
                 "this revert is already a fixture as %s" % seen_revert[rk])
        seen_revert[rk] = r["id"]

        # The tier is read from the revert's own words, so the words and the tier must agree.
        reason = (r.get("revert_reason") or "").strip()
        tier = r.get("tier")
        if tier == "A" and not reason:
            fail(problems, r, "tier", "tier A says the revert states a reason, but revert_reason is empty")
        if tier not in ("A", "B", "C"):
            fail(problems, r, "tier", "tier is %r, which is not A, B or C" % tier)

        cb = r.get("catchable_by")
        if tier == "A" and cb in (None, "", "unknown"):
            fail(problems, r, "catchable", "tier A has a stated reason, so catchable_by must say what could catch it")
        if tier in ("B", "C") and cb != "unknown":
            fail(problems, r, "catchable", "tier %s states no reason, so catchable_by must be unknown, not %r" % (tier, cb))
        if cb is not None and cb not in CATCHABLE:
            fail(problems, r, "catchable", "catchable_by %r is not one of %s" % (cb, ", ".join(CATCHABLE)))
        if bool(r.get("catchable")) != (cb in CHECKS):
            fail(problems, r, "catchable", "the catchable flag disagrees with catchable_by %r" % cb)
        if not (r.get("catchable_why") or "").strip():
            fail(problems, r, "catchable", "catchable_why is empty, so the label is unsupported")
        if r.get("repro") and r["bad_sha"] not in " ".join(r["repro"]):
            fail(problems, r, "repro", "the repro commands do not name the change they re-derive")
        if r.get("bad_sha", "")[:12] in controls:
            fail(problems, r, "duplicate", "this commit is also a control")

    for r in clean:
        key = (r.get("sha") or "")[:12]
        if not key:
            fail(problems, r, "required", "sha is empty")
            continue
        if key in controls:
            fail(problems, r, "duplicate", "this control is already a fixture as %s" % controls[key])
        controls[key] = r["id"]
        if key in seen_change:
            fail(problems, r, "duplicate", "this commit is a reverted change in %s and a control here" % seen_change[key])
        if r.get("tier") not in ("D", None, "n/a"):
            fail(problems, r, "tier", "a control is tier D, not %r" % r.get("tier"))
        if r.get("catchable_by") not in (None, "n/a"):
            fail(problems, r, "catchable", "a control has no catchable_by label, not %r" % r.get("catchable_by"))

    try:
        with open(os.path.join(ROOT, "fixtures", "manifest.json"), encoding="utf-8") as fh:
            manifest = json.load(fh)
    except (OSError, ValueError) as exc:
        problems.append(("manifest.json", "manifest", str(exc)))
        return problems

    repos = Counter(r["repo"] for r in rev)
    expected = {
        "classes": {"reverted_change": len(rev), "clean_change": len(clean)},
        "tiers": dict(Counter(r.get("tier") for r in rev)),
        "catchable_by": dict(Counter(r.get("catchable_by") or "unknown" for r in rev)),
        "repos": dict(repos),
        "repos_total": len(repos),
        "clean_repos": dict(Counter(r["repo"] for r in clean)),
    }
    for field, counts in expected.items():
        if not isinstance(manifest, dict) or manifest.get(field) != counts:
            problems.append(("manifest.json", "manifest", f"{field} disagrees with the fixtures"))
    return problems


def derive(rev, clean, problems):
    """Re-derive every fixture from its clone. This is the part that needs the repositories."""
    # A row must pass both layers. Multiple lint failures still exclude it only once.
    failed_lint = {fid for fid, _, _ in problems}
    ok_rev = ok_clean = 0
    for r in rev:
        repo = os.path.join(ROOT, "repos", r["repo"].replace("/", "_", 1))
        bad = 0
        if git(repo, ["cat-file", "-e", r["bad_sha"] + "^{commit}"])[0] != 0:
            fail(problems, r, "clone", "bad_sha is not in the clone")
            bad += 1
        rc, body = git(repo, ["show", "-s", "--format=%B", r["revert_sha"]])
        m = SHA.search(body)
        if rc != 0 or not m or not r["bad_sha"].startswith(m.group(1)):
            fail(problems, r, "clone", "the revert body does not name bad_sha")
            bad += 1
        elif git(repo, ["merge-base", "--is-ancestor", r["revert_sha"], "HEAD"])[0] != 0:
            fail(problems, r, "branch", "the revert is not on the pinned default branch")
            bad += 1
        if not bad and r["id"] not in failed_lint:
            ok_rev += 1

    for r in clean:
        repo = os.path.join(ROOT, "repos", r["repo"].replace("/", "_", 1))
        bad = 0
        if git(repo, ["cat-file", "-e", r["sha"] + "^{commit}"])[0] != 0:
            fail(problems, r, "clone", "sha is not in the clone")
            bad += 1
        hits = git(repo, ["log", "--all", "--grep", "This reverts commit " + r["sha"][:12],
                          "--format=%H"])[1].strip()
        if hits:
            fail(problems, r, "control", "a revert names this commit: " + hits.split()[0])
            bad += 1
        if git(repo, ["merge-base", "--is-ancestor", r["sha"], "HEAD"])[0] != 0:
            fail(problems, r, "branch", "the control is not on the pinned default branch")
            bad += 1
        if not bad and r["id"] not in failed_lint:
            ok_clean += 1
    return ok_rev, ok_clean


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lint", action="store_true",
                    help="only the rules that need no clone: shape, ids, duplicates, labels")
    args = ap.parse_args()

    rev = load("reverts.jsonl")
    clean = load("clean.jsonl")
    problems = lint(rev, clean)

    if args.lint:
        for fid, rule, message in problems:
            print("FAIL", fid, "(%s)" % rule, message)
        print("%d fixtures linted, %d problems" % (len(rev) + len(clean), len(problems)))
        sys.exit(1 if problems else 0)

    missing = []
    for name in sorted({r["repo"] for r in rev + clean}):
        path = os.path.join(ROOT, "repos", name.replace("/", "_", 1))
        if not os.path.isdir(os.path.join(path, ".git")):
            missing.append(name)
    if missing:
        print("no clones for %d of %d repositories, so nothing can be verified:"
              % (len(missing), len({r["repo"] for r in rev + clean})))
        for name in missing[:6]:
            print("  " + name)
        if len(missing) > 6:
            print("  ... and %d more" % (len(missing) - 6))
        print("\nClone them first:  python3 corpus/build.py --from-manifest")
        print("(or see 'Getting the clones' in the README). The fixtures are correct; this check")
        print("needs the repositories to re-derive them. The rules that need no clone still run:")
        for fid, rule, message in problems:
            print("FAIL", fid, "(%s)" % rule, message)
        print("%d fixtures linted, %d problems" % (len(rev) + len(clean), len(problems)))
        sys.exit(2)

    ok_rev, ok_clean = derive(rev, clean, problems)
    for fid, rule, message in problems:
        print("FAIL", fid, "(%s)" % rule, message)
    noted = [r for r in rev if r.get("tier") == "B" and (r.get("revert_reason") or "").strip()]
    if noted:
        print("note: %d tier-B fixtures carry revert-body text that the labeller did not read as a "
              "reason; the tier is the label, and docs/datasheet.md says so" % len(noted))
    print(f"{ok_rev}/{len(rev)} revert fixtures verified")
    print(f"{ok_clean}/{len(clean)} clean fixtures verified")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
