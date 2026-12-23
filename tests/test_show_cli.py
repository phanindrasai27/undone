import json
import shutil
import tempfile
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

    def test_a_fixture_without_repro_falls_back_to_git_show(self):
        """repro is optional, so the first row without one must not turn the CLI into a traceback."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "corpus").mkdir()
            shutil.copy(ROOT / "corpus/show.py", root / "corpus/show.py")
            (root / "fixtures").mkdir()
            for name in ("reverts.jsonl", "clean.jsonl"):
                rows = [json.loads(line) for line in
                        (ROOT / "fixtures" / name).read_text().splitlines() if line.strip()]
                for row in rows:
                    row.pop("repro", None)
                (root / "fixtures" / name).write_text(
                    "".join(json.dumps(row) + "\n" for row in rows))
            control = json.loads((ROOT / "fixtures/clean.jsonl").read_text().splitlines()[0])
            result = subprocess.run([sys.executable, str(root / "corpus/show.py"), control["id"]],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertIn("git -C repos/" + control["repo"].replace("/", "_", 1)
                          + " show " + control["sha"], result.stdout)
            # and the row whose sha lives in bad_sha, which is every reverted change
            revert = json.loads((ROOT / "fixtures/reverts.jsonl").read_text().splitlines()[0])
            revert_result = subprocess.run([sys.executable, str(root / "corpus/show.py"), revert["id"]],
                                           capture_output=True, text=True)
            self.assertEqual(revert_result.returncode, 0, revert_result.stderr)
            command = "git -C repos/" + revert["repo"].replace("/", "_", 1) + " show " + revert["bad_sha"]
            self.assertIn(command, revert_result.stdout)
            self.assertNotIn("show \n", revert_result.stdout)

    def test_an_index_past_the_last_revert_is_still_an_error(self):
        reverts = (ROOT / "fixtures/reverts.jsonl").read_text().splitlines()
        controls = (ROOT / "fixtures/clean.jsonl").read_text().splitlines()
        self.assertTrue(controls, "this test needs at least one control")
        arg = str(len(reverts) + 1)
        result = self.show(arg)
        self.assertEqual(result.returncode, 2)
        self.assertIn("no fixture " + arg, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
