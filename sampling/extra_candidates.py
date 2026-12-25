#!/usr/bin/env python3
"""The reverts a rescan finds that the committed candidate list does not contain.

The paper counts 723 reverted changes from `sampling/candidates.jsonl`. Running the harness over
the same clones today finds more, and nothing in the tree recorded which ones. This writes them
out so the difference is a file a reader can inspect rather than a number in prose.

    python3 sampling/extra_candidates.py --repos /tmp/cov --out sampling/extra-candidates.jsonl

It reads the committed list, runs `corpus/build.py`'s own candidate discovery over the same
window, and writes the difference: one JSON object per revert with the repository, both commits,
the dates and the subject, so each row can be checked against the repository by hand.
"""
import argparse
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMITTED = os.path.join(ROOT, "sampling", "candidates.jsonl")


def build_module():
    spec = importlib.util.spec_from_file_location("build", os.path.join(ROOT, "corpus", "build.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", default=os.path.join(ROOT, "repos"))
    ap.add_argument("--since", default="2020-01-01")
    ap.add_argument("--out", default=os.path.join(ROOT, "sampling", "extra-candidates.jsonl"))
    args = ap.parse_args()
    b = build_module()
    committed = {}
    for line in open(COMMITTED, encoding="utf-8"):
        if line.strip():
            row = json.loads(line)
            committed.setdefault(row["repo"], set()).add(row["revert_sha"])
    extras = []
    for name in sorted(committed):
        path = os.path.join(args.repos, name.replace("/", "_", 1))
        if not os.path.isdir(os.path.join(path, ".git")):
            # a partial run would write a shorter extras file with nothing to notice, which is the
            # same defect as a partial coverage scan republishing a frame
            raise SystemExit("no clone for %s at %s: refusing to write %s from a partial scan"
                             % (name, path, args.out))
        for row in b.candidates(path, name, args.since):
            if row["revert_sha"] in committed[name]:
                continue
            extras.append({
                "repo": name, "revert_sha": row["revert_sha"], "revert_date": row["revert_date"],
                "revert_subject": row["revert_subject"], "bad_sha": row["bad_sha"],
                "bad_date": row["bad_date"], "id": row["id"],
            })
    with open(args.out, "w", encoding="utf-8") as fh:
        for row in extras:
            fh.write(json.dumps(row, sort_keys=True) + "\n")
    print("%d reverts in the rescan that the committed list does not contain: %s"
          % (len(extras), args.out), file=sys.stderr)


if __name__ == "__main__":
    main()
