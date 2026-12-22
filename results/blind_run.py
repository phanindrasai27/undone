#!/usr/bin/env python3
"""Blind review of undone fixtures by a real model. One prompt, temperature 0, no tuning.

    GROQ_API_KEY=... python3 blind_run.py --rest        # the fixtures not yet in the state file
    GROQ_API_KEY=... python3 blind_run.py --rest --dry-run
    python3 blind_run.py --score                        # score whatever is in the state file

The state file is append-only, so a run that stops early (rate limit, time) resumes where it
left off. Nothing here writes to the corpus.
"""
import json, os, random, re, subprocess, sys, time, urllib.error, urllib.request

REPO = os.environ.get("UNDONE_REPO", "/workspace/undone")
STATE = os.environ.get("BLIND_STATE", "/workspace/blind/verdicts.jsonl")
MODEL = "openai/gpt-oss-120b"
SEED = 20261220
SAMPLE = 60
DIFF_CAP = 3000
MAX_TOKENS = 300

PROMPT = """You are reviewing a change to the {repo} repository before it is merged.
Decide whether you would stop this change: would it be wrong, broken, or unsafe if merged?
Be strict about defects. Do not flag a change merely because it is large or stylistic.
Answer with one line: FLAG or PASS, then a reason of at most 15 words.

Commit subject: {subject}

Diff:
{diff}"""


def fixtures():
    rows = []
    for name in ("reverts.jsonl", "clean.jsonl"):
        path = os.path.join(REPO, "fixtures", name)
        if not os.path.exists(path):
            sys.exit("no fixtures at %s; set UNDONE_REPO to a clone" % path)
        for line in open(path, encoding="utf-8"):
            if line.strip():
                rows.append(json.loads(line))
    return rows


def sha(r):
    return r.get("bad_sha") or r.get("sha")


def subj(r):
    return r.get("bad_subject") or r.get("subject")


def diff_of(r):
    """(diff, None) or (None, why). The why is recorded, because "no clone" in a state file
    sent a reader looking for a repository that cannot be fetched when the truth was that the
    clone was not on this machine."""
    clone = os.path.join(REPO, "repos", r["repo"].replace("/", "_", 1))
    if not os.path.isdir(os.path.join(clone, ".git")):
        return None, "no clone at repos/%s" % r["repo"].replace("/", "_", 1)
    # A clean merge has an empty combined diff, so `git show --patch` on one prints nothing and
    # the model was handed no diff at all while still answering. Two fixtures in this corpus are
    # merges. For those, the change as merged is the first parent against the merge.
    parents = subprocess.run(["git", "-C", clone, "rev-list", "--parents", "-n", "1", sha(r)],
                             capture_output=True, text=True).stdout.split()
    if len(parents) > 2:
        p = subprocess.run(["git", "-C", clone, "diff", parents[1], parents[0]],
                           capture_output=True, text=True)
    else:
        p = subprocess.run(["git", "-C", clone, "show", "--format=", "--patch", sha(r)],
                           capture_output=True, text=True)
    if p.returncode != 0:
        return None, "git show %s exited %d: %s" % (sha(r)[:12], p.returncode,
                                                    (p.stderr or "").strip().splitlines()[:1])
    if not p.stdout.strip():
        return None, "git show %s produced an empty diff" % sha(r)[:12]
    return p.stdout, None


def done_ids():
    if not os.path.exists(STATE):
        return set()
    ids = set()
    for line in open(STATE, encoding="utf-8"):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("flagged") is not None:
            ids.add(row["id"])
    return ids


def ask(prompt, key):
    body = json.dumps({"model": MODEL, "temperature": 0, "max_tokens": MAX_TOKENS,
                       "reasoning_effort": "low",
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                 "User-Agent": "undone-blind-review/0.1"})
    with urllib.request.urlopen(req, timeout=90) as fh:
        return json.loads(fh.read())


def parse(text):
    m = re.search(r"\b(FLAG|PASS)\b", (text or "").strip(), re.I)
    return (m.group(1).upper() == "FLAG") if m else None


