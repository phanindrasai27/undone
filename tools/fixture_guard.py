#!/usr/bin/env python3
"""The bar a submitted fixture has to clear, checked on a pull request.

It reads the pull request, never runs it. The submitted rows are parsed as JSON and compared
with the rows on the base branch; the only network calls are GitHub reads: does the commit
exist, does the revert body name it, is it on the default branch, does any revert name a
control. No submitted file is imported, executed or checked out, so a pull request cannot run
code here.

    python3 tools/fixture_guard.py --base fixtures-base --head fixtures-head \\
        --changed /tmp/files.txt [--offline]

`--base` and `--head` are directories holding reverts.jsonl and clean.jsonl. The workflow fills
them from the API. `--offline` skips the GitHub reads, which is what the unit test uses.

Exit 0 when every new row clears the bar, 1 when something does not, and the markdown it writes
names the rule, so the comment on the pull request says what to fix rather than that something
is wrong.

A submitted line that cannot be read as a row is a refusal, named by file and line, and not a
row to skip: dropping it made the guard answer "no fixture rows changed" to a pull request that
had changed one, which reported success on the input the guard exists to refuse.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ID = re.compile(r"^(rev|clean)-.+-(?P<sha8>[0-9a-f]{8})$")
SHA8 = re.compile(r"^[0-9a-f]{8}$")
CHECKS = ("suite_run", "downstream_suite", "static_check")
CATCHABLE = CHECKS + ("none_not_a_defect", "unknown")
FILES = ("reverts.jsonl", "clean.jsonl")
API = "https://api.github.com"

# Every rule this file can print, in the order a submission meets them, split by whether the
# check needs the token the workflow supplies. CONTRIBUTING.md's table is printed from these two
# by `python3 tools/rules.py --write`, and `tests/test_rule_names.py` fails when a name the guard
# prints is missing here or when the document has fallen behind them.
RULES = {
    "shape": "the line is one JSON object, with a `class`, an `id`, a `repo` and the paths the change touched",
    "contributor": "the row names who added it, so `corpus/contributors.py` can print the credits",
    "truth": "the row says what was wrong, and where the record says so",
    "duplicate": "neither commit is already a fixture, and no control is also a reverted change",
    "tier": "tier A has a reason in `revert_reason`, tier B and C say `unknown`, and a control is tier D",
    "catchable": "tier A says what could catch it, and the `catchable` flag agrees with `catchable_by`",
    "repro": "the commands mention the change they re-derive",
}
REPOSITORY_RULES = {
    "commit-exists": "the commit is in the repository the row names",
    "revert-names-target": "the revert body says `This reverts commit <sha>` and names this change",
    "on-default-branch": "the revert is in the default branch's history",
    "control-pairing": "no commit in the repository reverts a control",
}


def load(path):
    """The rows in a fixture directory, and the lines that could not become one.

    A line that is not JSON, is not an object, or carries no `id` comes back as unreadable rather
    than being skipped. It is not a row, so no field rule can speak about it, and the only thing
    that can be said about it is where it is and why it did not get further.
    """
    rows = {}
    unreadable = []
    if not os.path.isdir(path):
        return rows, unreadable
    for name in FILES:
        full = os.path.join(path, name)
        if not os.path.exists(full):
            continue
        with open(full, encoding="utf-8") as fh:
            for number, line in enumerate(fh, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)  # data, not code: nothing here is executed
                except ValueError as e:
                    unreadable.append((name, number, "not JSON: %s at column %d" % (e.msg, e.colno)))
                    continue
                if not isinstance(row, dict):
                    unreadable.append((name, number, "not a JSON object, and a fixture is one object per line"))
                    continue
                row_id = row.get("id")
                if not isinstance(row_id, str) or not row_id.strip():
                    unreadable.append((name, number, "no `id`, so the row cannot be named: a fixture is "
                                                     "`rev-<owner_repo>-<revert sha8>` or `clean-<owner_repo>-<sha8>`"))
                    continue
                rows[row_id] = row
    return rows, unreadable


class GitHub:
    def __init__(self, token):
        self.token = token

    def get(self, path):
        req = urllib.request.Request(API + path, headers={
            "Authorization": "Bearer " + self.token,
            "Accept": "application/vnd.github+json",
            "User-Agent": "undone-fixture-guard",
        })
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r), None
        except urllib.error.HTTPError as e:
            return None, e.code
        except Exception as e:  # a network failure is not a pass
            return None, str(e)


def key(row, *fields):
    for f in fields:
        v = (row.get(f) or "").strip()
        if v:
            return v[:12]
    return ""


def check_row(row, base_index, gh, offline):
    """Every rule for one submitted row. Returns a list of (rule, message)."""
    problems = []
    cls = row.get("class")
    if cls not in ("reverted_change", "clean_change"):
        return [("shape", "class must be reverted_change or clean_change, not %r" % cls)]

    m = ID.match(row.get("id", ""))
    if not m:
        problems.append(("shape", "id must be rev-<owner_repo>-<revert sha8> or clean-<owner_repo>-<sha8>"))
    else:
        named = (row.get("revert_sha") or row.get("sha") or "")[:8]
        if not SHA8.match(m.group("sha8")) or (named and m.group("sha8") != named):
            problems.append(("shape", "the id ends in %s but the row names a commit starting %s"
                             % (m.group("sha8"), named or "?")))
    if not (row.get("repo") or "").strip():
        problems.append(("shape", "repo is empty"))
    if not (row.get("contributor") or "").strip():
        problems.append(("contributor", "add `contributor` with the name you want printed by corpus/contributors.py"))
    if not (row.get("truth") or "").strip():
        problems.append(("truth", "add a `truth` line: what was wrong, and where the record says so"))
    if not (row.get("bad_paths") or row.get("paths")):
        problems.append(("shape", "no paths: a fixture needs the files the change touched"))

    # duplicates, by id and by either commit, against the rows already on the base branch.
    # An id is compared whole; a sha is compared on its first twelve characters, which is what
    # every fixture in the corpus records.
    #
    # A row whose id is already on the base branch is an edit of that fixture, so every field of
    # it collides with itself. Only a row with a new id can be a duplicate, which is the rule a
    # contribution needs; applying it to edits reported every corrected fixture as a copy of
    # itself and failed the check on any change to an existing row.
    row_id = (row.get("id") or "").strip()
    if not (row_id and row_id in base_index.get("id", {})):
        for field in ("id", "bad_sha", "revert_sha", "sha"):
            k = row.get(field) or ""
            k = k if field == "id" else k[:12]
            if k and k in base_index.get(field, {}):
                problems.append(("duplicate", "this %s is already a fixture as %s"
                                 % (field, base_index[field][k])))

    reason = (row.get("revert_reason") or "").strip()
    cb = row.get("catchable_by")
    if cls == "reverted_change":
        if row.get("tier") == "A" and not reason:
            problems.append(("tier", "tier A says the revert states a reason, but `revert_reason` is empty"))
        if row.get("tier") in ("B", "C") and cb != "unknown":
            problems.append(("tier", "tier %s states no reason, so `catchable_by` must be unknown" % row.get("tier")))
        if row.get("tier") not in ("A", "B", "C"):
            problems.append(("tier", "tier must be A, B or C for a reverted change"))
        if cb not in CATCHABLE:
            problems.append(("catchable", "`catchable_by` must be one of %s" % ", ".join(CATCHABLE)))
        if bool(row.get("catchable")) != (cb in CHECKS):
            problems.append(("catchable", "the `catchable` flag disagrees with `catchable_by`"))
        if not (row.get("catchable_why") or "").strip():
            problems.append(("catchable", "`catchable_why` is empty, so the label has no evidence"))
        if row.get("bad_sha") not in " ".join(row.get("repro") or []):
            problems.append(("repro", "the `repro` commands do not name the change they re-derive"))
    else:
        if row.get("tier") not in ("D", None, "n/a"):
            problems.append(("tier", "a control is tier D"))
        if cb not in (None, "n/a"):
            problems.append(("catchable", "a control has no `catchable_by` label"))

    if offline or not gh or not row.get("repo"):
        return problems

    repo = row["repo"]
    if cls == "reverted_change":
        bad, revert = row.get("bad_sha", ""), row.get("revert_sha", "")
        meta, err = gh.get("/repos/%s/commits/%s" % (repo, bad))
        if err:
            problems.append(("commit-exists", "github.com/%s has no commit %s (%s)" % (repo, bad[:12], err)))
            return problems
        body, err = gh.get("/repos/%s/commits/%s" % (repo, revert))
        if err:
            problems.append(("commit-exists", "github.com/%s has no commit %s (%s)" % (repo, revert[:12], err)))
            return problems
        message = (body or {}).get("commit", {}).get("message", "")
        named = re.search(r"This reverts commit ([0-9a-f]{7,40})", message)
        if not named:
            problems.append(("revert-names-target", "the body of %s does not say `This reverts commit <sha>`" % revert[:12]))
        elif not bad.startswith(named.group(1)):
            problems.append(("revert-names-target", "the revert names %s, and the row says %s"
                             % (named.group(1)[:12], bad[:12])))
        cmp, err = gh.get("/repos/%s/compare/%s...%s" % (repo, revert, "HEAD"))
        if err:
            problems.append(("on-default-branch", "could not compare %s with the default branch (%s)" % (revert[:12], err)))
        elif (cmp or {}).get("status") not in ("ahead", "identical"):
            problems.append(("on-default-branch", "%s is not in the default branch's history" % revert[:12]))
    else:
        sha = row.get("sha", "")
        meta, err = gh.get("/repos/%s/commits/%s" % (repo, sha))
        if err:
            problems.append(("commit-exists", "github.com/%s has no commit %s (%s)" % (repo, sha[:12], err)))
            return problems
        found, err = gh.get("/search/commits?q=%s" % urllib.parse.quote(
            'repo:%s "This reverts commit %s"' % (repo, sha[:12])))
        if err:
            problems.append(("control-pairing", "could not search %s for a revert naming %s (%s)"
                             % (repo, sha[:12], err)))
        elif found is not None:
            # The commit search matches on the sha token, so the control's own commit comes back
            # when you search for its own sha: four controls were reported as reverting themselves.
            # A match counts only when a different commit's body really names this one.
            reverts = []
            for item in found.get("items", []):
                if item.get("sha", "").startswith(sha[:12]):
                    continue
                message = (item.get("commit") or {}).get("message", "")
                if any(named.startswith(sha[:12])
                       for named in re.findall(r"This reverts commit ([0-9a-f]{7,40})", message)):
                    reverts.append(item["sha"])
            if reverts:
                problems.append(("control-pairing", "a commit in %s reverts %s, so it cannot be a control: %s"
                                 % (repo, sha[:12], reverts[0][:12])))
    return problems


def index(rows):
    idx = {"id": {}, "bad_sha": {}, "revert_sha": {}, "sha": {}}
    for row in rows.values():
        for field in idx:
            k = row.get(field) or ""
            k = k if field == "id" else k[:12]
            if k:
                idx[field][k] = row["id"]
    return idx


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True, help="directory holding the base branch's fixtures")
    ap.add_argument("--head", required=True, help="directory holding the pull request's fixtures")
    ap.add_argument("--changed", help="file with the changed file names, one per line")
    ap.add_argument("--offline", action="store_true", help="skip the GitHub reads")
    ap.add_argument("--out", help="write the markdown here as well as to stdout")
    args = ap.parse_args()

    # only the head's unreadable lines are findings: a base branch that cannot be read is the
    # repository's own problem, and the suite that runs on it fails there rather than in a comment
    # on somebody else's pull request
    base, _ = load(args.base)
    head, unreadable = load(args.head)
    base_index = index(base)

    # A row whose id is new but whose change is not is a rename, not an addition. Without this,
    # correcting a fixture's id (a typo in the repo name, say) looked like adding a fixture that
    # duplicates the one it replaced, and the contributor was told to undo their own fix.
    gone = {i: r for i, r in base.items() if i not in head}
    replaced = {}
    for i, r in gone.items():
        sha = r.get("bad_sha") or ""
        if sha and sha not in replaced:
            replaced[sha] = i
    renamed, added = [], []
    for i, r in head.items():
        if i in base:
            continue
        if (r.get("bad_sha") or "") in replaced:
            renamed.append(r)
        else:
            added.append(r)
    renamed_from = {r["id"]: replaced[r["bad_sha"]] for r in renamed}
    edited = [r for i, r in head.items() if i in base and base[i] != r]
    removed = [i for i in gone if i not in renamed_from.values()]

    gh = None
    if not args.offline:
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if not token:
            print("no GH_TOKEN, so the repository checks cannot run; the row rules still did")
        else:
            gh = GitHub(token)

    findings = [("%s:%d" % (name, number), "shape", message)
                for name, number, message in unreadable]
    for row in added + edited + renamed:
        # a renamed row is compared against everything on the base branch except the row it
        # replaces, which is the one it would otherwise collide with on every field
        index_for_row = base_index
        if row.get("id") in renamed_from:
            drop = renamed_from[row["id"]]
            index_for_row = {field: {k: v for k, v in values.items() if v != drop}
                             for field, values in base_index.items()}
        for rule, message in check_row(row, index_for_row, gh, args.offline):
            findings.append((row.get("id", "?"), rule, message))

    lines = ["<!-- undone-fixture-guard -->", "## Fixture check", ""]
    if not added and not edited and not renamed and not removed and not unreadable:
        lines += ["No fixture rows changed in this pull request, so there is nothing to check here.",
                  "The suite and the corpus job still run."]
    else:
        summary = "%d added, %d edited, %d renamed, %d removed." % (
            len(added), len(edited), len(renamed), len(removed))
        if unreadable:
            summary += " %d line%s could not be read as a row." % (
                len(unreadable), "" if len(unreadable) == 1 else "s")
        lines += [summary, ""]
        if findings:
            lines += ["| fixture | rule | what to fix |", "|---|---|---|"]
            for fid, rule, message in findings:
                lines.append("| `%s` | `%s` | %s |" % (fid, rule, message))
            lines += ["", "The rules and what each one means: `CONTRIBUTING.md`."]
        else:
            lines += ["Every rule that can be checked here passed. `corpus.yml` re-derives the row "
                      "against the repository, which is the part that needs the clones."]
        if removed:
            lines += ["", "Removed: %s. Removing a fixture changes the counts on the front page, "
                      "so the page, `fixtures/manifest.json` and `results/` have to move with it."
                      % ", ".join("`%s`" % r for r in sorted(removed))]
    text = "\n".join(lines) + "\n"
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
