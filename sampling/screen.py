#!/usr/bin/env python3
"""Apply SOP-1's screening rules to the candidates and write sampling/screened.jsonl.

Rules, in order, first one that excludes a case is recorded as `screen_rule`:

    X1  the revert does not name a target commit      (already dropped by build.py)
    X2  the named target is not in the clone          (already dropped by build.py)
    X3  the revert is itself reverted later           (a flag, not an exclusion)
    X4  the reverted commit touched no source file
    X5  the revert body gives no reason beyond the mechanical line  (a stratum, not an exclusion)
    X6  the revert is a bot's

`screen_rule` is empty for a case that survives screening.
"""
import argparse
import csv
import datetime
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPOS = os.path.join(ROOT, "repos")
CANDIDATES = os.path.join(ROOT, "sampling", "candidates.jsonl")
OUT = os.path.join(ROOT, "sampling", "screened.jsonl")
BOT = re.compile(r"(\[bot\]|bot@|dependabot|renovate|github-actions)", re.I)
TODAY = datetime.date.today().isoformat()


def languages():
    with open(os.path.join(ROOT, "sampling", "repos.csv"), encoding="utf-8") as fh:
        return {row["repo"]: row["language"] for row in csv.DictReader(fh)}


def git(repo, args):
    p = subprocess.run(["git", "-C", repo] + args, capture_output=True, text=True)
    return p.returncode, p.stdout.strip()


def prefetch(repo):
    """One pass per repository: who authored each revert, and which commits a revert names."""
    authors, reverted = {}, set()
    p = subprocess.run(["git", "-C", repo, "log", "--all", "--format=%H%x01%an <%ae>"],
                       capture_output=True, text=True)
    for line in p.stdout.splitlines():
        if "\x01" in line:
            sha, who = line.split("\x01", 1)
            authors[sha.strip()] = who
    p = subprocess.run(["git", "-C", repo, "log", "--all", "--regexp-ignore-case",
                        "--grep", "This reverts commit ", "--format=%H%x01%B%x02"],
                       capture_output=True, text=True)
    for block in p.stdout.split("\x02"):
        m = re.search(r"This reverts commit ([0-9a-f]{7,40})", block, re.I)
        if m:
            reverted.add(m.group(1))
    return authors, reverted


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", default=REPOS, help="directory holding the clones")
    ap.add_argument("--candidates", default=CANDIDATES)
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()
    lang = languages()
    rows = [json.loads(line) for line in open(args.candidates, encoding="utf-8") if line.strip()]
    # A missing clone used to be survivable: prefetch returned nothing, every revert-of-revert flag
    # came out empty, and screened.jsonl was rewritten with a silent lie in it. Refuse instead.
    missing = sorted({r["repo"] for r in rows
                      if not os.path.isdir(os.path.join(args.repos, r["repo"].replace("/", "_", 1),
                                                        ".git"))})
    if missing:
        raise SystemExit("no clone for %d of %d repositories under %s: %s\n"
                         "refusing to write %s with empty revert-of-revert flags"
                         % (len(missing), len({r["repo"] for r in rows}), args.repos,
                            ", ".join(missing), args.out))
    by_repo = {}
    for r in rows:
        by_repo.setdefault(r["repo"], []).append(r)
    out, counts = [], {}
    for repo_name, group in by_repo.items():
        repo = os.path.join(args.repos, repo_name.replace("/", "_", 1))
        authors, reverted = prefetch(repo)
        for r in group:
            rule, note = "", ""
            if not r.get("bad_paths"):
                rule, note = "X4", "the reverted commit touched no file"
            elif not r.get("src_paths"):
                rule, note = "X4", "the reverted commit touched no source file"
            else:
                who = authors.get(r["revert_sha"], "")
                if BOT.search(who):
                    rule, note = "X6", "revert authored by a bot: " + who
            later = ""
            for sha in reverted:
                if r["revert_sha"].startswith(sha) or sha.startswith(r["revert_sha"][:7]):
                    later = sha
                    break
            reason = (r.get("revert_reason") or "").strip()
            if not rule and not reason:
                rule, note = "X5", "the revert body gives no reason beyond the mechanical line"
            out.append({
                "case": r["id"], "repo": r["repo"], "language": lang.get(r["repo"], "unknown"),
                "bad_sha": r["bad_sha"], "bad_date": r["bad_date"], "bad_subject": r["bad_subject"],
                "revert_sha": r["revert_sha"], "revert_date": r["revert_date"],
                "revert_subject": r["revert_subject"], "revert_reason": reason,
                "src_paths": r.get("src_paths") or [],
                "screen_rule": rule, "screen_note": note,
                "revert_itself_reverted": later, "screen_date": TODAY,
            })
            counts[rule or "eligible"] = counts.get(rule or "eligible", 0) + 1
    if rows and not any(r["revert_itself_reverted"] for r in out):
        raise SystemExit("no revert-of-revert flags found in %d rows: the clones under %s do not "
                         "cover the candidates, refusing to write %s"
                         % (len(out), args.repos, args.out))
    with open(args.out, "w", encoding="utf-8") as fh:
        for row in out:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    print(json.dumps(counts, indent=1, sort_keys=True))
    print("wrote %d rows to %s" % (len(out), args.out))


if __name__ == "__main__":
    main()
