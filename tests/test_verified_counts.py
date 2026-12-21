import unittest
from unittest.mock import patch

from corpus import verify


class VerificationCountsTest(unittest.TestCase):
    def test_count_only_rows_passing_both_layers(self):
        rev = verify.load("reverts.jsonl")[:2]
        clean = verify.load("clean.jsonl")[:2]
        failures = [(rev[0]["id"], "truth", "missing"),
                    (rev[0]["id"], "label", "wrong"),
                    (clean[1]["id"], "id", "invalid")]

        def git(repo, args):
            if args[0] == "show":
                row = next(r for r in rev if r["revert_sha"] == args[-1])
                return 0, "This reverts commit " + row["bad_sha"]
            return 0, ""

        with patch.object(verify, "git", git):
            self.assertEqual(verify.derive(rev, clean, failures), (1, 1))
            self.assertEqual(verify.derive(rev, clean, []), (2, 2))
