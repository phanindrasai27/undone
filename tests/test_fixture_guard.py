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

The third property is about lines rather than fields. A submission the guard cannot read as a row
used to be dropped before any rule saw it, and the guard then answered "no fixture rows changed"
with exit 0: a success report on the input it exists to refuse. These tests submit a line that is
not JSON, one that is not an object, and one with no `id`, and hold the refusal to the file and
the line it came from.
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
    def run_guard(self, base_rows, head_rows, head_lines=()):
        """Run the guard as the workflow does, with `head_lines` added to the submission verbatim."""
        base = tempfile.mkdtemp()
        head = tempfile.mkdtemp()
        for directory, rows in ((base, base_rows), (head, head_rows)):
            with open(os.path.join(directory, "reverts.jsonl"), "w", encoding="utf-8") as fh:
                for row in rows:
                    fh.write(json.dumps(row) + "\n")
                if directory is head:
                    for line in head_lines:
                        fh.write(line + "\n")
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

    def test_a_submitted_line_that_is_not_json_is_refused(self):
        row = fixture("0123abcd")
        code, text = self.run_guard([row], [row], ['{"id": "rev-example_project-9999ffff",'])
        self.assertEqual(code, 1, text)
        self.assertIn("reverts.jsonl:2", text)
        self.assertIn("not JSON", text)
        self.assertNotIn("No fixture rows changed", text)

    def test_a_submitted_line_that_is_not_an_object_is_refused(self):
        row = fixture("0123abcd")
        code, text = self.run_guard([row], [row], ['["rev-example_project-9999ffff"]'])
        self.assertEqual(code, 1, text)
        self.assertIn("reverts.jsonl:2", text)
        self.assertIn("not a JSON object", text)
        self.assertNotIn("No fixture rows changed", text)

    def test_a_submitted_row_with_no_id_is_refused(self):
        row = fixture("0123abcd")
        nameless = {k: v for k, v in fixture("9999ffff").items() if k != "id"}
        code, text = self.run_guard([row], [row], [json.dumps(nameless)])
        self.assertEqual(code, 1, text)
        self.assertIn("reverts.jsonl:2", text)
        self.assertIn("no `id`", text)
        self.assertNotIn("No fixture rows changed", text)


if __name__ == "__main__":
    unittest.main()


class ControlPairingTest(unittest.TestCase):
    """A control is refused only when a different commit really reverts it.

    The guard asks the commit search for `"This reverts commit <sha>"`. The search matches on the
    sha token, so the control's own commit comes back for its own sha, and `total_count > 0` was
    read as "a revert names this control". Four controls were reported as reverting themselves,
    which failed the required check on a pull request that only re-read the rows.
    """

    class FakeGitHub:
        def __init__(self, search_items):
            self.search_items = search_items

        def get(self, path):
            if path.startswith("/search/commits"):
                return {"total_count": len(self.search_items), "items": self.search_items}, None
            return {"commit": {"message": "a change"}}, None

    def row(self, sha="d041aab111724ea0f1b3e4f0c3f5f0a1b2c3d4e5"):
        return {"id": "clean-example_project-d041aab1", "class": "clean_change",
                "repo": "example/project", "sha": sha, "date": "2022-07-04",
                "subject": "Bump actions/setup-python from 3 to 4",
                "paths": ["src/app.py"], "src_paths": ["src/app.py"],
                "truth": "no revert of it exists", "tier": "D", "catchable_by": "n/a",
                "contributor": "someone"}

    def rules(self, items):
        import importlib.util, os
        spec = importlib.util.spec_from_file_location("fixture_guard", GUARD)
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        row = self.row()
        return [rule for rule, _ in guard.check_row(row, {"id": {}, "bad_sha": {}, "revert_sha": {}, "sha": {}},
                                                     self.FakeGitHub(items), False)]

    def test_the_control_matching_its_own_sha_is_not_a_pairing(self):
        sha = self.row()["sha"]
        self.assertNotIn("control-pairing", self.rules(
            [{"sha": sha, "commit": {"message": "Bump actions/setup-python from 3 to 4"}}]))

    def test_a_different_commit_naming_the_control_is_a_pairing(self):
        sha = self.row()["sha"]
        self.assertIn("control-pairing", self.rules(
            [{"sha": sha, "commit": {"message": "Bump actions/setup-python from 3 to 4"}},
             {"sha": "ffff0000" + sha[8:], "commit": {"message": 'Revert "Bump x"\n\nThis reverts commit %s.' % sha}}]))
