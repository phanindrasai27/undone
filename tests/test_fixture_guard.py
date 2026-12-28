"""The guard has to tell a correction from a copy.

The duplicate rule exists so a contribution cannot add a fixture the corpus already has. It used
to fire on the row itself: an edited fixture collides with its own id, its own commits and its own
sha, so correcting a label failed the check and the comment on the pull request named every field
of that one row as a duplicate. These tests hold both directions: editing an existing fixture
passes, and adding a row that reuses an existing commit fails.

The contributor rule is held here for the same reason. `tests/test_fixtures.py` and
`corpus/contributors.py` both read rows that are already in the corpus, so neither of them can see
a submission that arrives without a name, and a guard that dropped the rule stayed green. These
tests run the guard over a submitted row that omits the field and one that leaves it blank, which
is the moment the guard exists for.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "tools", "fixture_guard.py")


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


class GuardTest(unittest.TestCase):
    def run_guard(self, base_rows, head_rows):
        base = tempfile.mkdtemp()
        head = tempfile.mkdtemp()
        for directory, rows in ((base, base_rows), (head, head_rows)):
            with open(os.path.join(directory, "reverts.jsonl"), "w", encoding="utf-8") as fh:
                for row in rows:
                    fh.write(json.dumps(row) + "\n")
            open(os.path.join(directory, "clean.jsonl"), "w", encoding="utf-8").close()
        out = subprocess.run([sys.executable, GUARD, "--base", base, "--head", head, "--offline"],
                             capture_output=True, text=True, cwd=ROOT)
        return out.returncode, out.stdout + out.stderr

    def test_editing_an_existing_fixture_passes(self):
        row = fixture("0123abcd")
        edited = dict(row, truth="commit 0123abcd was merged and later reverted; the label was corrected")
        code, text = self.run_guard([row], [edited])
        self.assertEqual(code, 0, text)
        self.assertNotIn("duplicate", text)

    def test_a_new_row_that_reuses_a_commit_fails(self):
        row = fixture("0123abcd")
        copy = fixture("9999ffff")
        copy["bad_sha"] = row["bad_sha"]
        code, text = self.run_guard([row], [row, copy])
        self.assertEqual(code, 1, text)
        self.assertIn("duplicate", text)
        self.assertIn("bad_sha", text)

    def test_a_genuinely_new_row_passes(self):
        code, text = self.run_guard([fixture("0123abcd")], [fixture("0123abcd"), fixture("9999ffff")])
        self.assertEqual(code, 0, text)
    def test_renaming_an_existing_fixture_passes(self):
        row = fixture("0123abcd")
        renamed = dict(row, id="rev-example_renamed-0123abcd")
        code, text = self.run_guard([row], [renamed])
        self.assertEqual(code, 0, text)
        self.assertNotIn("duplicate", text)
        self.assertIn("0 added, 0 edited, 1 renamed, 0 removed", text)

    def test_a_new_row_that_reuses_a_revert_sha_fails(self):
        row = fixture("0123abcd")
        copy = fixture("9999ffff")
        # the same revert as the existing fixture, but a different change and so a different id
        copy["revert_sha"] = row["revert_sha"]
        code, text = self.run_guard([row], [row, copy])
        self.assertEqual(code, 1, text)
        self.assertIn("duplicate", text)
        self.assertIn("revert_sha", text)

    def test_a_new_control_that_reuses_a_control_sha_fails(self):
        def control(sha8):
            return {"id": "clean-example_project-%s" % sha8, "class": "clean_change",
                    "repo": "example/project", "sha": sha8 + ("a" * 32), "tier": "D",
                    "bad_paths": ["pkg/mod.py"], "contributor": "example",
                    "truth": "this change was never reverted", "repro": ["git -C <repo> show %s" % (sha8 + ("a" * 32))]}
        base = control("0123abcd")
        copy = control("9999ffff")
        copy["sha"] = base["sha"]
        code, text = self.run_guard([base], [base, copy])
        self.assertEqual(code, 1, text)
        self.assertIn("duplicate", text)

    def test_a_new_row_with_no_contributor_is_refused(self):
        row = fixture("0123abcd")
        submitted = fixture("9999ffff")
        del submitted["contributor"]
        code, text = self.run_guard([row], [row, submitted])
        self.assertEqual(code, 1, text)
        self.assertIn("1 added", text)
        self.assertIn("| `contributor` |", text)
        self.assertIn("add `contributor`", text)

    def test_a_new_row_with_a_blank_contributor_is_refused(self):
        row = fixture("0123abcd")
        submitted = fixture("9999ffff")
        submitted["contributor"] = " "
        code, text = self.run_guard([row], [row, submitted])
        self.assertEqual(code, 1, text)
        self.assertIn("1 added", text)
        self.assertIn("| `contributor` |", text)


if __name__ == "__main__":
    unittest.main()
