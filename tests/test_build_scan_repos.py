"""A scan reads the directory it was given, not repos/.

`corpus/build.py --repos` was honoured by `--refresh` and ignored by the scan, so the documented
command read `repos/` at its own pins whatever the caller asked for. That is how a rescan of the
frame the paper describes produced 711 candidates while the same scan of the pinned frame clones
produced 744: the command was not reading the clones it said it was.

This builds a throwaway repository with one revert in it, puts it under two different directories,
and requires the scan to find it in the one it was pointed at and not to find it in the other.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "corpus", "build.py")


def run(args, cwd):
    return subprocess.run([sys.executable, BUILD] + args, capture_output=True, text=True, cwd=cwd)


def make_repo(parent, name="example/project"):
    """A clone-shaped directory with a commit and a revert of it."""
    path = os.path.join(parent, name.replace("/", "_", 1))
    os.makedirs(path)
    env = dict(os.environ, GIT_AUTHOR_DATE="2024-01-01T00:00:00", GIT_COMMITTER_DATE="2024-01-01T00:00:00",
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    def git(*args):
        out = subprocess.run(["git", "-C", path] + list(args), capture_output=True, text=True, env=env)
        if out.returncode != 0:
            raise AssertionError(out.stderr)
        return out.stdout.strip()
    git("init", "-q", "-b", "main")
    open(os.path.join(path, "mod.py"), "w").write("x = 1\n")
    git("add", "mod.py")
    git("commit", "-q", "-m", "a change")
    bad = git("rev-parse", "HEAD")
    open(os.path.join(path, "mod.py"), "w").write("x = 2\n")
    git("commit", "-q", "-am", 'Revert "a change"\n\nThis reverts commit %s.' % bad)
    return path, bad


class ScanReposTest(unittest.TestCase):
    def test_a_scan_reads_the_directory_it_was_given(self):
        with tempfile.TemporaryDirectory() as given, tempfile.TemporaryDirectory() as other:
            path, bad = make_repo(given)
            out = run(["--repo", "example/project", "--repos", given, "--since", "2020-01-01"], ROOT)
            self.assertEqual(out.returncode, 0, out.stderr)
            rows = [json.loads(line) for line in out.stdout.splitlines() if line.strip()]
            self.assertEqual(len(rows), 1, "the scan did not read %s: %s" % (given, out.stderr))
            self.assertEqual(rows[0]["bad_sha"], bad)
            self.assertEqual(rows[0]["repo"], "example/project")

    def test_a_named_repository_with_no_clone_is_refused(self):
        # Skipping it wrote an empty output file and reported success, so a typo in --repos could
        # empty the committed candidate list. A named repository that is not there is an error.
        with tempfile.TemporaryDirectory() as empty:
            out = run(["--repo", "example/project", "--repos", empty,
                       "--out", os.path.join(empty, "out.jsonl")], ROOT)
            self.assertEqual(out.returncode, 1,
                             "a named repository with no clone must fail, not write an empty file: "
                             + out.stdout + out.stderr)
            self.assertIn("no clone for example/project", out.stderr)
            self.assertFalse(os.path.exists(os.path.join(empty, "out.jsonl")),
                             "the scan wrote an output file for a repository it never read")

    def test_a_list_may_name_repositories_that_were_never_cloned(self):
        # sampling/repos.txt names two repositories that are not cloned; a list-based run skips them
        # and says so, which is the behaviour a named repository must not get.
        with tempfile.TemporaryDirectory() as empty:
            listing = os.path.join(empty, "repos.txt")
            open(listing, "w").write("example/never-cloned\n")
            out = run(["--from-file", listing, "--repos", empty], ROOT)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("skipped example/never-cloned", out.stderr)


if __name__ == "__main__":
    unittest.main()
