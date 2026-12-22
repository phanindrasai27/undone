#!/usr/bin/env python3
"""How much of a repository's reverts the harness actually sees.

`corpus/build.py` finds a revert by searching commit messages for the line git writes when you
run `git revert`: "This reverts commit <sha>". That misses any revert whose message does not
carry the line, and it drops any revert whose named target is not in the clone. Neither loss was
measured, so the counting result in paper.md described a population whose coverage was unknown.

This measures it, separately for each way a revert can fall out:

    universe      commits on the scanned branch whose subject starts with "revert"
    seen          of those, commits whose message carries the reverts-commit line
    unparsed      seen, but the line names nothing that looks like a sha
    unresolved    seen and parsed, but the target is not in the clone
    candidates    seen, parsed, target present: what the harness keeps
    revert-of-revert   of the candidates, those a later revert undoes (flagged, not dropped)

    python3 sampling/coverage.py --repos /tmp/cov        # one line per repository
    python3 sampling/coverage.py --repos /tmp/cov --json

Every clone is read at its own HEAD. The numbers are only about the commits present in the
clone when it was made, so the report prints each branch, HEAD sha and commit count alongside.
"""
import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def harness():
    """build.py's own path and reason rules, so this file cannot drift from the harness."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("build", os.path.join(ROOT, "corpus", "build.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

REVERT = re.compile(r"This reverts commit ([0-9a-f]{7,40})")
SUBJECT_REVERT = re.compile(r"^\s*revert", re.I)
LINE = re.compile(r"this reverts commit ", re.I)

REPOS = ["prometheus/prometheus", "cli/cli", "gin-gonic/gin", "tokio-rs/tokio", "clap-rs/clap",
         "fastlane/fastlane", "Homebrew/brew", "django/django", "pytest-dev/pytest",
         "vuejs/core", "spring-projects/spring-boot", "rails/rails"]


def git(repo, args, stdin=None):
    p = subprocess.run(["git", "-C", repo] + args, capture_output=True, text=True, input=stdin)
    return p.returncode, p.stdout


def screen_missed(repo_path, shas):
    """Of the reverts the harness never sees, how many touch source and how many state a reason."""
    if not shas:
        return {"screened": 0, "touching_source": 0, "stating_reason": 0, "both": 0}
    b = harness()
    rc, out = git(repo_path, ["log", "--no-walk", "--name-only", "--format=%x01%H"]
                  + sorted(shas))
    paths, current = {}, None
    for line in out.splitlines():
        if line.startswith("\x01"):
            current = line[1:].strip()
            paths[current] = []
        elif line.strip() and current:
            paths[current].append(line.strip())
    rc, bodies = git(repo_path, ["log", "--no-walk", "--format=%x01%H%x00%B", "--no-patch"]
                     + sorted(shas))
    reason = {}
    for chunk in bodies.split("\x01"):
        if not chunk.strip():
            continue
        sha, _, body = chunk.partition("\x00")
        reason[sha.strip()] = b.revert_reason(body)
    touching, stating = set(), set()
    for sha in shas:
        src = [p for p in paths.get(sha, []) if b.SRC.search(p) and not b.TEST.search(p)]
        if paths.get(sha) and src:
            touching.add(sha)
        if reason.get(sha):
            stating.add(sha)
    return {
        "screened": len(shas),
        "touching_source": len(touching),
        "stating_reason": len(stating),
        "both": len(touching & stating),
    }


def scan(repo_path, name, since=None):
    rc, out = git(repo_path, ["rev-parse", "--abbrev-ref", "HEAD"])
    branch = out.strip()
    rc, out = git(repo_path, ["rev-parse", "HEAD"])
    head = out.strip()
    rc, out = git(repo_path, ["rev-list", "--count", "HEAD"])
    commits = int(out.strip() or 0)

    window = ["--since=" + since] if since else []
    rc, out = git(repo_path, ["log", "--format=%H%x00%s%x01", "HEAD"] + window)
    subjects = {}
    for record in out.split("\x01"):
        record = record.strip("\n")
        if not record:
            continue
        sha, _, subject = record.partition("\x00")
        subjects[sha] = subject

    rc, out = git(repo_path, ["log", "--grep", "This reverts commit ", "--regexp-ignore-case",
                              "--format=%H%x00%B%x01", "HEAD"] + window)
    messages = {}
    for record in out.split("\x01"):
        record = record.strip("\n")
        if not record:
            continue
        sha, _, body = record.partition("\x00")
        messages[sha] = body

    universe = {sha for sha, subject in subjects.items() if SUBJECT_REVERT.match(subject)}
    seen = set(messages)
    # a subject that says "revert" but a message with the line is still seen; keep them separate
    parsed, unparsed = {}, []
    for sha, body in messages.items():
        m = REVERT.search(body)
        if m:
            parsed[sha] = m.group(1)
        else:
            unparsed.append(sha)

    # resolve every named target in one process: cat-file expands a short sha and tells us the
    # type, and it answers in the order it was asked
    wanted = sorted(set(parsed.values()))
    kept, unresolved = {}, []
    if wanted:
        rc, out = git(repo_path, ["cat-file", "--batch-check=%(objectname) %(objecttype)"],
                      stdin="\n".join(wanted) + "\n")
        answers = {}
        for line, asked in zip(out.splitlines(), wanted):
            parts = line.split()
            answers[asked] = parts[0] if len(parts) == 2 and parts[1] == "commit" else None
        for sha, target in parsed.items():
            full = answers.get(target)
            if full:
                kept[sha] = full
            else:
                unresolved.append(sha)

    reverted_targets = set(kept.values())
    revert_of_revert = [sha for sha in kept if sha in reverted_targets]

    missed = sorted(universe - seen)
    extra = {"missed_" + k: v for k, v in screen_missed(repo_path, missed).items()}
    extra["missed"] = len(missed)
    # the same screen over the whole subject-revert universe, so the paper can quote a share
    # over a population that does not depend on the harness's reach
    whole = screen_missed(repo_path, sorted(universe))
    extra.update({"universe_" + k: v for k, v in whole.items()})
    return {
        **extra,
        "repo": name, "branch": branch, "head": head, "commits": commits, "since": since,
        "universe": len(universe),
        "seen": len(seen),
        "subject_revert_without_line": len(universe - seen),
        "seen_without_revert_subject": len(seen - universe),
        "unparsed": len(unparsed),
        "unresolved": len(unresolved),
        "candidates": len(kept),
        "revert_of_revert": len(revert_of_revert),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", default="/tmp/cov", help="directory holding the clones")
    ap.add_argument("--only", help="comma-separated owner/name to scan, instead of all twelve")
    ap.add_argument("--out", help="merge these rows into this JSON file")
    ap.add_argument("--since", help="only reverts on or after this date, as build.py takes it")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--paper", action="store_true",
                    help="rewrite the coverage tables in paper/paper.md between the markers")
    args = ap.parse_args()
    rows = []
    names = args.only.split(",") if args.only else REPOS
    for name in names:
        path = os.path.join(args.repos, name.replace("/", "_", 1))
        if not os.path.isdir(os.path.join(path, ".git")):
            print("# missing clone: %s" % path, file=sys.stderr)
            continue
        row = scan(path, name, args.since)
        rows.append(row)
        print("# %s at %s: %d candidates" % (name, row["head"][:12], row["candidates"]),
              file=sys.stderr)
    if args.out:
        try:
            have = json.load(open(args.out))
        except (OSError, ValueError):
            have = []
        by_repo = {r["repo"]: r for r in have}
        by_repo.update({r["repo"]: r for r in rows})
        json.dump([by_repo[k] for k in sorted(by_repo)], open(args.out, "w"), indent=1)
        print("# %d repositories in %s" % (len(by_repo), args.out), file=sys.stderr)
    if args.paper:
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            print("")
            _print_tables(rows)
        text = open(os.path.join(ROOT, "paper", "paper.md"), encoding="utf-8").read()
        start, end = "<!-- coverage:tables -->", "<!-- coverage:end -->"
        i, j = text.index(start) + len(start), text.index(end)
        text = text[:i] + "\n" + buf.getvalue() + "\n" + text[j:]
        open(os.path.join(ROOT, "paper", "paper.md"), "w", encoding="utf-8").write(text)
        print("rewrote the coverage tables in paper/paper.md", file=sys.stderr)
        return
    if args.json:
        print(json.dumps(rows, indent=1))
        return
    total = {k: sum(r[k] for r in rows) for k in
             ("commits", "universe", "seen", "subject_revert_without_line",
              "seen_without_revert_subject", "unparsed", "unresolved", "candidates",
              "revert_of_revert")}
    _print_tables(rows)


def _print_tables(rows):
    if rows and rows[0].get("since"):
        print("Window: reverts dated on or after %s.\n" % rows[0]["since"])
    keys = ("commits", "universe", "seen", "subject_revert_without_line",
            "seen_without_revert_subject", "unparsed", "unresolved", "candidates",
            "revert_of_revert")
    total = {k: sum(r[k] for r in rows) for k in keys}
    print("| repository | branch | HEAD | commits | subject says revert | carries the line | "
          "subject revert, no line | line, no sha | line, target not in clone | candidates | "
          "revert of a revert |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print("| %s | %s | %s | %d | %d | %d | %d | %d | %d | %d | %d |" % (
            r["repo"], r["branch"], r["head"][:8], r["commits"], r["universe"], r["seen"],
            r["subject_revert_without_line"], r["unparsed"], r["unresolved"],
            r["candidates"], r["revert_of_revert"]))
    print("| **all** | | | %d | %d | %d | %d | %d | %d | %d | %d |" % (
        total["commits"], total["universe"], total["seen"], total["subject_revert_without_line"],
        total["unparsed"], total["unresolved"], total["candidates"], total["revert_of_revert"]))
    print("\nOver every commit whose subject says Revert, seen or not:\n")
    print("| repository | subject reverts | touch source | state a reason | touch source and state a reason | of those touching source, state a reason |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        t = r["universe_touching_source"]
        print("| %s | %d | %d | %d | %d | %s |" % (
            r["repo"], r["universe_screened"], t, r["universe_stating_reason"],
            r["universe_both"], ("%.1f%%" % (100.0 * r["universe_both"] / t)) if t else "-"))
    T = sum(r["universe_touching_source"] for r in rows)
    B = sum(r["universe_both"] for r in rows)
    print("| **all** | %d | %d | %d | %d | %.1f%% |" % (
        sum(r["universe_screened"] for r in rows), T,
        sum(r["universe_stating_reason"] for r in rows), B, 100.0 * B / T))


if __name__ == "__main__":
    main()
