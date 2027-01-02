#!/usr/bin/env python3
"""Find candidate reverts in repositories, and clone the corpus.

This is the harness the fixtures came from. It writes the git-derived fields and nothing
else: `truth`, `tier` and `catchable_by` are left empty, because they are written by a
person reading the revert and the change before any scorer exists. `verify.py` refuses a
fixture with no truth line, which is what keeps the corpus honest as it grows.

    python3 corpus/build.py --repo pytest-dev/pytest --clone
    python3 corpus/build.py --from-file sampling/repos.txt --since 2020-01-01 --out candidates.jsonl
    python3 corpus/build.py --from-manifest          # clone + pin every repo in clones.json

No dependencies, no network beyond the git commands it runs.
"""
import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPOS = os.path.join(ROOT, "repos")
REVERT = re.compile(r"This reverts commit ([0-9a-f]{7,40})")
SRC = re.compile(r"\.(py|ts|tsx|js|mjs|go|rs|java|rb|c|h|cpp|cs|swift|kt)$", re.I)
# The test half is per-language on purpose. Python writes `test_x.py`, JavaScript `x.test.js`,
# and Go `x_test.go`: a suffix, in a directory that may not be called `test`. Without the last
# alternative a Go revert that touched only tests passed the source-file rule.
TEST = re.compile(r"(^|/)(tests?|__tests__|spec)(/|$)|(^|/)test_[^/]*\.py$|\.(test|spec)\.|_test\.(go|js)$", re.I)
TRAILER = re.compile(r"^(Signed-off-by|Co-authored-by|Change-Id|Reviewed-by|"
                     r"Fixes|Closes|Refs|Bug|https?://)", re.I)
# git revert writes "This reverts commit <sha>." and wraps it when the subject is long:
#     This reverts commit <sha>, reversing
#     changes made to <sha>.
# The second line is part of the mechanical message, not a reason, and it was being kept as one.
MECHANICAL = re.compile(r"^(changes made to [0-9a-f]{7,40}\.?|"
                        r"\(cherry picked from commit [0-9a-f]{7,40}\))$", re.I)


