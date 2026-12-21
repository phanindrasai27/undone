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
            self.assertIn("controls are only reachable by id", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
