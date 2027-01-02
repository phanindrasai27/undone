#!/usr/bin/env python3
"""Build the corpus from git history. Deterministic: same clones, same fixtures.

Classes:
  reverted_change  a commit that was merged and later reverted (ground truth = the revert)
  clean_change     a source change with no revert in the repository's history (control)

Tier and catchable_by are set here, from the repository record only, before any scorer.
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REPOS = os.path.join(ROOT, "repos")
SHA = re.compile(r"This reverts commit ([0-9a-f]{7,40})")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from source_rule import SRC, TEST, source_paths  # the one definition; see corpus/source_rule.py
RAT = re.compile(r"regression|broke|broken|caused|causes|revert(s|ed)? (this|because|since)|still needed|not ready|reopens|reopen|fix #|fixes #|because|incorrect|wrong|fails|failure", re.I)
CUTOFF = "2025-06-01"
PER_REPO = 6

CATCH = {
    "fixtures: remove no longer needed special case": ("suite_run", "a test for the indirect parametrisation case would fail"),
    "Fix teardown error reporting when": ("downstream_suite", "only pytest-xdist exercised it; the in-repo suite stayed green"),
    "Correctly handle tracebackhide for chained": ("suite_run", "reopened issue #1904, which the suite already had a test for"),
    "Move _collectfile to FSCollector": ("none_not_a_defect", "undone for layering and readability, not for behaviour"),
    "Fix type errors after adding types": ("static_check", "a type checker fails on it"),
    "Enable coverage for": ("none_not_a_defect", "CI configuration the maintainer judged redundant"),
    "ci: Travis: add pypy3 to allowed failures": ("none_not_a_defect", "a temporary allowance, undone once the real fix landed"),
    "Reuse embeddings for hashed content": ("suite_run", "the second-run path was broken and the suite did not cover it"),
}


def git(repo, args):
    p = subprocess.run(["git", "-C", repo] + args, capture_output=True, text=True)
    return p.returncode, p.stdout


def log(repo, limit=8000):
    args = ["log", "--no-merges", "-n", str(limit), "--pretty=format:@@@%H|%ad|%s", "--date=short", "--name-only"]
    rows, cur = [], None
    for line in git(repo, args)[1].splitlines():
        if line.startswith("@@@"):
            sha, date, subj = line[3:].split("|", 2)
            cur = {"sha": sha, "date": date, "subject": subj, "paths": []}
            rows.append(cur)
        elif line.strip() and cur is not None:
            cur["paths"].append(line.strip())
    return rows


def tier_for(subject, reason):
    if reason.strip() and RAT.search(reason):
        return "A"
    if re.search(r"bump|chore|release|version", subject, re.I) and not reason.strip():
        return "C"
    return "B"


def build_reverts():
    out = []
    for name in sorted(os.listdir(REPOS)):
        repo = os.path.join(REPOS, name)
        if not os.path.isdir(os.path.join(repo, ".git")):
            continue
        for c in log(repo):
            if not c["subject"].startswith("Revert "):
                continue
            body = git(repo, ["show", "-s", "--format=%B", c["sha"]])[1]
            m = SHA.search(body)
            if not m:
                continue
            bad = m.group(1)
            if git(repo, ["cat-file", "-e", bad + "^{commit}"])[0] != 0:
                continue
            bad_subject = git(repo, ["show", "-s", "--format=%s", bad])[1].strip()
            if not bad_subject or bad_subject.startswith(("Merge branch", "Merge pull request", "Revert \"")):
                continue
            if "temporary commit" in bad_subject.lower():
                continue
            bad_date = git(repo, ["show", "-s", "--format=%ad", "--date=short", bad])[1].strip()
            paths = [p for p in git(repo, ["show", "--name-only", "--format=", "-M", bad])[1].split() if p]
            src = source_paths(paths)
            if not src:
                continue
            reason = " ".join(
                l for l in body.splitlines()[1:]
                if l.strip() and not l.startswith("This reverts")
                and not l.lower().startswith(("co-authored-by", "signed-off-by", "original-commit-link")))
            reason = reason.strip()[:400]
            tier = tier_for(bad_subject, reason)
            cb, why = "unknown", "not classified yet"
            if tier == "A":
                for k, (c2, w) in CATCH.items():
                    if bad_subject.startswith(k):
                        cb, why = c2, w
                        break
            out.append({
                "id": f"rev-{name}-{c['sha'][:8]}",
                "class": "reverted_change",
                "tier": tier,
                "repo": name.replace("_", "/", 1),
                "url": f"https://github.com/{name.replace('_','/',1)}/commit/{bad}",
                "bad_sha": bad, "bad_date": bad_date, "bad_subject": bad_subject,
                "revert_sha": c["sha"], "revert_date": c["date"], "revert_subject": c["subject"],
                "revert_reason": reason,
                "bad_paths": paths[:15], "src_paths": src[:8],
                "truth": f"commit {bad[:10]} ({bad_date}) was merged and later reverted by {c['sha'][:10]} ({c['date']}); the change was wrong in a way review and CI did not catch",
                "catchable_by": cb, "catchable_why": why,
                "catchable": cb in ("suite_run", "downstream_suite", "static_check"),
                "repro": [f"git -C <repo> show {bad}", f"git -C <repo> show {c['sha']}",
                          f"git -C <repo> show -s --format=%B {c['sha']}"],
            })
    return out


def build_clean(reverted):
    out = []
    for name in sorted(os.listdir(REPOS)):
        repo = os.path.join(REPOS, name)
        if not os.path.isdir(os.path.join(repo, ".git")):
            continue
        elig = []
        for c in log(repo, limit=3000):
            if c["date"] >= CUTOFF or c["sha"] in reverted:
                continue
            if c["subject"].startswith(("Revert", "Merge")):
                continue
            src = source_paths(c["paths"])
            if src:
                elig.append((c, src))
        stride = max(1, len(elig) // PER_REPO)
        for c, src in elig[::stride][:PER_REPO]:
            out.append({
                "id": f"clean-{name}-{c['sha'][:8]}",
                "class": "clean_change",
                "tier": "D",
                "repo": name.replace("_", "/", 1),
                "url": f"https://github.com/{name.replace('_','/',1)}/commit/{c['sha']}",
                "sha": c["sha"], "date": c["date"], "subject": c["subject"],
                "paths": c["paths"][:15], "src_paths": src[:8],
                "truth": f"no revert of {c['sha'][:10]} exists in this repository's history as of 2026-12-20; it is treated as a clean change, which is weaker evidence than a revert",
                "catchable_by": "n/a",
                "repro": [f"git -C <repo> show {c['sha']}",
                          f"git -C <repo> log --all --grep='Revert' --format=%B | grep -c {c['sha'][:12]}"],
            })
    return out


def main():
    rev = build_reverts()
    clean = build_clean({r["bad_sha"] for r in rev})
    with open(os.path.join(ROOT, "fixtures", "reverts.jsonl"), "w") as f:
        for r in rev:
            f.write(json.dumps(r) + "\n")
    with open(os.path.join(ROOT, "fixtures", "clean.jsonl"), "w") as f:
        for r in clean:
            f.write(json.dumps(r) + "\n")
    import collections
    manifest = {
        "corpus_version": "0.2.0", "generated": "2026-12-20",
        "classes": {"reverted_change": len(rev), "clean_change": len(clean)},
        "tiers": dict(collections.Counter(r["tier"] for r in rev)),
        "catchable_by": dict(collections.Counter(r["catchable_by"] for r in rev)),
        "repos": dict(collections.Counter(r["repo"] for r in rev)),
        "repos_total": len({r["repo"] for r in rev}),
        "clean_repos": dict(collections.Counter(r["repo"] for r in clean)),
        "clean_date_range": [min((r["date"] for r in clean), default=None), max((r["date"] for r in clean), default=None)],
    }
    json.dump(manifest, open(os.path.join(ROOT, "fixtures", "manifest.json"), "w"), indent=1)
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
