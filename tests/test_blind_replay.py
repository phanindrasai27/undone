"""The model's recorded verdicts, re-scored in CI, with no key and no network.

The blind run is the only place in this family where a model grades anything, and its numbers
lived in a page until this test: 21 catches of 64, 18 false alarms of 54, precision 21 of 39.
Those are now asserted against the recorded verdicts on every commit, so a change to the corpus,
the scoring or the labels that moves the number turns CI red instead of leaving the page saying
something the code no longer says.

The second test replays the parse path on the model's recorded answers. That is the part of a
live run that can be tested without a key: whether `FLAG` and `PASS` in a real answer were read
the way the state file says they were. A model that answers in a new shape, or a parse that
starts accepting "maybe", is a defect this catches for free.
"""
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "corpus"))
sys.path.insert(0, os.path.join(ROOT, "results"))

import mcp_server  # noqa: E402

STATE = os.path.join(ROOT, "results", "blind-verdicts.jsonl")


def rows():
    with open(STATE, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def scored():
    corpus = mcp_server.Corpus(mcp_server.find_root())
    verdicts = [{"id": r["id"], "flagged": r["flagged"]}
                for r in rows() if isinstance(r.get("flagged"), bool)]
    return mcp_server.tool_score_submission(corpus, {"verdicts": verdicts})


class TheRecordedVerdictsStillScoreTheWayThePageSays(unittest.TestCase):
    """results/blind-run.md's numbers, asserted against the verdicts it was written from."""

    @classmethod
    def setUpClass(cls):
        cls.payload = scored()

    def test_coverage_is_the_two_runs_put_together(self):
        self.assertEqual(self.payload["coverage"]["reverted_changes"], "67/68")
        self.assertEqual(self.payload["coverage"]["clean_changes"], "54/54")

    def test_catches_are_21_of_64(self):
        self.assertEqual(self.payload["catches"]["flagged"], 21)
        self.assertEqual(self.payload["catches"]["judged"], 64)

    def test_false_alarms_are_18_of_54_controls(self):
        # The page's denominator is the clean changes. The payload's `total` adds the three
        # reverted-but-never-a-defect fixtures, so it is 18 of 57 with none of them flagged.
        # Both are asserted, because a reader who compares the page to the code needs both.
        self.assertEqual(self.payload["false_alarms"]["controls"]["flagged"], 18)
        self.assertEqual(self.payload["false_alarms"]["controls"]["judged"], 54)
        self.assertEqual(self.payload["false_alarms"]["total"]["flagged"], 18)
        self.assertEqual(self.payload["false_alarms"]["total"]["judged"], 57)
        self.assertEqual(self.payload["false_alarms"]["reverted_but_not_a_defect"]["flagged"], 0)

    def test_precision_is_21_of_39(self):
        self.assertEqual(self.payload["precision"]["flagged"], 21)
        self.assertEqual(self.payload["precision"]["judged"], 39)

    def test_one_fixture_was_never_reviewed_and_the_replay_says_so(self):
        reviewed = {r["id"] for r in rows() if isinstance(r.get("flagged"), bool)}
        self.assertEqual(len(reviewed), 121)
        # 126 rows for 122 fixtures: four are the recorded errors and re-runs the harness keeps
        # rather than overwrites, which is why the state file is append-only.
        self.assertEqual(len({r["id"] for r in rows()}), 122)
        self.assertEqual(len(rows()), 126)


class TheParsePathIsTestedOnTheRecordedAnswers(unittest.TestCase):
    """No key, no network: the model's own words, read the way the state file says they were."""

    def test_every_recorded_answer_parses_to_the_verdict_it_was_recorded_with(self):
        import blind_run

        checked = 0
        for row in rows():
            answer = row.get("answer")
            if not isinstance(answer, str) or not answer.strip():
                continue
            parsed = blind_run.parse(answer)
            self.assertIsNotNone(parsed, "%s: %r is neither FLAG nor PASS" % (row["id"], answer))
            self.assertEqual(parsed, row["flagged"], row["id"])
            checked += 1
        self.assertEqual(checked, 121)

    def test_an_answer_that_says_neither_is_not_a_verdict(self):
        import blind_run

        self.assertIsNone(blind_run.parse("I would want a second opinion before merging."))
        self.assertIsNone(blind_run.parse(""))


if __name__ == "__main__":
    unittest.main()
