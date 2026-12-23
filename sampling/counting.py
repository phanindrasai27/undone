#!/usr/bin/env python3
"""The counting result: what 723 reverted changes in twelve projects actually say.

Reads sampling/screened.jsonl (written by sampling/screen.py) and prints the tables the paper
uses. Nothing here reads a label: every number is a property of a commit message or a diff, so
the result stands whether or not anybody ever audits the reasons for accuracy.

    python3 sampling/counting.py            # markdown tables on stdout
    python3 sampling/counting.py --json     # the same numbers as JSON

Wilson intervals are the 95% interval for a binomial proportion. They describe how much the
share could move if a different set of reverts of the same size were drawn from the same
projects; they say nothing about whether another set of projects would behave the same way,
because the projects were chosen, not sampled.
"""
import argparse
import json
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCREENED = os.path.join(ROOT, "sampling", "screened.jsonl")
Z = 1.959963984540054


def wilson(k, n, z=Z):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def pct(x):
    return "%.1f%%" % (100 * x)


def cell(k, n):
    lo, hi = wilson(k, n)
    return "%s; %s-%s" % (pct(k / n) if n else "-", pct(lo) if n else "-", pct(hi) if n else "-")


def share(k, n):
    lo, hi = wilson(k, n)
    return "%s (95%% CI %s to %s)" % (pct(k / n), pct(lo), pct(hi))


def load():
    rows = [json.loads(line) for line in open(SCREENED, encoding="utf-8") if line.strip()]
    for r in rows:
        rule = r["screen_rule"]
        r["touches_source"] = bool(r.get("src_paths")) and rule != "X6"
        r["stated_reason"] = rule == "" and r["touches_source"]
        r["silent"] = rule == "X5"
        r["no_source"] = rule == "X4"
        r["bot"] = rule == "X6"
    return rows


def group(rows, key):
    out = {}
    for r in rows:
        out.setdefault(r[key], []).append(r)
    return out


def tally(group_rows):
    n = len(group_rows)
    return {
        "reverted_changes": n,
        "stated_reason": sum(1 for r in group_rows if r["stated_reason"]),
        "no_reason": sum(1 for r in group_rows if r["silent"]),
        "no_source_file": sum(1 for r in group_rows if r["no_source"]),
        "bot": sum(1 for r in group_rows if r["bot"]),
        "touches_source": sum(1 for r in group_rows if r["touches_source"]),
        "flagged_revert_of_revert": sum(1 for r in group_rows if r.get("revert_itself_reverted")),
    }


def table(rows, key, label):
    groups = sorted(group(rows, key).items(), key=lambda kv: (-len(kv[1]), kv[0]))
    lines = ["| %s | reverted changes | state a reason | no reason beyond the mechanical line | touch no source file | say why, of those touching source |" % label,
             "|---|---|---|---|---|---|"]
    for name, g in groups:
        t = tally(g)
        lines.append("| %s | %d | %d (%s) | %d (%s) | %d (%s) | %s |" % (
            name, t["reverted_changes"],
            t["stated_reason"], cell(t["stated_reason"], t["reverted_changes"]),
            t["no_reason"], cell(t["no_reason"], t["reverted_changes"]),
            t["no_source_file"], cell(t["no_source_file"], t["reverted_changes"]),
            cell(t["stated_reason"], t["touches_source"])))
    t = tally(rows)
    lines.append("| **all** | %d | %d (%s) | %d (%s) | %d (%s) | %s |" % (
        t["reverted_changes"],
        t["stated_reason"], cell(t["stated_reason"], t["reverted_changes"]),
        t["no_reason"], cell(t["no_reason"], t["reverted_changes"]),
        t["no_source_file"], cell(t["no_source_file"], t["reverted_changes"]),
        cell(t["stated_reason"], t["touches_source"])))
    return "\n".join(lines)


