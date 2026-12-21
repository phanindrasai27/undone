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
TEST = re.compile(r"(^|/)(tests?|__tests__|spec)(/|$)|(^|/)test_[^/]*\.py$|\.(test|spec)\.", re.I)
TRAILER = re.compile(r"^(Signed-off-by|Co-authored-by|Change-Id|Reviewed-by|"
                     r"Fixes|Closes|Refs|Bug|https?://)", re.I)


def git(repo, args, check=False):
    p = subprocess.run(["git", "-C", repo] + args, capture_output=True, text=True)
    if check and p.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed in {repo}: {p.stderr.strip()}")
    return p.returncode, p.stdout


def clone_path(name):
    return os.path.join(REPOS, name.replace("/", "_", 1))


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
            if l.strip() and not REVERT.search(l) and not TRAILER.match(l.strip())]
    return "\n".join(keep).strip()


def commit_meta(repo, sha):
    rc, out = git(repo, ["show", "-s", "--format=%H%x00%ad%x00%s", "--date=short", sha])
    if rc != 0:
        return None
    full, date, subject = out.strip().split("\x00", 2)
    return {"sha": full, "date": date, "subject": subject}


def changed_paths(repo, sha):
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
            "src_paths": [p for p in paths if SRC.search(p) and not TEST.search(p)],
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

    if not names:
        ap.error("give --repo, --from-file or --from-manifest")

    rows = []
    for name in dict.fromkeys(names):
        path = clone_path(name)
        if args.clone or args.from_manifest:
            path, head = ensure_clone(name, pinned.get(name))
            print(f"# {name} at {head[:12]}", file=sys.stderr)
        elif not os.path.isdir(path):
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
