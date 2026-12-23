import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ShowTest(unittest.TestCase):
    def show(self, arg):
        return subprocess.run([sys.executable, str(ROOT / "corpus/show.py"), arg],
                              capture_output=True, text=True)

    def test_one_based_index_and_id(self):
        rows = (ROOT / "fixtures/reverts.jsonl").read_text().splitlines()
        for index in (1, len(rows)):
            fid = json.loads(rows[index - 1])["id"]
            by_id = self.show(fid)
            self.assertEqual(by_id.returncode, 0)
            self.assertEqual(self.show(str(index)).stdout, by_id.stdout)
        for arg in ("0", "-1", str(len(rows) + 1), "unknown"):
            result = self.show(arg)
            self.assertEqual(result.returncode, 2)
            self.assertIn("no fixture " + arg, result.stderr)
            self.assertIn(json.loads(rows[0])["id"], result.stderr)
            self.assertIn("numeric indexes address reverts only", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_a_control_id_gives_its_fixture_view(self):
        controls = (ROOT / "fixtures/clean.jsonl").read_text().splitlines()
        control = json.loads(controls[0])
        result = self.show(control["id"])
        self.assertEqual(result.returncode, 0, result.stderr)
        row, end = json.JSONDecoder().raw_decode(result.stdout)
        self.assertEqual(row, control)
        self.assertTrue(result.stdout[end:].strip())
        self.assertIn("control fixture", result.stdout)
        self.assertIn("reproduce:", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_an_index_past_the_last_revert_is_still_an_error(self):
        reverts = (ROOT / "fixtures/reverts.jsonl").read_text().splitlines()
        controls = (ROOT / "fixtures/clean.jsonl").read_text().splitlines()
        self.assertTrue(controls, "this test needs at least one control")
        arg = str(len(reverts) + 1)
        result = self.show(arg)
        self.assertEqual(result.returncode, 2)
        self.assertIn("no fixture " + arg, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