def sensitivity(rows):
    """The two-repository sensitivity check, printed so the prose cannot drift from the data."""
    groups = sorted(group(rows, "repo").items(), key=lambda kv: -len(kv[1]))
    (a, ra), (b, rb) = groups[0], groups[1]
    t = tally(rows)
    keep = tally([r for r in rows if r["repo"] not in (a, b)])
    both = tally(ra + rb)
    rest_all = keep["stated_reason"] / keep["reverted_changes"]
    rest_src = keep["stated_reason"] / keep["touches_source"]
    pooled_all = t["stated_reason"] / t["reverted_changes"]
    pooled_src = t["stated_reason"] / t["touches_source"]
    return ("**Sensitivity to the two largest repositories.** %s and %s supply %d of the %d changes, "
            "%s of the corpus, and %d of the %d that touch source, %s. Dropping both leaves %d changes, "
            "%d of them touching source. The share that states a reason then falls from %s to %s of all "
            "reverted changes, and from %s to %s of those touching source: about %d points on the first "
            "cut and %d on the second. The direction of the finding does not depend on those two "
            "projects; its size does, and the rest of the corpus is more silent than the pooled figure "
            "suggests."
            % (a, b, both["reverted_changes"], t["reverted_changes"],
               pct(both["reverted_changes"] / t["reverted_changes"]),
               both["touches_source"], t["touches_source"],
               pct(both["touches_source"] / t["touches_source"]),
               keep["reverted_changes"], keep["touches_source"],
               "%s (%s)" % (pct(pooled_all), cell(t["stated_reason"], t["reverted_changes"]).split("; ")[1]),
               "%s (%s)" % (pct(rest_all), cell(keep["stated_reason"], keep["reverted_changes"]).split("; ")[1]),
               "%s (%s)" % (pct(pooled_src), cell(t["stated_reason"], t["touches_source"]).split("; ")[1]),
               "%s (%s)" % (pct(rest_src), cell(keep["stated_reason"], keep["touches_source"]).split("; ")[1]),
               round(100 * (pooled_all - rest_all)), round(100 * (pooled_src - rest_src))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--paper", action="store_true",
                    help="rewrite the tables in paper/paper.md between the counting markers")
    args = ap.parse_args()
    rows = load()
    t = tally(rows)
    langs = sorted({r["language"] for r in rows})
    payload = {
        "overall": t,
        "by_repository": {k: tally(v) for k, v in sorted(group(rows, "repo").items())},
        "by_language": {k: tally(v) for k, v in sorted(group(rows, "language").items())},
        "languages": langs,
        "source_touching": t["touches_source"],
    }
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
        return
    if args.paper:
        paper = os.path.join(ROOT, "paper", "paper.md")
        text = open(paper, encoding="utf-8").read()
        start, end = "<!-- counting:tables -->", "<!-- counting:end -->"
        i, j = text.index(start) + len(start), text.index(end)
        tables = table(rows, "language", "language")
        text = text[:i] + "\n\n" + tables + "\n\n" + text[j:]
        open(paper, "w", encoding="utf-8").write(text)
        # The per-repository table is a supplement, not the body: it is twelve rows of the same
        # quantity, and printing it beside the language table invites reading it as a second result.
        supp = os.path.join(ROOT, "paper", "supplement.md")
        try:
            stext = open(supp, encoding="utf-8").read()
        except OSError:
            stext = "# Supplement\n\n## Per-repository counts\n\n<!-- counting:supplement -->\n<!-- counting:end -->\n"
        si, sj = stext.index("<!-- counting:supplement -->") + len("<!-- counting:supplement -->"), stext.index("<!-- counting:end -->")
        stext = stext[:si] + "\n\n" + table(rows, "repo", "repository") + "\n\n" + stext[sj:]
        open(supp, "w", encoding="utf-8").write(stext)
        sstart, send = "<!-- sensitivity -->", "<!-- sensitivity:end -->"
        si2, sj2 = text.index(sstart) + len(sstart), text.index(send)
        text = open(paper, encoding="utf-8").read()
        text = text[:si2] + "\n" + sensitivity(rows) + "\n" + text[sj2:]
        open(paper, "w", encoding="utf-8").write(text)
        print(sensitivity(rows))
        print("rewrote the tables in %s and %s" % (paper, supp))
        return
    print("## The counting result\n")
    print("%d reverted changes across %d repositories and %d languages.\n"
          % (t["reverted_changes"], len(group(rows, "repo")), len(langs)))
    print("- %d state a reason **and** touch a source file: %s of all reverted changes."
          % (t["stated_reason"], share(t["stated_reason"], t["reverted_changes"])))
    print("- %d give no reason beyond the mechanical line: %s."
          % (t["no_reason"], share(t["no_reason"], t["reverted_changes"])))
    print("- %d touch no source file at all: %s."
          % (t["no_source_file"], share(t["no_source_file"], t["reverted_changes"])))
    print("- %d are a bot's: %s." % (t["bot"], share(t["bot"], t["reverted_changes"])))
    print("- Of the %d that touch source, %d state a reason: %s.\n"
          % (t["touches_source"], t["stated_reason"],
             share(t["stated_reason"], t["touches_source"])))
    print("Wilson 95% intervals. A cell reads `count (share; low-high)`. The interval is over "
          "reverted changes, so it covers sampling variation inside these projects and not the "
          "choice of projects.\n")
    print(table(rows, "repo", "repository") + "\n")
    print(table(rows, "language", "language") + "\n")
    reasons = [r["revert_reason"].strip() for r in rows if r["stated_reason"]]
    lengths = sorted(len(x) for x in reasons)
    short = sum(1 for x in reasons if len(x) < 60)
    pointer = re.compile(r"^\W*(see|refs?|fixes|close[sd]?|part of|follow-?up|gh-|#\d|https?://)", re.I)
    pointed = sum(1 for x in reasons if pointer.match(x) and len(x) < 160)
    print("\n### Pooled against per-repository\n")
    groups = [g for _, g in sorted(group(rows, "repo").items())]
    per_all = [tally(g) for g in groups]
    per_src = [(t["stated_reason"] / t["touches_source"]) for t in per_all if t["touches_source"]]
    per_each = [(t["stated_reason"] / t["reverted_changes"]) for t in per_all]
    print("The pooled share weights a repository by how many reverts it has, so spring-boot and "
          "rails decide most of it. Taking each repository as one observation instead: the "
          "unweighted mean is %s of all reverted changes and %s of those touching source, against "
          "%s and %s pooled. The per-repository figures above range from %s to %s, which is the "
          "honest spread behind one pooled number."
          % (pct(sum(per_each) / len(per_each)), pct(sum(per_src) / len(per_src)),
             pct(t["stated_reason"] / t["reverted_changes"]),
             pct(t["stated_reason"] / t["touches_source"]),
             pct(min(per_src)), pct(max(per_src))))
    print("\n### What a stated reason looks like\n")
    print("Of the %d, %d are under 60 characters (median %d, first quartile %d, third quartile %d), "
          "and %d state the reason only by pointing at one: `See gh-48929`, `Close #14669`, a URL. "
          "The other %d carry prose. The pointer/prose split is a mechanical reading of the text, "
          "not a judgement about whether the prose is correct."
          % (len(reasons), short, lengths[len(lengths) // 2],
             lengths[len(lengths) // 4], lengths[3 * len(lengths) // 4],
             pointed, len(reasons) - pointed))
    flagged = t["flagged_revert_of_revert"]
    print("%d of the %d are themselves reverted later; they are flagged, not excluded (SOP-1 X3)."
          % (flagged, t["reverted_changes"]))


if __name__ == "__main__":
    main()
