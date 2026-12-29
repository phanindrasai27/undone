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

class TheScorerWritesTheInputs(unittest.TestCase):
    """The rederive job runs score.py and then git diff --exit-code on results/. If the scorer
    does not write the inputs, every run drops them and the job can never pass."""

    def test_the_writer_records_the_same_hash_the_check_uses(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("score_mod", ROOT / "corpus" / "score.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "matrix.json"
            mod.write_matrix([], {}, path=str(out))
            first = out.read_bytes()
            mod.write_matrix([], {}, path=str(out))
            self.assertEqual(first, out.read_bytes(), "two writes of the same tree differ")
            written = json.loads(first)
            self.assertEqual(sorted(written), ["inputs", "matrix", "rows"])
            self.assertEqual(written["inputs"], mod.inputs())

class AOneByteFixtureChange(unittest.TestCase):
    def test_a_fixture_change_refutes_and_changes_the_hash(self):
        with tempfile.TemporaryDirectory() as t:
            d = skeleton(t)
            subprocess.run([sys.executable, str(d / "corpus" / "provenance.py"), "--write"],
                           cwd=d, check=True, capture_output=True)
            before = json.loads((d / "results" / "matrix.json").read_text())["inputs"]["fixtures"]
            with open(d / "fixtures" / "a.jsonl", "a") as f:
                f.write(" ")
            code, out = run(d)
            self.assertEqual(code, 1)
            self.assertIn("fixtures:", out)
            stale = json.loads((d / "results" / "matrix.json").read_text())["inputs"]["fixtures"]
            self.assertEqual(before, stale, "a stale check must not rewrite the record")
            subprocess.run([sys.executable, str(d / "corpus" / "provenance.py"), "--write"],
                           cwd=d, check=True, capture_output=True)
            rehashed = json.loads((d / "results" / "matrix.json").read_text())["inputs"]["fixtures"]
            self.assertNotEqual(before, rehashed, "the hash must move when a fixture moves")

class ACloneAtTheWrongCommit(unittest.TestCase):
    """A directory that exists is not a clone at the pinned commit: the fetch is what fails."""

    def test_a_present_clone_at_the_wrong_sha_refutes(self):
        import subprocess as sp
        with tempfile.TemporaryDirectory() as t:
            d = skeleton(t)
            clone = d / "repos" / "x_y"
            clone.mkdir(parents=True)
            sp.run(["git", "init", "-q", str(clone)], check=True)
            sp.run(["git", "-C", str(clone), "-c", "user.email=a@b", "-c", "user.name=a",
                    "commit", "-q", "--allow-empty", "-m", "one"], check=True)
            (d / "corpus" / "clones.json").write_text(json.dumps({"repos": [{"repo": "x/y", "head_sha": "0" * 40}]}))
            sp.run([sys.executable, str(d / "corpus" / "provenance.py"), "--write"],
                   cwd=d, check=True, capture_output=True)
            code, out = run(d)
            self.assertEqual(code, 1)
            self.assertIn("clones.json pins", out)
            self.assertIn("wrong commit", out)

    def test_a_clone_at_the_pinned_sha_holds(self):
        import subprocess as sp
        with tempfile.TemporaryDirectory() as t:
            d = skeleton(t)
            clone = d / "repos" / "x_y"
            clone.mkdir(parents=True)
            sp.run(["git", "init", "-q", str(clone)], check=True)
            sp.run(["git", "-C", str(clone), "-c", "user.email=a@b", "-c", "user.name=a",
                    "commit", "-q", "--allow-empty", "-m", "one"], check=True)
            sha = sp.run(["git", "-C", str(clone), "rev-parse", "HEAD"],
                         capture_output=True, text=True).stdout.strip()
            (d / "corpus" / "clones.json").write_text(json.dumps({"repos": [{"repo": "x/y", "head_sha": sha}]}))
            sp.run([sys.executable, str(d / "corpus" / "provenance.py"), "--write"],
                   cwd=d, check=True, capture_output=True)
            code, out = run(d)
            self.assertEqual(code, 0, out)
            self.assertIn("holds", out)


class AFailedGitShowIsNotAnEmptyDiff(unittest.TestCase):
    def test_diff_raises_rather_than_returning_empty(self):
        import importlib.util
        import subprocess as sp
        spec = importlib.util.spec_from_file_location("score_mod", ROOT / "corpus" / "score.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with tempfile.TemporaryDirectory() as t:
            sp.run(["git", "init", "-q", t], check=True)
            sp.run(["git", "-C", t, "-c", "user.email=a@b", "-c", "user.name=a",
                    "commit", "-q", "--allow-empty", "-m", "one"], check=True)
            self.assertEqual(mod.diff(t, "HEAD").strip(), "")
            with self.assertRaises(RuntimeError):
                mod.diff(t, "0" * 40)

class ThisRepository(unittest.TestCase):
    def test_this_tree_records_its_inputs(self):
        code, out = run(ROOT)
        self.assertIn(code, (0, 3), out)   # 3 = inputs match, clones absent: not a pass and not a failure
        self.assertNotIn("records no inputs", out)
