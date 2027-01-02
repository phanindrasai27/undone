"""The rule names in CONTRIBUTING.md are the names the code prints.

A contributor whose comment says `on-default-branch` looks that name up in CONTRIBUTING.md, and
the table there promised `branch`: it restated the code, and it had drifted from it in five rows.
`tools/rules.py` prints the section from the declarations in `tools/fixture_guard.py` and
`corpus/verify.py`, and these tests hold the three ends together: the names the guard declares,
the names it really prints when it refuses a row, and the text in the document.
"""
import ast
import importlib.util
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "tools", "fixture_guard.py")
RULES = os.path.join(ROOT, "tools", "rules.py")
CONTRIBUTING = os.path.join(ROOT, "CONTRIBUTING.md")


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = load(GUARD, "fixture_guard")
rules = load(RULES, "rules")
DECLARED = set(guard.RULES) | set(guard.REPOSITORY_RULES)


def fixture(sha8, repo="example/project", subject="a change"):
    return {
        "id": "rev-%s-%s" % (repo.replace("/", "_"), sha8),
        "class": "reverted_change",
        "repo": repo,
        "url": "https://github.com/%s/commit/%s" % (repo, sha8 * 5),
        "bad_sha": sha8 * 5,
        "bad_date": "2024-01-01",
        "bad_subject": subject,
        "revert_sha": sha8 + ("f" * 32),
        "revert_date": "2024-01-02",
        "revert_subject": 'Revert "%s"' % subject,
        "revert_reason": "the reason the project gave",
        "bad_paths": ["pkg/mod.py"],
        "src_paths": ["pkg/mod.py"],
        "truth": "commit %s was merged and later reverted; the change was wrong" % (sha8 * 5),
        "tier": "A",
        "catchable_by": "suite_run",
        "catchable": True,
        "catchable_why": "a test in the reverted commit fails without the change",
        "contributor": "example",
        "repro": ["git -C <repo> show %s" % (sha8 * 5), "git -C <repo> show %s" % (sha8 + ("f" * 32))],
    }


def control(sha8):
    return {"id": "clean-example_project-%s" % sha8, "class": "clean_change",
            "repo": "example/project", "sha": sha8 + ("a" * 32), "tier": "D",
            "bad_paths": ["pkg/mod.py"], "contributor": "example",
            "truth": "this change was never reverted",
            "repro": ["git -C <repo> show %s" % (sha8 + ("a" * 32))]}


class FakeGitHub:
    """The four reads the guard makes, answered from what the test hands it."""

    def __init__(self, commits=None, compare="ahead", search=0, items=None):
        self.commits = commits or {}
        self.compare = compare
        self.search = search
        self.items = items or []

    def get(self, path):
        if path.startswith("/search/commits"):
            return {"total_count": self.search, "items": self.items}, None
        if "/compare/" in path:
            return {"status": self.compare}, None
        for sha, answer in self.commits.items():
            if path.endswith("/" + sha):
                return answer
        return None, 404


def commit(message):
    return {"commit": {"message": message}}, None


class RuleNameTest(unittest.TestCase):
    def printed(self, row, base=(), **fake):
        index = guard.index({r["id"]: r for r in base})
        return {rule for rule, _ in guard.check_row(row, index, FakeGitHub(**fake), False)}

    def cases(self):
        """One row per rule, each otherwise valid, so the rule it names is the only one that fires."""
        row = fixture("0123abcd")
        clean = control("0123abcd")
        return [
            ("shape", dict(row, **{"class": "nope"}), (), {}),
            ("contributor", {k: v for k, v in row.items() if k != "contributor"}, (), {}),
            ("truth", dict(row, truth=" "), (), {}),
            ("duplicate", dict(row, id="rev-example_other-0123abcd"), (row,), {}),
            ("tier", dict(row, revert_reason=""), (), {}),
            ("catchable", dict(row, catchable_by="unknown"), (), {}),
            ("repro", dict(row, repro=["git -C <repo> show HEAD"]), (), {}),
            ("commit-exists", row, (), {}),
            ("revert-names-target", row, (), {"commits": {
                row["bad_sha"]: commit("a change"),
                row["revert_sha"]: commit("Revert something")}}),
            ("on-default-branch", row, (), {"compare": "diverged", "commits": {
                row["bad_sha"]: commit("a change"),
                row["revert_sha"]: commit('Revert "a change"\n\nThis reverts commit %s.' % row["bad_sha"])}}),
            # The search returns the control's own commit for its own sha; a pairing is a
            # different commit whose body names it.
            ("control-pairing", clean, (), {"search": 2, "items": [
                {"sha": clean["sha"], "commit": {"message": "a change"}},
                {"sha": "ffff0000" + clean["sha"][8:],
                 "commit": {"message": 'Revert "a change"\n\nThis reverts commit %s.' % clean["sha"]}}],
                "commits": {clean["sha"]: commit("a change")}}),
        ]

    def test_every_declared_rule_is_one_the_guard_prints(self):
        printed = set()
        for name, row, base, fake in self.cases():
            with self.subTest(rule=name):
                got = self.printed(row, base, **fake)
                self.assertIn(name, got, "no row here is refused by %s; it printed %s" % (name, sorted(got)))
                printed |= got
        self.assertEqual(printed, DECLARED,
                         "the guard prints a rule that is not declared, or declares one it never prints")

    def test_the_guard_declares_every_name_it_appends(self):
        tree = ast.parse(open(GUARD, encoding="utf-8").read())
        appended = set()
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "append" and node.args):
                continue
            argument = node.args[0]
            if not isinstance(argument, ast.Tuple):
                continue
            # problems.append((rule, message)) and findings.append((where, rule, message))
            position = {2: 0, 3: 1}.get(len(argument.elts))
            if position is None:
                continue
            element = argument.elts[position]
            if isinstance(element, ast.Constant) and isinstance(element.value, str):
                appended.add(element.value)
        self.assertEqual(appended, DECLARED,
                         "a rule string is appended that is not declared, or declared and never appended")

    def test_the_document_is_the_one_this_prints(self):
        printed = subprocess.run([sys.executable, RULES], capture_output=True, text=True)
        self.assertEqual(printed.returncode, 0, printed.stderr)
        with open(CONTRIBUTING, encoding="utf-8") as fh:
            document = fh.read()
        start = document.index(rules.BEGIN) + len(rules.BEGIN)
        end = document.index(rules.END)
        self.assertEqual(document[start:end].strip(), printed.stdout.strip(),
                         "run `python3 tools/rules.py --write` to bring CONTRIBUTING.md up to date")


if __name__ == "__main__":
    unittest.main()
