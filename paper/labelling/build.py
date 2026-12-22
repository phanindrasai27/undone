#!/usr/bin/env python3
"""Build the case data the labelling screen shows, from the clones and the GitHub API.

    GITHUB_TOKEN=... python3 paper/labelling/build.py            # writes cases-data.json
    GITHUB_TOKEN=... python3 paper/labelling/build.py --check    # verify it is reproducible

For each case in cases.json it records what a labeller needs and nothing else: the revert's
subject and body, the change's subject, date and diff, the files it touched, and any pull
request or issue the revert names, with its title, body and first comments. It records no tier,
no catchable_by, no truth line and nothing any check says, because a labeller who can see the
answer is not labelling.

A case whose commit cannot be fetched is reported as a post-draw exclusion rather than silently
dropped, and the report says which rule it hit.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CASES = os.path.join(ROOT, "paper", "labelling", "cases.json")
OUT = os.path.join(ROOT, "paper", "labelling", "cases-data.json")
DIFF_CAP = 60000
RECORD_CAP = 6000


def sh(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return p.returncode, p.stdout


def api(path, token):
    req = urllib.request.Request("https://api.github.com" + path,
                                 headers={"Accept": "application/vnd.github+json",
                                          "User-Agent": "undone-labelling"})
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.load(r), None
    except urllib.error.HTTPError as e:
        return None, e.code
    except Exception as e:
        return None, str(e)


def clone_dir(repo):
    return os.path.join(ROOT, "repos", repo.replace("/", "_", 1))


def diff_of(repo, sha):
    """(diff, why not). A merge has no combined patch, so diff it against its first parent."""
    path = clone_dir(repo)
    if not os.path.isdir(os.path.join(path, ".git")):
        return None, "no clone at repos/%s" % repo.replace("/", "_", 1)
    parents = sh(["git", "-C", path, "rev-list", "--parents", "-n", "1", sha])[1].split()
    if len(parents) > 2:
        rc, out = sh(["git", "-C", path, "diff", parents[1], parents[0]])
    else:
        rc, out = sh(["git", "-C", path, "show", "--format=", "--patch", sha])
    if rc != 0:
        return None, "git could not produce a diff for %s" % sha[:12]
    if not out.strip():
        return None, "the diff is empty for %s" % sha[:12]
    return out, None


def record(repo, revert_sha, body, token):
    """The pull request or issue the revert names, with its title, body and first comments.

    Projects write the reference in their own dialect: `#1234`, `gh-1234`, `Closes #1234`, or a
    bare URL to the pull request. All four are read, because the discussion is the evidence a
    labeller has for why the project undid the change.
    """
    refs = []
    text = body or ""
    for pattern in (r"(?:^|\s)#(\d{1,6})", r"\bgh-(\d{1,6})",
                    r"/(?:pull|issues)/(\d{1,6})", r"\b(?:PR|pull request)\s*#?(\d{1,6})"):
        for m in re.finditer(pattern, text, re.I):
            n = int(m.group(1))
            if n not in refs:
                refs.append(n)
    out = []
    for n in refs[:3]:
        issue, err = api("/repos/%s/issues/%d" % (repo, n), token)
        if err or not issue:
            out.append({"kind": "issue", "number": n, "title": "(not retrievable)", "body": ""})
            continue
        comments, _ = api("/repos/%s/issues/%d/comments?per_page=5" % (repo, n), token)
        out.append({
            "kind": "pull request" if issue.get("pull_request") else "issue",
            "number": n,
            "title": issue.get("title", ""),
            "state": issue.get("state", ""),
            "body": (issue.get("body") or "")[:RECORD_CAP],
            "comments": [{"by": (c.get("user") or {}).get("login", ""),
                          "body": (c.get("body") or "")[:1500]}
                         for c in (comments or [])[:5]],
        })
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""

    cases = json.load(open(CASES, encoding="utf-8"))
    out, excluded = {}, []
    for case_id, meta in sorted(cases["cases"].items()):
        repo, bad, revert = meta["repo"], meta["bad_sha"], meta["revert_sha"]
        diff, why = diff_of(repo, bad)
        if diff is None:
            excluded.append({"case": case_id, "rule": "1 or 2: no diff from the clone", "why": why})
            continue
        body = sh(["git", "-C", clone_dir(repo), "show", "-s", "--format=%B", revert])[1]
        subject = sh(["git", "-C", clone_dir(repo), "show", "-s", "--format=%s", revert])[1]
        if not body.strip():
            excluded.append({"case": case_id, "rule": "3: the revert body is empty", "why": "no body"})
            continue
        named = re.search(r"This reverts commit ([0-9a-f]{7,40})", body)
        if not named or not bad.startswith(named.group(1)):
            excluded.append({"case": case_id, "rule": "3: the revert does not name the commit",
                             "why": named.group(1)[:12] if named else "no line"})
            continue
        paths = sh(["git", "-C", clone_dir(repo), "show", "--format=", "--name-only", bad])[1].split()
        out[case_id] = {
            "repo": repo, "language": meta["language"],
            "bad_sha": bad, "revert_sha": revert,
            "bad_date": meta["bad_date"], "revert_date": meta["revert_date"],
            "bad_subject": meta["bad_subject"], "revert_subject": meta["revert_subject"],
            "revert_body": body[:RECORD_CAP],
            "paths": paths,
            "diff": diff[:DIFF_CAP],
            "diff_truncated": len(diff) > DIFF_CAP,
            # how much of the change the screen actually shows, so a labeller deciding on a
            # partial diff knows what fraction it is and how many files are missing
            "diff_total_chars": len(diff),
            "diff_shown_chars": min(len(diff), DIFF_CAP),
            "files_total": len(paths),
            "files_shown": diff[:DIFF_CAP].count("\ndiff --git") + (1 if diff.startswith("diff --git") else 0),
            "record": record(repo, revert, body + "\n" + subject, token),
        }
        print("built %s (%d bytes of diff, %d record items)"
              % (case_id, len(diff), len(out[case_id]["record"])), flush=True)

    payload = {"built_from": "paper/labelling/cases.json", "cases": out,
               "excluded": excluded, "diff_cap": DIFF_CAP}
    text = json.dumps(payload, indent=1, sort_keys=True) + "\n"
    if args.check:
        current = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        if current != text:
            sys.exit("cases-data.json is not what this build produces")
        print("cases-data.json matches")
        return
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("\nbuilt %d of %d, %d excluded" % (len(out), len(cases["cases"]), len(excluded)))
    for e in excluded:
        print("  EXCLUDED", e["case"], "-", e["rule"], "-", e["why"])


if __name__ == "__main__":
    main()
