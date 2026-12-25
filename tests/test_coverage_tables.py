"""The paper's coverage tables have one writer, and it is the one the file came from.

Two paths write them: a live scan of the clones, and `--tables-from sampling/coverage.json` on the
committed frame. They used to carry separate copies of the writing code and drifted: one printed a
blank line the other did not, and the rows arrived in a different order, so the two wrote two
different papers and neither could be checked against the other. This test is the cheap version of
"the committed tables are current": regenerate from the committed frame and require no diff.
"""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAME = os.path.join(ROOT, "sampling", "coverage.json")
PAPER = os.path.join(ROOT, "paper", "paper.md")


class CoverageTablesTest(unittest.TestCase):
    def test_regenerating_from_the_committed_frame_changes_nothing(self):
        with open(PAPER, encoding="utf-8") as fh:
            before = fh.read()
        out = subprocess.run([sys.executable, os.path.join(ROOT, "sampling", "coverage.py"),
                              "--tables-from", FRAME, "--paper"],
                             capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(out.returncode, 0, out.stderr)
        with open(PAPER, encoding="utf-8") as fh:
            after = fh.read()
        self.assertEqual(before, after,
                         "the committed paper differs from what sampling/coverage.json prints, so "
                         "the tables were edited by hand or the frame is stale")

    def test_the_frame_carries_every_field_the_tables_print(self):
        import json
        rows = json.load(open(FRAME, encoding="utf-8"))
        self.assertTrue(rows, "the frame is empty")
        for row in rows:
            for field in ("union_screened", "union_touching_source", "union_both",
                          "seen", "missed", "targets_absent"):
                self.assertIn(field, row, "%s is missing %s" % (row.get("repo"), field))


if __name__ == "__main__":
    unittest.main()
