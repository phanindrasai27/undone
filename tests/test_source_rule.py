"""One definition of a source file, held against every tool that asks.

`docs/contributing-a-fixture.md` rejects a change that touched only tests, and three tools turn
that rule into a list of paths: the public builder, the scorers, and the mining harness. Each
carried its own copy of the patterns, and the copies drifted. The mining harness counted `.yml`
and `.toml` as source; the other two did not. Neither knew Go's `_test.go`, a suffix rather than
a prefix, in a directory that need not be called `test`, so a Go revert that touched only tests
passed the rule that decides whether a change is scorable at all.

The corpus admitted a Go repository on 2027-01-02, and this file is what keeps the answer to
"what counts as source" from depending on which tool you ask.
"""
import os
import sys
import unittest

# The tools import the rule as a top-level module (`corpus/` on the path), so the test does the
# same: importing it as `corpus.source_rule` would load a second copy of the same file and the
# identity assertions below would be about two objects that only happen to agree.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "corpus"))
import source_rule  # noqa: E402
from corpus import build, score  # noqa: E402


class OneDefinitionTest(unittest.TestCase):
    def test_every_consumer_uses_the_same_patterns(self):
        # Content first, so the test still means something if an import path ever diverges.
        self.assertEqual(build.SRC.pattern, source_rule.SRC.pattern)
        self.assertEqual(build.TEST.pattern, source_rule.TEST.pattern)
        self.assertEqual(score.TEST.pattern, source_rule.TEST.pattern)
        self.assertIs(build.SRC, source_rule.SRC)
        self.assertIs(build.TEST, source_rule.TEST)
        self.assertIs(score.TEST, source_rule.TEST)
        self.assertIs(build.source_paths, source_rule.source_paths)
        # The scorer's copy is the one nobody exercised: `score.src_paths` has to be the shared
        # function rather than a second implementation of it.
        self.assertIs(score.src_paths, source_rule.source_paths)

    def test_the_mining_harness_uses_the_same_patterns(self):
        from corpus.mine import build as mine
        self.assertIs(mine.SRC, source_rule.SRC)
        self.assertIs(mine.TEST, source_rule.TEST)
        self.assertIs(mine.source_paths, source_rule.source_paths)

    def test_the_consumers_agree_on_a_sample_of_paths(self):
        sample = [
            "tsdb/index/postings.go",              # Go source
            "tsdb/index/postings_test.go",         # Go test: the suffix
            "pkg/foo_test.js",                     # the same convention in JavaScript
            "src/a.test.js",                       # JavaScript test: the infix
            "tests/test_api.py",                   # Python test: the directory
            "test_api.py",                         # Python test: the prefix
            "spec/models/user_spec.rb",            # Ruby test: the directory
            "lm_eval/api/task.py",                 # Python source
            ".github/workflows/ci.yml",            # configuration, not source
            "Cargo.toml",                          # a manifest, not source
            "pyproject.toml",                      # a manifest, not source
            "docs/guide.md",                       # documentation, not source
        ]
        from corpus.mine import build as mine
        for path in sample:
            expected = source_rule.source_paths([path])
            self.assertEqual(build.source_paths([path]), expected, path)
            self.assertEqual(score.src_paths([path]), expected, path)
            self.assertEqual(mine.source_paths([path]), expected, path)
            self.assertEqual(bool(source_rule.SRC.search(path)) and not source_rule.TEST.search(path),
                             bool(expected), path)

    def test_a_go_change_that_touches_only_tests_is_not_a_source_change(self):
        self.assertEqual(build.source_paths(["tsdb/index/postings_test.go", "README.md"]), [])

    def test_configuration_is_not_source(self):
        self.assertEqual(build.source_paths([".github/workflows/ci.yml", "Cargo.toml"]), [])


if __name__ == "__main__":
    unittest.main()
