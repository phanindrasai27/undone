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
        # --check-paper compares and writes nothing. An earlier version of this test ran --paper
        # and compared afterwards, so a failure had already rewritten the file: the tree went clean
        # and a second run passed. A test that repairs the artifact it checks is worse than none.
        with open(PAPER, encoding="utf-8") as fh:
            before = fh.read()
        out = subprocess.run([sys.executable, os.path.join(ROOT, "sampling", "coverage.py"),
                              "--tables-from", FRAME, "--check-paper"],
                             capture_output=True, text=True, cwd=ROOT)
        with open(PAPER, encoding="utf-8") as fh:
            after = fh.read()
        self.assertEqual(before, after, "the check wrote to paper/paper.md, which it must never do")
        self.assertEqual(out.returncode, 0,
                         "the committed paper differs from what sampling/coverage.json prints, so "
                         "the tables were edited by hand or the frame is stale: " + out.stderr)

    def test_the_replication_table_matches_its_frame(self):
        # 5.6's table was hand-typed first. It was right, which is how a hand-typed table survives
        # until the day the frame moves under it. This is the same check as the coverage table's.
        out = subprocess.run([sys.executable, os.path.join(ROOT, "sampling", "coverage.py"),
                              "--frame2-check"],
                             capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(out.returncode, 0,
                         "the 5.6 table does not match sampling/frame2.json: " + out.stderr)

    def test_a_partial_scan_may_not_republish_a_frame(self):
        # A missing clone used to drop its row, which showed. Merging into an existing frame keeps
        # the old row, so a partial scan would republish stale numbers and the paper would
        # regenerate from them with no diff. The guard is the only thing that notices.
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "coverage", os.path.join(ROOT, "sampling", "coverage.py"))
        coverage = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(coverage)
        self.assertEqual(coverage.partial_scan_problem(["a/one"], set()), "")
        self.assertEqual(coverage.partial_scan_problem(["a/one", "b/two"], {"a/one", "b/two"}), "")
        message = coverage.partial_scan_problem(["a/one"], {"a/one", "b/two"})
        self.assertIn("b/two", message)
        self.assertIn("republish", message)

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
