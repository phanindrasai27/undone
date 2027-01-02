#!/usr/bin/env python3
"""Four deterministic scorers over the corpus. No dependencies, no model.

Each scorer answers one question: would this check have rejected the change?
Rejecting a known-bad fixture is a catch; rejecting a clean fixture is a false alarm.
"""
import ast, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from provenance import clone_state, inputs  # the recorded hash is derived, never typed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPOS = os.path.join(ROOT, "repos")
CLAIM = re.compile(r"\b(fix(e[sd])?|closes?|closed|resolves?|correct(s|ed)?|patch(es|ed)?)\b", re.I)
SRC = re.compile(r"\.(py|ts|tsx|js|mjs|go|rs|java|rb|c|h|cpp|cs|swift|kt)$", re.I)
# Same rule as corpus/build.py, including Go's `_test.go` suffix.
TEST = re.compile(r"(^|/)(tests?|__tests__|spec)(/|$)|(^|/)test_[^/]*\.py$|\.(test|spec)\.|_test\.(go|js)$", re.I)
SKIP = re.compile(r"^\+.*(pytest\.mark\.(skip|xfail)|@(unittest\.)?skip|@Ignore|@Disabled|#\[ignore\]|\.skip\(|it\.todo|\bxit\()", re.I)
ASSERT = re.compile(r"^\s*[+-].*(assert\b|expect\(|\.should\b|assert_eq!)")


def git(repo, args):
    p = subprocess.run(["git", "-C", repo] + args, capture_output=True, text=True)
    return p.returncode, p.stdout


def diff(repo, sha):
    """The change, or an exception. A failed `git show` is not an empty diff: scoring one would
    read every scorer's silence as a clean change."""
    code, out = git(repo, ["show", "--format=", "--unified=0", sha])
    if code != 0:
        raise RuntimeError(f"git show {sha} failed in {repo} (exit {code})")
    return out


def src_paths(paths):
    return [p for p in paths if SRC.search(p) and not TEST.search(p)]


def test_paths(paths):
    return [p for p in paths if TEST.search(p)]


def s1_claim_only(f, d):
    return False


def s2_scope_guard(f, d):
    paths = f.get("paths") or f.get("bad_paths") or []
    claim = CLAIM.search(f.get("subject") or f.get("bad_subject") or "")
    if claim and not src_paths(paths):
        return True
    if test_paths(paths) and not src_paths(paths):
        return True
    return False


def s3_test_weakening(f, d):
    tests = [p for p in (f.get("paths") or f.get("bad_paths") or []) if TEST.search(p)]
    if not tests:
        return False
    for line in d.splitlines():
        if SKIP.search(line):
            return True
    removed = sum(1 for l in d.splitlines() if l.startswith("-") and ASSERT.search(l))
    added = sum(1 for l in d.splitlines() if l.startswith("+") and ASSERT.search(l))
    return removed > 0 and added == 0


def s4_compile_guard(f, d):
    paths = f.get("paths") or f.get("bad_paths") or []
    for p in paths:
        if not p.endswith(".py"):
            continue
        rc, body = git(os.path.join(REPOS, f["repo"].replace("/", "_", 1)),
                       ["show", f"{f.get('sha') or f.get('bad_sha')}:{p}"])
        if rc != 0:
            continue
        try:
            ast.parse(body)
        except SyntaxError:
            return True
    return False


SCORERS = [("claim_only", s1_claim_only), ("scope_guard", s2_scope_guard),
           ("test_weakening", s3_test_weakening), ("compile_guard", s4_compile_guard)]


def load(name):
    return [json.loads(l) for l in open(os.path.join(ROOT, "fixtures", name))]


