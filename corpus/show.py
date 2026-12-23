#!/usr/bin/env python3
"""Print one fixture, its truth and how to reproduce it. Usage: show.py <id-or-one-based-index>"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ("reverts.jsonl", "clean.jsonl")


def load(name):
    with open(os.path.join(ROOT, "fixtures", name), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def find(arg, fixtures):
    """An exact id wins over an index, in either file: the MCP server indexes both, and a
    control's id is the only way to reach it. Indexes stay reverts-only."""
    for name, rows in fixtures:
        row = next((r for r in rows if r["id"] == arg), None)
        if row is not None:
            return row, name
    try:
        index = int(arg)
    except ValueError:
        return None, None
    reverts = fixtures[0][1]
    if 1 <= index <= len(reverts):
        return reverts[index - 1], fixtures[0][0]
    return None, None


def repro_commands(row):
    """The commands that re-derive the change, with the clone path filled in.

    repro is optional in this corpus - verify.py only checks it when a row has one - so a row
    without it falls back to git show, exactly as mcp_server.tool_get_fixture does: the CLI and
    the MCP path must not disagree about the same fixture.
    """
    # a reverted-change row carries bad_sha, a control carries sha: the same fields mcp_server
    # reads in its own fallback, so a revert does not come out with "git show" and no commit
    commands = row.get("repro") or ["git -C <repo> show " + (row.get("bad_sha") or row.get("sha") or "")]
    clone = "repos/" + row["repo"].replace("/", "_", 1)
    return [cmd.replace("<repo>", clone) for cmd in commands]


def main(argv):
    fixtures = [(name, load(name)) for name in FILES]
    arg = argv[1] if len(argv) > 1 else "1"
    row, source = find(arg, fixtures)
    if row is None:
        reverts, controls = fixtures[0][1], fixtures[1][1]
        print(f"no fixture {arg}: {len(reverts)} reverted changes and {len(controls)} controls. "
              f"Choose a revert from 1 to {len(reverts)} by index, or use an exact id from either "
              f"file; numeric indexes address reverts only, so a control is reached by its id:",
              file=sys.stderr)
        for fixture in reverts[:10]:
            print("  " + fixture["id"], file=sys.stderr)
        sys.exit(2)
    print(json.dumps(row, indent=2))
    if source != FILES[0]:
        print(f"\ncontrol fixture, from fixtures/{source}: it passed review and was not reverted, "
              f"so its truth is that a grader should stay quiet about it")
    print("\nreproduce:")
    for cmd in repro_commands(row):
        print("  " + cmd)


if __name__ == "__main__":
    main(sys.argv)
