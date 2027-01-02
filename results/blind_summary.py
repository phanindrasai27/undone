#!/usr/bin/env python3
"""Write results/blind-run.json from the verdict files the blind-run report is built from.

    python3 results/blind_summary.py            # rewrite results/blind-run.json
    python3 results/blind_summary.py --check    # exit 1 if the committed file is out of date

Every rate in the file comes from corpus/mcp_server.py's scorer, which is the one the report
and the paper quote. Nothing here counts a catch or a false alarm itself: it picks the rows
that belong to each run, asks the scorer, and writes the answer down. That is the whole point
of the file - the numbers in results/blind-run.md stop being a transcription and become
something CI can compare against.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
RUN1 = os.path.join(RESULTS, "blind-verdicts-run1.jsonl")
BOTH = os.path.join(RESULTS, "blind-verdicts.jsonl")
OUT = os.path.join(RESULTS, "blind-run.json")


def verdicts(path):
    """The rows that carry a verdict. An error row is not a review and is not scored."""
    rows = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
    return [r for r in rows if r.get("flagged") is not None]


def fraction(text):
    covered, of = text.split("/")
    return {"covered": int(covered), "of": int(of)}


def build():
    sys.path.insert(0, os.path.join(ROOT, "corpus"))
    import mcp_server

    corpus = mcp_server.Corpus(mcp_server.find_root())
    both, run1 = verdicts(BOTH), verdicts(RUN1)
    seen = {r["id"] for r in run1}
    runs = {"run1": run1, "run2": [r for r in both if r["id"] not in seen], "both": both}

    out = {
        "what": "the blind review in results/blind-run.md, as numbers a program can read",
        "model": "openai/gpt-oss-120b",
        "scorer": "corpus/mcp_server.py tool_score_submission",
        "sources": {"run1": os.path.relpath(RUN1, ROOT), "both": os.path.relpath(BOTH, ROOT)},
        "runs": {},
    }
    for name, rows in runs.items():
        payload = mcp_server.tool_score_submission(
            corpus, {"verdicts": [{"id": r["id"], "flagged": r["flagged"]} for r in rows]})
        coverage = payload["coverage"]
        reverted = sum(1 for r in rows if r.get("class") == "reverted_change")
        out["runs"][name] = {
            "reviewed": payload["scored"],
            "reverted_covered": fraction(coverage["reverted_changes"]),
            "clean_covered": fraction(coverage["clean_changes"]),
            "catches": payload["catches"],
            "false_alarms": payload["false_alarms"]["controls"],
            "precision": payload["precision"],
            "base_rate": {"reverted": reverted, "reviewed": len(rows),
                          "rate": round(100.0 * reverted / len(rows), 1)},
        }
    return out


def main(argv):
    payload = build()
    text = json.dumps(payload, indent=1) + "\n"
    if "--check" in argv:
        try:
            current = open(OUT, encoding="utf-8").read()
        except OSError:
            current = ""
        if current != text:
            print("results/blind-run.json is out of date; run `make blind-summary`", file=sys.stderr)
            return 1
        print("results/blind-run.json matches the verdict files")
        return 0
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("wrote %s" % os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