def git(repo, args, check=False):
    p = subprocess.run(["git", "-C", repo] + args, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed in {repo}: {p.stderr.strip()}")
    return p.returncode, p.stdout


def clone_path(name, base=None):
    """Where a repository's clone lives. `base` is the directory to look in, default repos/."""
    return os.path.join(base or REPOS, name.replace("/", "_", 1))


def ensure_clone(name, pin=None):
    path = clone_path(name)
    if not os.path.isdir(os.path.join(path, ".git")):
        os.makedirs(REPOS, exist_ok=True)
        # partial clone: full history, no blobs until asked for
        git(REPOS, ["clone", "--filter=blob:none", "--quiet",
                    f"https://github.com/{name}.git", path], check=True)
    if pin:
        git(path, ["checkout", "--quiet", pin], check=True)
    rc, head = git(path, ["rev-parse", "HEAD"])
    return path, head.strip()


def revert_reason(body):
    """Verbatim lines from the revert body that are not trailers or links."""
    lines = [l.rstrip() for l in body.strip().splitlines()[1:]]
    keep = [l for l in lines
            if l.strip() and not REVERT.search(l) and not TRAILER.match(l.strip())
            and not MECHANICAL.match(l.strip())]
    return "\n".join(keep).strip()


def commit_meta(repo, sha):
    rc, out = git(repo, ["show", "-s", "--format=%H%x00%ad%x00%s", "--date=short", sha])
    if rc != 0:
        return None
    full, date, subject = out.strip().split("\x00", 2)
    return {"sha": full, "date": date, "subject": subject}


def source_paths(paths):
    """The paths that make a change a source change: code, and not a test file."""
    return [p for p in paths if SRC.search(p) and not TEST.search(p)]


def changed_paths(repo, sha):
    """Paths the commit changed.

    `git show` prints no diff for a merge commit, so a merge would look like a commit that touched
    nothing. A merge is diffed against its first parent instead, which is what the merge brought to
    the branch it landed on.
    """
    rc, out = git(repo, ["rev-list", "--parents", "-n", "1", sha])
    parents = out.split()[1:] if rc == 0 else []
    if len(parents) > 1:
        rc, out = git(repo, ["diff", "--name-only", parents[0], sha])
    else:
        rc, out = git(repo, ["show", "--format=", "--name-only", sha])
    return [p for p in out.split() if p] if rc == 0 else []


def candidates(repo_path, name, since=None):
    args = ["log", "--format=%H", "--grep", "This reverts commit ", "--regexp-ignore-case"]
    if since:
        args.append(f"--since={since}")
    rc, out = git(repo_path, args)
    for revert_sha in out.split():
        rc, body = git(repo_path, ["show", "-s", "--format=%B", revert_sha])
        m = REVERT.search(body)
        if not m:
            continue
        target = commit_meta(repo_path, m.group(1))
        if not target:
            continue  # the reverted commit is not in this clone (rewritten history, fork)
        revert = commit_meta(repo_path, revert_sha)
        paths = changed_paths(repo_path, target["sha"])
        yield {
            "id": f"rev-{name.replace('/', '_', 1)}-{revert['sha'][:8]}",
            "class": "reverted_change",
            "repo": name,
            "url": f"https://github.com/{name}/commit/{target['sha']}",
            "bad_sha": target["sha"],
            "bad_date": target["date"],
            "bad_subject": target["subject"],
            "revert_sha": revert["sha"],
            "revert_date": revert["date"],
            "revert_subject": revert["subject"],
            "revert_reason": revert_reason(body),
            "bad_paths": paths,
            "src_paths": source_paths(paths),
            "truth": "",
            "tier": "",
            "catchable_by": "",
            "catchable_why": "",
            "repro": [f"git -C <repo> show {target['sha']}",
                      f"git -C <repo> show {revert['sha']}",
                      f"git -C <repo> show -s --format=%B {revert['sha']}"],
        }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", action="append", default=[], help="owner/name, repeatable")
    ap.add_argument("--from-file", help="file with one owner/name per line")
    ap.add_argument("--from-manifest", action="store_true",
                    help="clone and pin every repository in corpus/clones.json")
    ap.add_argument("--clone", action="store_true", help="clone the repositories if absent")
    ap.add_argument("--since", help="only reverts on or after this date (YYYY-MM-DD)")
    ap.add_argument("--out", help="write JSONL here instead of stdout")
    ap.add_argument("--limit", type=int, default=0, help="stop after N candidates per repo")
    ap.add_argument("--refresh", metavar="FILE",
                    help="recompute bad_paths, src_paths and revert_reason for the rows already in "
                         "FILE, against the clones, and rewrite it in place")
    ap.add_argument("--repos", default=REPOS, help="directory holding the clones")
    args = ap.parse_args()

    names = list(args.repo)
    if args.from_file:
        try:
            with open(args.from_file, encoding="utf-8") as source:
                names.extend(line.strip() for line in source if line.strip() and not line.lstrip().startswith("#"))
        except FileNotFoundError:
            bundled = os.path.basename(args.from_file) == "repos.txt"
            hint = " (the bundled list is sampling/repos.txt)" if bundled else ""
            ap.error(f"no such file: {args.from_file}{hint}")

    pinned = {}
    if args.from_manifest:
        manifest = json.load(open(os.path.join(ROOT, "corpus", "clones.json")))
        for r in manifest["repos"]:
            pinned[r["repo"]] = r.get("head_sha")
        names += [r["repo"] for r in manifest["repos"]]

    if not names and not args.refresh:
        ap.error("give --repo, --from-file, --from-manifest or --refresh")

    if args.refresh:
        rows = [json.loads(line) for line in open(args.refresh, encoding="utf-8") if line.strip()]
        changed = 0
        for r in rows:
            path = os.path.join(args.repos, r["repo"].replace("/", "_", 1))
            if not os.path.isdir(os.path.join(path, ".git")):
                raise SystemExit("no clone for %s at %s" % (r["repo"], path))
            paths = changed_paths(path, r["bad_sha"])
            rc, body = git(path, ["show", "-s", "--format=%B", r["revert_sha"]])
            reason = revert_reason(body)
            src = source_paths(paths)
            if paths != r["bad_paths"] or reason != r["revert_reason"] or src != r["src_paths"]:
                changed += 1
            r["bad_paths"], r["src_paths"], r["revert_reason"] = paths, src, reason
        with open(args.refresh, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, sort_keys=False) + "\n")
        print("# refreshed %d rows, %d changed, in %s" % (len(rows), changed, args.refresh),
              file=sys.stderr)
        return

    explicit = set(args.repo)
    rows = []
    for name in dict.fromkeys(names):
        path = clone_path(name, args.repos)
        if args.clone or args.from_manifest:
            path, head = ensure_clone(name, pinned.get(name))
            print(f"# {name} at {head[:12]}", file=sys.stderr)
        elif not os.path.isdir(path):
            if name in explicit:
                # A named repository with no clone is a typo or the wrong --repos, and skipping it
                # writes an empty or short output file that reports success. A list may legitimately
                # name repositories that were never cloned, so only an explicit --repo refuses.
                raise SystemExit("no clone for %s at %s: pass --repos with the directory holding it, "
                                 "or --clone to fetch it" % (name, path))
            print(f"# skipped {name}: no clone at {path} (pass --clone)", file=sys.stderr)
            continue
        n = 0
        for row in candidates(path, name, args.since):
            rows.append(row)
            n += 1
            if args.limit and n >= args.limit:
                break
        print(f"# {name}: {n} candidate reverts", file=sys.stderr)

    text = "".join(json.dumps(r, sort_keys=False) + "\n" for r in rows)
    if args.out:
        open(args.out, "w").write(text)
        print(f"# wrote {len(rows)} candidates to {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
