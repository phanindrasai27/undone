#!/usr/bin/env python3
"""The rule tables in CONTRIBUTING.md, printed from the code that prints the rules.

    python3 tools/rules.py            print the section
    python3 tools/rules.py --write    rewrite the section in CONTRIBUTING.md

A contributor meets two sets of rule names: the comment on their pull request, which
`tools/fixture_guard.py` writes, and the lint in `corpus/verify.py`. Each file declares its rules
in `RULES`, and the ones that need a token or a clone in `REPOSITORY_RULES` and `CLONE_RULES`.
This prints the document from those declarations, so the table cannot describe a rule the code
does not print, and `tests/test_rule_names.py` fails when the document and the code disagree.
"""
import importlib.util
import os
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BEGIN = "<!-- rules-table:begin -->"
END = "<!-- rules-table:end -->"
DOC = os.path.join(ROOT, "CONTRIBUTING.md")
WIDTH = 100


def module(relative, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, relative))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


WORDS = {0: "none", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven",
         8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}


def words(n):
    """Small counts in words, because the sentences that carry them are prose."""
    return WORDS.get(n, str(n))


def table(rules):
    lines = ["| rule | what it checks |", "|---|---|"]
    for name, description in rules.items():
        lines.append("| `%s` | %s |" % (name, description))
    return lines


def section():
    guard = module("tools/fixture_guard.py", "fixture_guard")
    lint = module("corpus/verify.py", "verify")
    offline, token = guard.RULES, guard.REPOSITORY_RULES
    linted, cloned = lint.RULES, lint.CLONE_RULES
    lines = ["#### The comment on a pull request names these", ""]
    lines += table({**offline, **token})
    lines += ["",
              textwrap.fill(
                  "The first %s run without a token, which is why a pull request gets an answer "
                  "in seconds. The last %s are the repository reads, which `fixture-guard.yml` "
                  "supplies `GH_TOKEN` for." % (words(len(offline)), words(len(token))), WIDTH),
              "",
              "#### `corpus/verify.py` names these", ""]
    lines += table({**linted, **cloned})
    lines += ["",
              textwrap.fill(
                  "`--lint` prints the first %s, which is what `fixture.yml` runs on a pull "
                  "request. `corpus.yml` prints the last %s after cloning the pinned repositories."
                  % (words(len(linted)), words(len(cloned))), WIDTH)]
    return "\n".join(lines)


def main(argv):
    text = section()
    if "--write" not in argv:
        print(text)
        return 0
    with open(DOC, encoding="utf-8") as fh:
        whole = fh.read()
    start = whole.index(BEGIN) + len(BEGIN)
    end = whole.index(END)
    with open(DOC, "w", encoding="utf-8") as fh:
        fh.write(whole[:start] + "\n" + text + "\n" + whole[end:])
    print("rewrote the rule tables in CONTRIBUTING.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