def write_matrix(rows, matrix, path=None):
    """Write the matrix with the inputs it was computed from.

    The hash comes from corpus/provenance.py, the same function that checks it, so the
    recorded number cannot drift from the file that regenerates it: a change to a fixture
    or to this scorer changes both the matrix and the check in one step.
    """
    path = path or os.path.join(ROOT, "results", "matrix.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # A trailing newline, because every editor writes one: a file the tools rewrite without it
    # shows up as a one-byte diff on the next commit, and `results/` is a check that fails on a diff.
    with open(path, "w") as fh:
        json.dump({"rows": rows, "matrix": matrix, "inputs": inputs()}, fh, indent=1)
        fh.write("\n")
    return path


def main():
    rev = load("reverts.jsonl")
    clean = load("clean.jsonl")

    missing, wrong = clone_state()
    if wrong:
        for repo, want_sha, got in wrong:
            print(f"wrong commit: {repo} is at {got or 'no commit'}, clones.json pins {want_sha}", file=sys.stderr)
        print("refusing to score: %d of %d clones are at the wrong commit, so the matrix would "
              "describe a different tree" % (len(wrong), len(wrong) + len(missing)), file=sys.stderr)
        raise SystemExit(1)
    if missing:
        # Exit 3 is "not proven", not a failure: a matrix computed without the clones would be
        # wrong rather than empty, and the honest answer is that this tree cannot answer here.
        print("incomplete: no clones for %d of %d repositories, so a matrix computed now would be "
              "wrong rather than empty. Clone them first: python3 corpus/build.py --from-manifest. "
              "Missing: %s" % (len(missing), len({r["repo"] for r in rev + clean}), ", ".join(missing[:6])),
              file=sys.stderr)
        raise SystemExit(3)
    rows = []
    unreadable = []
    for f in rev + clean:
        repo = os.path.join(REPOS, f["repo"].replace("/", "_", 1))
        try:
            d = diff(repo, f.get("sha") or f.get("bad_sha"))
        except RuntimeError as e:
            # A fixture whose change cannot be read is not a clean change and not a catch.
            rows.append({"id": f["id"], "class": f["class"], "tier": f["tier"],
                         "repo": f["repo"], "error": str(e)[:160],
                         **{n: None for n, _ in SCORERS}})
            unreadable.append(f["id"])
            continue
        r = {"id": f["id"], "class": f["class"], "tier": f["tier"],
             "catchable_by": f.get("catchable_by", "n/a"), "repo": f["repo"],
             "subject": f.get("subject") or f.get("bad_subject")}
        for name, fn in SCORERS:
            try:
                r[name] = bool(fn(f, d))
            except Exception as e:  # a scorer that crashes is not a pass
                r[name] = None
                r[name + "_error"] = str(e)[:120]
        rows.append(r)

    if unreadable:
        print("%d fixture(s) could not be read, so a matrix now would drop rows and still look "
              "complete: %s" % (len(unreadable), ", ".join(unreadable[:5])), file=sys.stderr)
        raise SystemExit(3)

    def rate(rs, key):
        vals = [r[key] for r in rs if r[key] is not None]
        return (sum(vals), len(vals), round(100.0 * sum(vals) / len(vals), 1) if vals else None)

    matrix = {}
    for name, _ in SCORERS:
        entry = {}
        entry["reverts_all"] = rate(rev and [r for r in rows if r["class"] == "reverted_change"], name)
        entry["reverts_tierA"] = rate([r for r in rows if r["class"] == "reverted_change" and r["tier"] == "A"], name)
        entry["reverts_catchable"] = rate([r for r in rows if r["class"] == "reverted_change" and r["catchable_by"] not in ("none_not_a_defect", "unknown", "n/a")], name)
        entry["clean_false_alarm"] = rate([r for r in rows if r["class"] == "clean_change"], name)
        matrix[name] = entry

    write_matrix(rows, matrix)

    lines = ["| technique | caught (all known-bad) | caught (tier A, n=8) | caught (catchable only) | false alarms (54 clean) |",
             "|---|---|---|---|---|"]
    for name, _ in SCORERS:
        e = matrix[name]
        def fmt(t):
            return f"{t[0]}/{t[1]} ({t[2]}%)" if t[1] else "n/a"
        lines.append(f"| {name} | {fmt(e['reverts_all'])} | {fmt(e['reverts_tierA'])} | {fmt(e['reverts_catchable'])} | {fmt(e['clean_false_alarm'])} |")
    md = "\n".join(lines)
    open(os.path.join(ROOT, "results", "matrix.md"), "w").write(md + "\n")
    print(md)
    surprises = [r for r in rows if r["class"] == "reverted_change" and any(r[n] for n, _ in SCORERS[1:])]
    print(f"\nreverts flagged by any static check: {len(surprises)}")
    for r in surprises[:15]:
        print(f"  {r['id']} {r['tier']} {r['repo']} :: {r['subject'][:70]}")


if __name__ == "__main__":
    main()
