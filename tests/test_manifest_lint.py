import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from corpus import verify


class ManifestLintTest(unittest.TestCase):
    def test_stale_manifest_tables_are_named(self):
        rev = verify.load("reverts.jsonl")
        clean = verify.load("clean.jsonl")
        manifest = json.loads((Path(verify.ROOT) / "fixtures/manifest.json").read_text())
        self.assertEqual(verify.lint(rev, clean), [])
        with tempfile.TemporaryDirectory() as tmp, patch.object(verify, "ROOT", tmp):
            target = Path(tmp) / "fixtures/manifest.json"
            target.parent.mkdir()
            for field in ("classes", "tiers", "catchable_by", "repos", "clean_repos", "repos_total"):
                with self.subTest(field=field):
                    target.write_text(json.dumps({**manifest, field: None}))
                    errors = verify.lint(rev, clean)
                    self.assertTrue(any(rule == "manifest" and field in msg
                                        for _, rule, msg in errors))
            target.write_text("{")
            self.assertEqual(verify.lint(rev, clean)[0][1], "manifest")
