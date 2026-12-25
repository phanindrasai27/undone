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
CANDIDATES = os.path.join(ROOT, "sampling", "candidates.jsonl")


def committed_candidates():
    """The harness's own candidates, one set per repository, from the committed file."""
    out = {}
    for line in open(CANDIDATES, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out.setdefault(r["repo"], set()).add(r["revert_sha"])
    return out


COMMITTED = committed_candidates()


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
    # build.py's own path rule, so a merge commit is diffed against its first parent here too:
    # `git log --name-only` prints nothing for a merge and would count it as touching no file.
    paths = {sha: b.changed_paths(repo_path, sha) for sha in shas}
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


def scan(repo_path, name, since=None, pinned_head=None):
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
    # `candidates` is the harness's own committed output, not a re-derivation. build.py and this
    # file used to discover reverts with two copies of the same rule, and the copies drifted: this
    # one kept 744 candidates where sampling/candidates.jsonl holds 723, so the coverage table and
    # the counting table described two different populations. Reading the committed file makes the
    # disagreement impossible, and what is left for this file to measure is the reach, not the count.
    committed = COMMITTED.get(name)
    if committed is None:
        if pinned_head:
            # a repository the paper counts must have the harness's committed candidates, or the
            # coverage table and the counting table would describe two populations again
            raise SystemExit("no committed candidates for %s in %s, but the manifest pins it"
                             % (name, CANDIDATES))
        # a repository outside the paper's frame is being measured on its own. The union screen
        # needs no committed candidates; the four baseline columns below stay null rather than
        # pretending to a number this file never read.
        print("# %s is not in %s: union screen only, baseline columns null"
              % (name, CANDIDATES), file=sys.stderr)
        committed = []
    kept = {sha: parsed.get(sha) for sha in committed if sha in seen}
    unresolved = sorted(set(seen) - set(kept))
    missing_from_clone = sorted(set(committed) - set(seen))

    # The quantity "the named target is not in the clone" is measurable without a baseline, by
    # resolving each parsed sha directly. `unresolved` above is the baseline version (seen minus
    # committed candidates) and stays null where there is no baseline; this one is always a number.
    targets_absent = 0
    if parsed:
        # distinct targets: a count of absent commits, not of reverts, so it is not comparable with
        # the unresolved column, which counts seen commits whose target the harness did not keep
        wanted = sorted(set(parsed.values()))
        rc, out = git(repo_path, ["cat-file", "--batch-check=%(objectname) %(objecttype)"],
                      stdin="\n".join(wanted) + "\n")
        if rc != 0:
            # a wholesale git failure must not read as "no absent targets"
            raise SystemExit("cat-file failed in %s, so absent targets cannot be counted: %s"
                             % (repo_path, out.strip()[:200]))
        for line in out.splitlines():
            parts = line.split()
            if len(parts) != 2 or parts[1] != "commit":
                targets_absent += 1

    reverted_targets = {v for v in kept.values() if v}
    revert_of_revert = [sha for sha in kept if sha in reverted_targets]

    missed = sorted(universe - seen)
    extra = {"missed_" + k: v for k, v in screen_missed(repo_path, missed).items()}
    extra["missed"] = len(missed)
    # the same screen over the whole subject-revert universe, so the paper can quote a share
    # over a population that does not depend on the harness's reach
    whole = screen_missed(repo_path, sorted(universe))
    extra.update({"universe_" + k: v for k, v in whole.items()})
    # The population the counting result can honestly claim is the union: every commit whose
    # subject says Revert, plus every commit that carries the line under another subject.
    union = sorted(universe | seen)
    both = screen_missed(repo_path, union)
    extra.update({"union_" + k: v for k, v in both.items()})
    return {
        **extra,
        "repo": name, "branch": branch, "head": head, "commits": commits, "since": since,
        "universe": len(universe),
        "seen": len(seen),
        "subject_revert_without_line": len(universe - seen),
        "seen_without_revert_subject": len(seen - universe),
        "unparsed": len(unparsed),
        # measured against the harness's committed candidates. With no baseline these are not
        # measurements but artefacts: every seen commit is unresolved by construction, so a zero or
        # a count here would read like a finding. Null says "not measured".
        "unresolved": len(unresolved) if committed else None,
        "candidates": len(kept) if committed else None,
        "candidates_not_in_clone": len(missing_from_clone) if committed else None,
        "revert_of_revert": len(revert_of_revert) if committed else None,
        "targets_absent": targets_absent,
        "targets_absent_distinct": True,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", default="/tmp/cov", help="directory holding the clones")
    ap.add_argument("--only", help="comma-separated owner/name to scan, instead of all twelve")
    ap.add_argument("--out", help="merge these rows into this JSON file")
    ap.add_argument("--since", help="only reverts on or after this date, as build.py takes it")
    ap.add_argument("--manifest", default=os.path.join(ROOT, "sampling", "clones-counting.json"),
                    help="the pinned clones this measurement was made on")
    ap.add_argument("--allow-other-heads", action="store_true",
                    help="scan even if a clone is not at the pinned HEAD")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tables-from", help="print the tables from this saved JSON instead of scanning")
    ap.add_argument("--paper", action="store_true",
                    help="rewrite the coverage tables in paper/paper.md between the markers")
    ap.add_argument("--frame2-paper", action="store_true",
                    help="write the 5.6 replication table into paper/paper.md from sampling/frame2.json")
    ap.add_argument("--frame2-check", action="store_true",
                    help="compare the 5.6 table against paper/paper.md and exit 1 if it differs")
    ap.add_argument("--check-paper", action="store_true",
                    help="compare the tables against paper/paper.md and exit 1 if they differ, "
                         "writing nothing")
    args = ap.parse_args()
    pinned = {}
    try:
        manifest = json.load(open(args.manifest, encoding="utf-8"))
        pinned = {r["repo"]: r["head_sha"] for r in manifest["repos"]}
    except (OSError, ValueError, KeyError):
        print("# no usable manifest at %s: HEADs are not pinned" % args.manifest, file=sys.stderr)
    if args.tables_from:
        rows = json.load(open(args.tables_from, encoding="utf-8"))
        if args.check_paper:
            raise SystemExit(_check_paper(rows))
        if args.paper:
            _write_paper(rows, args.tables_from)
            return
        _print_tables(rows)
        return
    if args.frame2_paper or args.frame2_check:
        rows = json.load(open(os.path.join(ROOT, "sampling", "frame2.json"), encoding="utf-8"))
        if args.frame2_check:
            raise SystemExit(_check_frame2(rows))
        _write_frame2(rows)
        return
    rows = []
    names = args.only.split(",") if args.only else REPOS
    for name in names:
        path = os.path.join(args.repos, name.replace("/", "_", 1))
        if not os.path.isdir(os.path.join(path, ".git")):
            print("# missing clone: %s" % path, file=sys.stderr)
            continue
        rc, head = git(path, ["rev-parse", "HEAD"])
        head = head.strip()
        if pinned.get(name) and head != pinned[name] and not args.allow_other_heads:
            raise SystemExit("%s is at %s but the manifest pins %s: check out the pinned commit, or "
                             "pass --allow-other-heads to measure a different clone"
                             % (name, head[:12], pinned[name][:12]))
        row = scan(path, name, args.since, pinned.get(name))
        rows.append(row)
        print("# %s at %s: %s candidates" % (
            name, row["head"][:12],
            "no baseline" if row["candidates"] is None else row["candidates"]), file=sys.stderr)
    if args.out or args.paper:
        # A missing clone used to drop its row, which showed. Merging into an existing frame keeps
        # the old row instead, so a partial scan silently republishes stale numbers and the paper
        # regenerates from them with no diff. Refuse a partial scan outright.
        try:
            have = json.load(open(args.out or os.path.join(ROOT, "sampling", "coverage.json")))
            known = {r["repo"] for r in have}
        except (OSError, ValueError, KeyError):
            known = set()
        problem = partial_scan_problem([r["repo"] for r in rows], known)
        if problem:
            raise SystemExit(problem)
    if args.out:
        try:
            have = json.load(open(args.out))
        except (OSError, ValueError):
            have = []
        by_repo = {r["repo"]: r for r in have}
        by_repo.update({r["repo"]: r for r in rows})
        # keep the frame's own order, so a table regenerated from this file is the same table the
        # scan prints. Sorting alphabetically reordered the paper's rows and made --tables-from
        # write a different paper from the one the scan writes.
        def order(name):
            return (REPOS.index(name), "") if name in REPOS else (len(REPOS), name)
        json.dump([by_repo[k] for k in sorted(by_repo, key=order)], open(args.out, "w"), indent=1)
        print("# %d repositories in %s" % (len(by_repo), args.out), file=sys.stderr)
    if args.paper:
        _write_paper(rows, "the clones")
        return
    if args.json:
        print(json.dumps(rows, indent=1))
        return
    _print_tables(rows)


LANGUAGES = {
    "pallets/flask": "Python", "pydantic/pydantic": "Python", "encode/httpx": "Python",
    "psf/black": "Python", "python-poetry/poetry": "Python", "jekyll/jekyll": "Ruby",
    "rubocop/rubocop": "Ruby", "google/guava": "Java", "spf13/cobra": "Go", "go-gorm/gorm": "Go",
    "serde-rs/serde": "Rust", "BurntSushi/ripgrep": "Rust", "axios/axios": "JavaScript",
    "expressjs/express": "JavaScript",
}


def _language(name):
    """The language for a repository in the replication frame, or a refusal.

    A hardcoded map feeding a published column should fail when it is missing an entry, not print a
    question mark in a table a reader is meant to trust.
    """
    try:
        return LANGUAGES[name]
    except KeyError:
        raise SystemExit("no language recorded for %s: add it to LANGUAGES in sampling/coverage.py, "
                         "or the table would print a question mark" % name)


def _frame2_table(rows):
    lines = ["| repository | language | branch | HEAD | commits | reverted changes | "
             "touch a source file | touch source and state a reason | share of those touching source |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: -r["union_screened"]):
        t = r["union_touching_source"]
        lines.append("| %s | %s | %s | %s | %d | %d | %d | %d | %s |" % (
            r["repo"], _language(r["repo"]), r["branch"], r["head"][:12], r["commits"],
            r["union_screened"], t, r["union_both"],
            ("%.0f%%" % (100.0 * r["union_both"] / t)) if t else "-"))
    return "\n".join(lines)


def _frame2_text(rows):
    text = open(os.path.join(ROOT, "paper", "paper.md"), encoding="utf-8").read()
    start, end = "<!-- frame2:tables -->", "<!-- frame2:end -->"
    i, j = text.index(start) + len(start), text.index(end)
    return text[:i] + "\n" + _frame2_table(rows) + "\n" + text[j:]


def _write_frame2(rows):
    # compute first: opening the file truncates it, and a raise after that leaves an empty paper
    text = _frame2_text(rows)
    open(os.path.join(ROOT, "paper", "paper.md"), "w", encoding="utf-8").write(text)
    print("rewrote the 5.6 table in paper/paper.md from sampling/frame2.json", file=sys.stderr)


def _check_frame2(rows):
    current = open(os.path.join(ROOT, "paper", "paper.md"), encoding="utf-8").read()
    if _frame2_text(rows) == current:
        return 0
    print("the 5.6 table in paper/paper.md does not match sampling/frame2.json", file=sys.stderr)
    return 1


def partial_scan_problem(scanned, known):
    """A message when a scan is about to republish rows it did not measure, else ""."""
    missing = sorted(set(known) - set(scanned))
    if not missing:
        return ""
    return ("this scan covered %d of the %d repositories in the frame; %s were not scanned, and "
            "writing the frame or the paper from a partial scan would republish their old numbers. "
            "Scan them, or pass --only with the full set."
            % (len(set(scanned)), len(set(known) | set(scanned)), ", ".join(missing)))


def _paper_text(rows):
    """The paper with its coverage tables replaced, without writing anything."""
    import io
    from contextlib import redirect_stdout
    buf = io.StringIO()
    with redirect_stdout(buf):
        _print_tables(rows)
    text = open(os.path.join(ROOT, "paper", "paper.md"), encoding="utf-8").read()
    start, end = "<!-- coverage:tables -->", "<!-- coverage:end -->"
    i, j = text.index(start) + len(start), text.index(end)
    return text[:i] + "\n" + buf.getvalue() + "\n" + text[j:]


def _check_paper(rows):
    """Exit status for --check-paper: 0 when the paper already matches, 1 when it does not."""
    current = open(os.path.join(ROOT, "paper", "paper.md"), encoding="utf-8").read()
    if _paper_text(rows) == current:
        return 0
    print("paper/paper.md does not match the frame: run --paper to regenerate it", file=sys.stderr)
    return 1


def _write_paper(rows, source):
    """The one place a frame becomes the paper's coverage tables.

    Both the scan path and --tables-from go through here. They used to carry their own copies and
    drifted: one printed a blank line first and the other did not, and the rows arrived in a
    different order, so the two wrote two different papers and "regenerates with zero diff" could
    not hold for both.
    """
    text = _paper_text(rows)
    open(os.path.join(ROOT, "paper", "paper.md"), "w", encoding="utf-8").write(text)
    print("rewrote the coverage tables in paper/paper.md from %s" % source, file=sys.stderr)


def _print_tables(rows):
    if rows and rows[0].get("since"):
        print("Window: reverts dated on or after %s.\n" % rows[0]["since"])
    keys = ("commits", "universe", "seen", "subject_revert_without_line",
            "seen_without_revert_subject", "unparsed", "unresolved", "candidates",
            "revert_of_revert")
    # a row outside the pinned manifest has no baseline, so those fields are null. Summing them
    # would raise, and printing a null as zero would invent a measurement.
    total = {k: sum(r[k] for r in rows if r.get(k) is not None) for k in keys}
    has = {k: any(r.get(k) is not None for r in rows) for k in keys}

    def cell(value):
        return "-" if value is None else "%d" % value
    print("| repository | branch | HEAD | commits | subject says revert | carries the line | "
          "subject revert, no line | line, no sha | seen, not kept as a candidate | candidates | "
          "revert of a revert |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print("| %s | %s | %s | %d | %d | %d | %d | %d | %s | %s | %s |" % (
            r["repo"], r["branch"], r["head"][:8], r["commits"], r["universe"], r["seen"],
            r["subject_revert_without_line"], r["unparsed"], cell(r["unresolved"]),
            cell(r["candidates"]), cell(r["revert_of_revert"])))
    print("| **all** | | | %d | %d | %d | %d | %d | %s | %s | %s |" % (
        total["commits"], total["universe"], total["seen"], total["subject_revert_without_line"],
        total["unparsed"],
        cell(total["unresolved"]) if has["unresolved"] else "-",
        cell(total["candidates"]) if has["candidates"] else "-",
        cell(total["revert_of_revert"]) if has["revert_of_revert"] else "-"))
    print("\nThe union population, with coverage as rows:\n")
    print("| | commits | touch source | state a reason | touch source and state a reason | share of all | share of those touching source |")
    print("|---|---|---|---|---|---|---|")
    U = sum(r["union_screened"] for r in rows)
    T = sum(r["union_touching_source"] for r in rows)
    B = sum(r["union_both"] for r in rows)
    print("| **union** | %d | %d | %d | %d | %.1f%% | %.1f%% |" % (
        U, T, sum(r["union_stating_reason"] for r in rows), B,
        100.0 * B / U, 100.0 * B / T))
    print("| the harness sees (carries the line) | %d | | | | %.1f%% of the union | |" % (
        sum(r["seen"] for r in rows), 100.0 * sum(r["seen"] for r in rows) / U))
    print("| it does not see (no line) | %d | | | | %.1f%% of the union | |" % (
        sum(r["missed"] for r in rows), 100.0 * sum(r["missed"] for r in rows) / U))
    print("| of those it sees: subject does not start with Revert | %d | | | | | |" % (
        sum(r["seen_without_revert_subject"] for r in rows)))
    print("| of those it sees: not kept as a candidate | %s | | | | | |" % (
        cell(sum(r["unresolved"] for r in rows if r["unresolved"] is not None))
        if has["unresolved"] else "-"))
    print("| of those: the named commit is absent from the clone | %d | | | | | |" % (
        sum(r["targets_absent"] for r in rows)))
    print("| of those it keeps: themselves reverted later | %s | | | | | |" % (
        cell(sum(r["revert_of_revert"] for r in rows if r["revert_of_revert"] is not None))
        if has["revert_of_revert"] else "-"))
    print("\nPer repository, over the union:\n")
    print("| repository | union | touch source | state a reason | both | share of those touching source |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        t = r["union_touching_source"]
        print("| %s | %d | %d | %d | %d | %s |" % (
            r["repo"], r["union_screened"], t, r["union_stating_reason"], r["union_both"],
            ("%.1f%%" % (100.0 * r["union_both"] / t)) if t else "-"))


if __name__ == "__main__":
    main()
