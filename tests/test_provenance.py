"""The matrix must name the inputs it was computed from, and a changed input must make it stale."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def run(root):
    r = subprocess.run([sys.executable, str(Path(root) / "corpus" / "provenance.py")],
                       cwd=root, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

def skeleton(d):
    d = Path(d)
    (d / "corpus").mkdir(parents=True)
    (d / "fixtures").mkdir()
    (d / "results").mkdir()
    shutil.copy(ROOT / "corpus" / "provenance.py", d / "corpus" / "provenance.py")
    (d / "fixtures" / "a.jsonl").write_text('{"id": "a"}\n')
    (d / "corpus" / "score.py").write_text("# scorer\n")
    (d / "corpus" / "clones.json").write_text(json.dumps({"repos": [{"repo": "x/y"}]}))
    (d / "results" / "matrix.json").write_text(json.dumps({"rows": []}))
    return d

class TheMatrixNamesItsInputs(unittest.TestCase):
    def test_a_matrix_with_no_recorded_inputs_is_refuted(self):
        with tempfile.TemporaryDirectory() as t:
            d = skeleton(t)
            code, out = run(d)
            self.assertEqual(code, 1)
            self.assertIn("records no inputs", out)

    def test_a_recorded_matrix_with_absent_clones_is_incomplete_not_a_pass(self):
        with tempfile.TemporaryDirectory() as t:
            d = skeleton(t)
            subprocess.run([sys.executable, str(d / "corpus" / "provenance.py"), "--write"],
                           cwd=d, check=True, capture_output=True)
            code, out = run(d)
            self.assertEqual(code, 3)
            self.assertIn("incomplete", out)

    def test_a_changed_scorer_makes_the_matrix_stale(self):
        with tempfile.TemporaryDirectory() as t:
            d = skeleton(t)
            subprocess.run([sys.executable, str(d / "corpus" / "provenance.py"), "--write"],
                           cwd=d, check=True, capture_output=True)
            (d / "corpus" / "score.py").write_text("# scorer, changed after the matrix was written\n")
            code, out = run(d)
            self.assertEqual(code, 1)
            self.assertIn("scorers:", out)
            self.assertIn("stale", out)

class ThisRepository(unittest.TestCase):
    def test_this_tree_records_its_inputs(self):
        code, out = run(ROOT)
        self.assertIn(code, (0, 3), out)   # 3 = inputs match, clones absent: not a pass and not a failure
        self.assertNotIn("records no inputs", out)
