"""The guard has to tell a correction from a copy.

The duplicate rule exists so a contribution cannot add a fixture the corpus already has. It used
to fire on the row itself: an edited fixture collides with its own id, its own commits and its own
sha, so correcting a label failed the check and the comment on the pull request named every field
of that one row as a duplicate. These tests hold both directions: editing an existing fixture
passes, and adding a row that reuses an existing commit fails.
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

if __name__ == "__main__":
    unittest.main()
