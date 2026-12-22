#!/usr/bin/env python3
"""Draw the labelling sample, by the rule in paper/preregistration.md and nothing else.

    python3 paper/labelling/select.py            # writes paper/labelling/cases.json
    python3 paper/labelling/select.py --check    # re-runs the draw and compares, no write

The rule is fixed in the pre-registration: 60 from the 179 eligible cases with seed 20261222,
the remainder of the same permutation as the replacement list, and 12 repeats with seed
20261223. This script contains no judgement about a case: it reads the screened frame, dedupes
by reverted commit, draws, and records what it did.

Deterministic. Running it twice produces the same file, which is the point: a reader can check
that the sample was not chosen by hand.
"""
import argparse
import collections
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCREENED = os.path.join(ROOT, "sampling", "screened.jsonl")
OUT = os.path.join(ROOT, "paper", "labelling", "cases.json")
SAMPLE = 60
SEED_SAMPLE = 20261222
SEED_OVERLAP = 20261223
OVERLAP = 12
MIN_GAP = 15


def frame():
    """The 181 eligible cases, deduped by reverted commit, earliest revert kept."""
    rows = []
    with open(SCREENED, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("screen_rule") == "":     # eligible; X4/X5/X6 are the exclusions
                rows.append(row)
    by_change = {}
    dropped = []
    for row in sorted(rows, key=lambda r: (r["revert_date"], r["case"])):
        key = row["bad_sha"][:12]
        if key in by_change:
            dropped.append({"case": row["case"], "same_change_as": by_change[key]["case"],
                            "why": "same reverted commit, later revert kept the earlier one"})
            continue
        by_change[key] = row
    return sorted(by_change.values(), key=lambda r: r["case"]), dropped


def draw(cases):
    order = list(cases)
    random.Random(SEED_SAMPLE).shuffle(order)          # sample() and shuffle() share the stream
    sample, replacements = order[:SAMPLE], order[SAMPLE:]
    # A repeat has to sit at least fifteen screens after its first appearance, so only cases
    # early enough in the queue can be repeated at all. That is decided before the draw, not
    # after seeing which cases would be convenient.
    eligible = [c["case"] for c in sample[:len(sample) - MIN_GAP]]
    repeats = sorted(random.Random(SEED_OVERLAP).sample(eligible, OVERLAP))
    return sample, replacements, repeats


def queue(sample, repeats):
    """The order a labeller meets the cases: the draw order, each repeat MIN_GAP screens later."""
    out = [{"case": c["case"], "repeat": False} for c in sample]
    for case in repeats:
        first = next(i for i, row in enumerate(out) if row["case"] == case and not row["repeat"])
        out.insert(first + MIN_GAP, {"case": case, "repeat": True})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="compare with the committed file")
    args = ap.parse_args()

    cases, dropped = frame()
    sample, replacements, repeats = draw(cases)
    q = queue(sample, repeats)
    payload = {
        "frame": len(cases),
        "dropped_before_draw": dropped,
        "seed_sample": SEED_SAMPLE,
        "seed_overlap": SEED_OVERLAP,
        "sample": [c["case"] for c in sample],
        "replacements": [c["case"] for c in replacements],
        "repeats": repeats,
        "queue": q,
        "by_repository": dict(sorted(collections.Counter(c["repo"] for c in sample).items())),
        "by_language": dict(sorted(collections.Counter(c["language"] for c in sample).items())),
        "cases": {c["case"]: {"repo": c["repo"], "language": c["language"],
                              "bad_sha": c["bad_sha"], "revert_sha": c["revert_sha"],
                              "bad_date": c["bad_date"], "revert_date": c["revert_date"],
                              "bad_subject": c["bad_subject"], "revert_subject": c["revert_subject"]}
                  for c in sample},
    }
    text = json.dumps(payload, indent=1, sort_keys=True) + "\n"
    if args.check:
        current = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        if current != text:
            sys.exit("the committed cases.json is not what this rule produces")
        print("cases.json matches the rule")
        return
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("frame %d, sample %d, replacements %d, repeats %d, queue %d"
          % (len(cases), len(sample), len(replacements), len(repeats), len(q)))
    print("by repository:", payload["by_repository"])
    print("by language:", payload["by_language"])


if __name__ == "__main__":
    main()
