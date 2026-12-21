#!/usr/bin/env python3
"""Print one fixture, its truth and how to reproduce it. Usage: show.py <id-or-one-based-index>"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = [json.loads(l) for l in open(os.path.join(ROOT, "fixtures", "reverts.jsonl"))]
arg = sys.argv[1] if len(sys.argv) > 1 else "1"
row = next((r for r in rows if r["id"] == arg), None)
if row is None:
    try:
        index = int(arg)
    except ValueError:
        index = 0
    if not 1 <= index <= len(rows):
        with open(os.path.join(ROOT, "fixtures", "clean.jsonl"), encoding="utf-8") as controls:
            count = sum(1 for line in controls if line.strip())
        print(f"no fixture {arg}: {len(rows)} reverted changes and {count} controls. "
              f"Choose a revert from 1 to {len(rows)} or use an id; the controls are only reachable by id:",
              file=sys.stderr)
        for fixture in rows[:10]:
            print("  " + fixture["id"], file=sys.stderr)
        sys.exit(2)
    row = rows[index - 1]
print(json.dumps(row, indent=2))
print("\nreproduce:")
for cmd in row["repro"]:
    print("  " + cmd.replace("<repo>", "repos/" + row["repo"].replace("/", "_", 1)))
