# Contributing

Small repository, one rule that matters: **the label is written by a person, from the record,
before any scorer exists.** `fixtures/README.md` has the six steps. A fixture whose `truth` line
was written after running a check is a fixture that measures the check, not the change, and no
amount of tooling repairs that.

The second rule is smaller: every number on the front page is one a command prints. If you change
behaviour, re-run the command and put the new number in the same commit, or say in the pull
request which claim is now stale.

**Where to start.** The open asks across this family, each with the command that decides it is done, are in [contributing.md](https://github.com/phanindrasai27/evidence/blob/main/contributing.md). This repository's own open asks are the issues labelled [`good first issue`](https://github.com/phanindrasai27/undone/labels/good%20first%20issue), and `kind:` and `size:` on each one say what it is and how long it should take.

## Running the checks

```bash
make test          # the suite: data, server over stdio, scoring, this page, the version
make acceptance    # every command in README.md, in a fresh virtualenv
make selftest      # the server's own pass over all five tools
```

`make test` needs nothing beyond python3. `make acceptance` builds a virtualenv and installs the
package into it, which is the only step that needs the network.

The page is checked twice on purpose. `tests/test_readme_numbers.py` runs the commands the README
shows and fails when a number on the page disagrees with what they print, in either direction, so
when a number moves the fix is the page or the code and never the assertion.
`tools/acceptance.py` runs every command block and fails when one of them no longer runs at all.

## Adding a fixture

`docs/contributing-a-fixture.md` is the whole procedure: what a fixture is, what a submission
contains, the commands that verify it, what gets rejected and why, and how long a review takes.
The short version, for the mechanics:

One reverted commit is the whole unit of work. Twenty minutes, most of it reading the revert.

1. Find a public revert whose body says `This reverts commit <sha>`, where the reverted change
   touched a source file and no fixture already names either commit.
2. Open the **A fixture to add** issue form and fill in three fields. A maintainer answers with
   whether the case is in scope before you write anything, so nobody spends an evening on a
   revert that will not be accepted.
3. Append one row to `fixtures/reverts.jsonl`, following `fixtures/README.md`. Set `tier` from
   the revert's own words and `catchable_by` from what could have caught it; if nothing could,
   say `none_not_a_defect` and say why. Set `contributor` to the name you want printed.
4. Run `python3 corpus/verify.py --lint`. Seconds, no clone, and it names the rule you broke.
5. Open the pull request. `fixture.yml` lints your row in under a minute; `corpus.yml` clones
   the repositories and re-derives it, which is what proves the commit exists and the revert
   names it.

### The rules, and the name each one prints

The names below are printed by `python3 tools/rules.py` from the code that prints them, so this
section cannot describe a rule the tools no longer print. `tests/test_rule_names.py` holds the two
together.

<!-- rules-table:begin -->
#### The comment on a pull request names these

| rule | what it checks |
|---|---|
| `shape` | the line is one JSON object, with a `class`, an `id`, a `repo` and the paths the change touched |
| `contributor` | the row names who added it, so `corpus/contributors.py` can print the credits |
| `truth` | the row says what was wrong, and where the record says so |
| `duplicate` | neither commit is already a fixture, and no control is also a reverted change |
| `tier` | tier A has a reason in `revert_reason`, tier B and C say `unknown`, and a control is tier D |
| `catchable` | tier A says what could catch it, and the `catchable` flag agrees with `catchable_by` |
| `repro` | the commands mention the change they re-derive |
| `commit-exists` | the commit is in the repository the row names |
| `revert-names-target` | the revert body says `This reverts commit <sha>` and names this change |
| `on-default-branch` | the revert is in the default branch's history |
| `control-pairing` | no commit in the repository reverts a control |

The first seven run without a token, which is why a pull request gets an answer in seconds. The last
four are the repository reads, which `fixture-guard.yml` supplies `GH_TOKEN` for.

#### `corpus/verify.py` names these

| rule | what it checks |
|---|---|
| `id` | `rev-<owner_repo>-<revert sha8>` or `clean-<owner_repo>-<sha8>`, and the sha8 matches the commit the row names |
| `required` | repo, url, truth line and paths are present, and a control has its `sha` |
| `duplicate` | the same id, commit or revert appears twice, and a control is not also a reverted change |
| `contributor` | the row names who added it, so the corpus can credit it |
| `tier` | tier A has a reason in `revert_reason`; a control is tier D |
| `catchable` | tier A says what could catch it; tier B and C are `unknown`; the flag agrees |
| `repro` | the commands mention the change they re-derive |
| `manifest` | `fixtures/manifest.json` parses and agrees with the rows |
| `clone` | the commit exists in the clone, and the revert body names it |
| `branch` | the commit is on the pinned default branch |
| `control` | no revert in the clone's history names a control commit |

`--lint` prints the first eight, which is what `fixture.yml` runs on a pull request. `corpus.yml`
prints the last three after cloning the pinned repositories.
<!-- rules-table:end -->

## What a pull request needs

- `make test` and `make acceptance` pass. CI runs the suite on 3.9 through 3.13 and the corpus
  workflow re-derives every fixture; do not merge red.
- A behaviour change comes with a test that would fail without it.
- If a number in `README.md`, `fixtures/manifest.json` or `results/` moved, it was re-measured on
  this machine and the new value is in the same pull request. `results/` is regenerated by
  `make score`, and `corpus.yml` fails when the committed matrix and the produced one differ.
- If the version moves, `VERSION` is the only file to edit, and `CITATION.cff` and the README
  status line follow it; `tests/test_version.py` checks all of them.
- No network in the unit tests, no keys, no sleeps.

## Where things are

| path | what lives there |
|---|---|
| `corpus/mcp_server.py` | the five tools, the JSON-RPC loop, the scoring |
| `corpus/build.py` | finding candidate reverts in a repository, and cloning the corpus |
| `corpus/verify.py` | re-deriving every fixture from its clone |
| `corpus/score.py` | the four deterministic scorers and the matrix |
| `fixtures/` | the corpus itself, and the data dictionary |
| `tests/` | the suite, including the page's numbers |
| `tools/acceptance.py` | the README executed as a stranger would |
| `docs/limits.md` | what this corpus cannot support |
| `paper/` | the protocol for the audit the corpus exists for |

## Style

Match the file you are in. Comments say why a number or a rule is what it is, and name the
evidence. No dependency is added to the server: it is standard library only, and a feature that
needs one goes in a tool, not in the server.
