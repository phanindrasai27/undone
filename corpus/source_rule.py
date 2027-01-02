#!/usr/bin/env python3
"""What counts as a source file. One definition, imported by everything that asks.

A fixture is a change that touches a source file, so two things decide it: which extensions are
code, and which paths are tests. Both were written out more than once, and the copies drifted:
the mining harness counted `.yml` and `.toml` as source where the public builder did not, and
neither knew Go's `_test.go`. The same revert could be a source change to one tool and not to
another, which is the fault `docs/datasheet.md` used to describe rather than fix.

The rule is narrow: config is not source. A CI workflow, a lockfile and `pyproject.toml` are
declarations and instructions, not program source, so a revert that only edits them is a revert
that touched no source file. `docs/limits.md` and the datasheet state the rule; this module is
the rule.
"""
import re

# Code. Not documentation, not configuration, not data.
SRC = re.compile(r"\.(py|ts|tsx|js|mjs|go|rs|java|rb|c|h|cpp|cs|swift|kt)$", re.I)

# Tests, per language: a directory (`tests/`), a prefix (`test_x.py`), an infix (`x.test.js`) or
# a suffix (`x_test.go`, `x_test.js`). The suffix is Go's convention, in a directory that need
# not be called `test`, and it is the one every copy was missing.
TEST = re.compile(r"(^|/)(tests?|__tests__|spec)(/|$)|(^|/)test_[^/]*\.py$|\.(test|spec)\.|_test\.(go|js)$", re.I)


def source_paths(paths):
    """The paths that make a change a source change: code, and not a test file."""
    return [p for p in paths if SRC.search(p) and not TEST.search(p)]