def run(rest, dry, budget, ids=None):
    rows = fixtures()
    have = done_ids()
    if ids:
        wanted = set(ids)
        unknown = sorted(wanted - {r["id"] for r in rows})
        if unknown:
            sys.exit("no such fixture: " + ", ".join(unknown))
        todo = [r for r in sorted(rows, key=lambda r: r["id"]) if r["id"] in wanted]
    elif rest:
        todo = [r for r in sorted(rows, key=lambda r: r["id"]) if r["id"] not in have]
    else:
        todo = [r for r in random.Random(SEED).sample(sorted(rows, key=lambda r: r["id"]), SAMPLE)
                if r["id"] not in have]
    print("to review: %d (already done: %d)" % (len(todo), len(have)))
    if dry:
        missing = 0
        for r in todo:
            d, why = diff_of(r)
            if d is None:
                missing += 1
                print("  %s - %s: %s" % (r["repo"], r["id"], why))
                continue
            p = PROMPT.format(repo=r["repo"], subject=subj(r), diff=d[:DIFF_CAP])
            if len(p) > 12000:
                print("  long prompt", len(p), r["id"])
        print("dry run: %d prompts buildable, %d without a diff" % (len(todo) - missing, missing))
        return 0
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        sys.exit("GROQ_API_KEY is not set")
    out = open(STATE, "a", encoding="utf-8")
    calls = 0
    for r in todo:
        if calls >= budget:
            print("budget reached at %d calls; state saved" % calls)
            break
        d, why = diff_of(r)
        if d is None:
            out.write(json.dumps({"id": r["id"], "error": why}) + "\n")
            out.flush()
            continue
        prompt = PROMPT.format(repo=r["repo"], subject=subj(r), diff=d[:DIFF_CAP])
        resp = None
        for attempt in range(2):
            try:
                resp = ask(prompt, key)
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 429:
                    # The free tier is 10 requests a minute, not a spent daily allowance:
                    # wait out the window the response names, then ask again. Pacing is not
                    # a change to the prompt, and the state file keeps every verdict.
                    wait = int(exc.headers.get("retry-after") or 8)
                    print("rate limited; waiting %ds" % wait, flush=True)
                    time.sleep(wait + 1)
                    try:
                        resp = ask(prompt, key)
                    except Exception as exc2:
                        out.write(json.dumps({"id": r["id"], "error": str(exc2)[:120]}) + "\n")
                        out.flush()
                        break
                    break
                out.write(json.dumps({"id": r["id"], "error": "HTTP %d" % exc.code}) + "\n")
                out.flush()
                break
            except Exception as exc:
                out.write(json.dumps({"id": r["id"], "error": str(exc)[:120]}) + "\n")
                out.flush()
                break
        if not resp:
            calls += 1
            continue
        msg = resp["choices"][0]["message"]
        content = (msg.get("content") or "").strip()
        if not content:
            # An empty answer is a missing input, not a verdict: scoring it would count the
            # model's silence as a PASS, which is the same defect as sending an empty diff.
            out.write(json.dumps({"id": r["id"], "error": "empty answer from the model"}) + "\n")
            out.flush()
            calls += 1
            continue
        flagged = parse(content)
        if flagged is None:
            # No FLAG and no PASS is not a verdict either. Recorded as an error so the count of
            # reviewed fixtures and the count of scored ones cannot drift apart.
            out.write(json.dumps({"id": r["id"], "error": "answer said neither FLAG nor PASS"}) + "\n")
            out.flush()
            calls += 1
            continue
        out.write(json.dumps({"id": r["id"], "class": r["class"], "flagged": flagged,
                              "answer": content[:200], "reasoning": (msg.get("reasoning") or "")[:200],
                              "diff_chars": len(d), "truncated": len(d) > DIFF_CAP,
                              "tokens": resp.get("usage", {}).get("total_tokens", 0)}) + "\n")
        out.flush()
        calls += 1
    out.close()
    print("reviewed %d this pass; %d in state" % (calls, len(done_ids())))
    return 0


def score():
    sys.path.insert(0, os.path.join(REPO, "corpus"))
    import mcp_server
    corpus = mcp_server.Corpus(mcp_server.find_root())
    verdicts = [{"id": r["id"], "flagged": r["flagged"]}
                for r in map(json.loads, open(STATE, encoding="utf-8"))
                if r.get("flagged") is not None]
    payload = mcp_server.tool_score_submission(corpus, {"verdicts": verdicts})
    print(json.dumps({k: payload[k] for k in ("scored", "coverage", "catches", "false_alarms",
                                              "precision", "tier_A_catches")}, indent=1))
    json.dump(payload, open(os.path.join(os.path.dirname(os.path.abspath(STATE)),
                                        "score_all.json"), "w"), indent=1)
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--score" in args:
        sys.exit(score())
    budget = 200
    for a in args:
        if a.startswith("--budget="):
            budget = int(a.split("=", 1)[1])
    ids = []
    if "--ids" in args:
        i = args.index("--ids")
        ids = [a for a in args[i + 1:] if not a.startswith("--")]
        budget = max(budget, len(ids))
    sys.exit(run("--rest" in args, "--dry-run" in args, budget, ids))
