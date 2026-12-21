import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class BuildTest(unittest.TestCase):
    def test_missing_repository_list(self):
        script = Path(__file__).resolve().parents[1] / "corpus/build.py"
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("repos.txt", "./repos.txt", "custom.txt"):
                result = subprocess.run([sys.executable, str(script), "--from-file", name],
                                        cwd=tmp, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
                self.assertIn(name, result.stderr)
                self.assertEqual("sampling/repos.txt" in result.stderr,
                                 os.path.basename(name) == "repos.txt")
                self.assertNotIn("Traceback", result.stderr)
