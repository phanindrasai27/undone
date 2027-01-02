"""The blind-run numbers exist twice: as a table a person reads and as JSON a program reads.

The table could not be checked by anything, which is how a wrong cell survives in it. These
tests make the two agree number for number: the JSON is rebuilt from the verdict files through
the same scorer the paper quotes, and every cell of the table is parsed and compared to it.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "results"))

import blind_summary  # noqa: E402

TABLE = ROOT / "results/blind-run.md"
JSON_FILE = ROOT / "results/blind-run.json"
RUNS = ("run1", "run2", "both")


def cell(pattern, text):
    """The numbers in one table cell, and a loud failure when the cell does not parse."""
    m = re.fullmatch(pattern, text.strip())
    if not m:
        raise AssertionError("cell %r does not look like %r" % (text, pattern))
    return [float(g) if "." in g else int(g) for g in m.groups() if g is not None]


class BlindSummary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary = blind_summary.build()
        cls.table = {}
        for line in TABLE.read_text(encoding="utf-8").splitlines():
            if not line.startswith("| ") or line.startswith("| |"):
                continue
            parts = [p.strip() for p in line.strip("|").split("|")]
            if len(parts) == 4:
                cls.table[parts[0]] = parts[1:]

    def test_the_committed_json_is_what_the_verdict_files_say(self):
        committed = json.loads(JSON_FILE.read_text(encoding="utf-8"))
        self.assertEqual(committed["runs"], self.summary["runs"],
                         "results/blind-run.json is stale; run `make blind-summary`")

    def test_every_row_of_the_table_agrees_with_the_json(self):
        runs = self.summary["runs"]
        for i, run in enumerate(RUNS):
            r = runs[run]
            with self.subTest(run=run):
                got = cell(r"(\d+)(?: of (\d+))?", self.table["fixtures reviewed"][i])
                self.assertEqual(got[0], r["reviewed"])
                if len(got) > 1:
                    self.assertEqual(got[1], r["reverted_covered"]["of"] + r["clean_covered"]["of"])
                for label, key in (("reverted changes covered", "reverted_covered"),
                                   ("clean changes covered", "clean_covered")):
                    got = cell(r"(\d+) of (\d+)", self.table[label][i])
                    self.assertEqual(got, [r[key]["covered"], r[key]["of"]])
                for label, key in (("catches (flagged / judged)", "catches"),
                                   ("false alarms on clean changes", "false_alarms"),
                                   ("precision", "precision")):
                    got = cell(r"(\d+) of (\d+), ([\d.]+)%", self.table[label][i])
                    self.assertEqual(got, [r[key]["flagged"], r[key]["judged"], r[key]["rate"]])
                got = cell(r"(\d+) of (\d+), ([\d.]+)%", self.table["base rate in the reviewed set"][i])
                want = r["base_rate"]
                self.assertEqual(got, [want["reverted"], want["reviewed"], want["rate"]])


if __name__ == "__main__":
    unittest.main()
