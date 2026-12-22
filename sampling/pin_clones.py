#!/usr/bin/env python3
"""Check out the counting clones at the commits the counting result was derived from.

`screened.jsonl`, the counting tables and the coverage tables were all produced from twelve clones at
particular commits. `sampling/clones-counting.json` records each repository's default branch and the
full HEAD sha. This puts a copy of those clones on disk so the chain can be re-run:

    python3 sampling/pin_clones.py --dir /tmp/counting-clones
    python3 corpus/build.py --refresh sampling/candidates.jsonl --repos /tmp/counting-clones
    python3 sampling/screen.py --repos /tmp/counting-clones
    python3 sampling/counting.py --paper
    python3 sampling/coverage.py --repos /tmp/counting-clones --since 2020-01-01 --paper

The clone is partial (`--filter=blob:none`): full history, no blobs until asked for. That is what the
measurements need, because every number here comes from commit metadata and trees, not file contents.
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, "sampling", "clones-counting.json")


def git(args, cwd=None):
    p = subprocess.run(["git"] + args, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit("git %s failed: %s" % (" ".join(args), p.stderr.strip()))
    return p.stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="where the clones go")
    ap.add_argument("--manifest", default=MANIFEST)
    args = ap.parse_args()
    manifest = json.load(open(args.manifest, encoding="utf-8"))
    os.makedirs(args.dir, exist_ok=True)
    for r in manifest["repos"]:
        path = os.path.join(args.dir, r["repo"].replace("/", "_", 1))
        if not os.path.isdir(os.path.join(path, ".git")):
            git(["clone", "--filter=blob:none", "--quiet", "https://github.com/%s.git" % r["repo"], path])
        have = git(["rev-parse", "HEAD"], cwd=path)
        if have != r["head_sha"]:
            git(["checkout", "--quiet", r["head_sha"]], cwd=path)
        print("%s at %s" % (r["repo"], git(["rev-parse", "--short", "HEAD"], cwd=path)))
    print("clones ready in %s" % args.dir, file=sys.stderr)


if __name__ == "__main__":
    main()
