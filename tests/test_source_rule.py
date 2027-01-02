"""The source-file rule is about the file, not the ecosystem.

`docs/contributing-a-fixture.md` rejects a change that touched only tests, and `corpus/build.py`
turns that into `src_paths`. Go writes a test file as `postings_test.go`, a suffix, in a directory
that is not necessarily called `test`, and the pattern only knew Python's `test_` prefix and the
`tests/` directory. A Go revert that touched only tests would therefore have been recorded as a
source change, which is the rule that decides whether a fixture is scorable at all.

The corpus admitted a Go repository on 2027-01-02, so the rule has to hold for Go as well.
"""
import unittest

from corpus import build, score


class SourceRuleTest(unittest.TestCase):
    def test_a_go_test_file_is_a_test(self):
        self.assertTrue(build.TEST.search("tsdb/index/postings_test.go"))

    def test_a_go_change_that_touches_only_tests_is_not_a_source_change(self):
        self.assertEqual(build.source_paths(["tsdb/index/postings_test.go", "README.md"]), [])

    def test_a_go_source_file_is_a_source_change(self):
        self.assertEqual(build.source_paths(["tsdb/index/postings.go"]), ["tsdb/index/postings.go"])

    def test_the_older_conventions_still_hold(self):
        self.assertEqual(build.source_paths(["lm_eval/api/task.py"]), ["lm_eval/api/task.py"])
        self.assertEqual(build.source_paths(["src/a.test.js"]), [])
        self.assertEqual(build.source_paths(["pkg/foo_test.js"]), [])
        self.assertEqual(build.source_paths(["tests/test_api.py"]), [])
        self.assertEqual(build.source_paths(["docs/guide.md"]), [])

    def test_the_scorer_uses_the_same_rule_as_the_builder(self):
        self.assertEqual(score.src_paths(["tsdb/index/postings_test.go"]), [])
        self.assertEqual(score.src_paths(["tsdb/index/postings.go"]), ["tsdb/index/postings.go"])


if __name__ == "__main__":
    unittest.main()
