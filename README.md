# undone

A set of real code changes that projects merged, then reverted.

It is for testing a check, a linter, a model or a review agent: would your grader have stopped this change at merge time, and would it have stayed quiet on the changes that were fine?

This corpus is one of eight repositories. If your problem is not a grader's, [Where to start](https://github.com/phanindrasai27/evidence) says which of the others to open.

One command shows it, from a clone, with nothing installed:

```console
$ python3 corpus/show.py 1
```

That prints one change: the commit that was merged, the commit that reverted it, and the git commands that re-derive both.

## What it is

Every fixture is a commit that passed review, passed CI, landed on the default branch, and was later reverted by a commit whose body names it. The project's own history states the verdict, so the ground truth is a fact in git, not an opinion about what bad code looks like.

**Status: 0.3.0.** 68 reverted changes and 54 controls from 11 repositories. The scorers, the verifier and an MCP server run, and [docs/guide.md](docs/guide.md) walks through how to use them to find out whether a review catches anything.

## The counting result

The most citable thing in this repository needs no labels:

    make counting

744 reverted changes, each sorted by three mechanical questions. The 744 are a fixed list at `sampling/candidates.jsonl`, and they are what the documented command writes over the pinned clones, not "the reverts in these twelve repositories": a revert whose named commit is absent from the clone is dropped. 217 (29.2%, Wilson 95% CI 26.0-32.5) touch a source file and state a reason. 276 (37.1%, 33.7-40.6) touch a source file and say nothing beyond the mechanical line git writes. 251 (33.7%, 30.4-37.2) touch no source file at all. Among the 493 that touch source, 44.0% state a reason.

`make rescan` measures what the harness misses by scanning the clones; `make coverage` only rewrites the paper's tables from the committed frame, so it cannot print a number the paper does not use. Three in ten commits in the population carry no `This reverts commit` line and are invisible to the harness. Over the whole population of 1,082 reverted changes the shares are 25.7% of all and 36.9% of those touching source, against 29.2% and 44.0% over the harness's own set. The wider-population figures come from the December 2026 scan in `sampling/coverage.json`, which has not been recomputed since the source rule was made single: the harness set moved by 3 of 744 when it was, so `make rescan` is owed before those four numbers are quoted again.

That is the filter rate a revert-derived defect dataset applies and does not report: a dataset built from source-touching reverts that state a reason keeps a bit over a quarter of the changes its authors started from. The command prints the same tables broken down by repository and by language, with a Wilson interval on every cell, and rewrites the copies in `paper/paper.md`. It cannot say whether a stated reason is accurate; nothing here reads a label.

## What it is for

A fixture answers one question: **would your grader have stopped this change at merge time?**

Point a check at the reverted commit, in a clone at that commit, and see whether it rejects the change. Then run the same check over the control set and count the flags. A grader that rejects everything catches every fixture and is worthless, which is why the control set ships with the corpus.

Judging blind is the point. The tools withhold the revert and the truth line until you ask for them, and every score comes with the coverage behind it: a rate over 12 of 68 reverted changes is not the corpus rate.

## What is in it

| tier | fixtures | meaning |
|---|---|---|
| A | 8 | the revert states a reason |
| B | 60 | a source change reverted, no stated reason |
| C | 0 | reverted, but the change looks like housekeeping |
| D | 54 | control: source changes with no revert in their history |

The 11 repositories are all Python projects: `pytest-dev/pytest` (27 of the 68), `confident-ai/deepeval`, `pydantic/pydantic`, `EleutherAI/lm-evaluation-harness`, `jlowin/fastmcp`, `encode/httpx`, `openai/openai-python`, `simonw/llm`, `pallets/flask`, `modelcontextprotocol/python-sdk`, `openai/evals`. There is no Rust, Java or TypeScript repository in the set, so nothing here speaks to those ecosystems. The paper's wider sample under `packets/` does include Ruby, Java, Rust and Go repositories; that is a working set, not this corpus.

A Go repository entered scope on 2027-01-02. `prometheus/prometheus` is the twelfth, and its first row is open as [#29](https://github.com/phanindrasai27/undone/issues/29): a revert does not stop being a reverted change because the project is not written in Python, and excluding a language for no reason but the accident of the sample is not a limit worth defending. The counts on this page are still the 68 Python rows, and they move when that row lands. [docs/limits.md](docs/limits.md) states the change and what it costs.

Tier A is the only part where the project says why it undid the change, and it carries a `catchable_by` field saying whether a machine check could have caught it:

| catchable_by | count |
|---|---|
| `suite_run` | 3 |
| `downstream_suite` | 1 |
| `static_check` | 1 |
| `none_not_a_defect` | 3 |

So: of the 8 changes a project undid with a stated reason, 5 were catchable by a machine and 3 were never defects. Quote that with the n. Eight cases is a pilot, not a rate, and no confidence interval belongs on it.

The other 60 reverted changes have no stated reason. They are published for completeness and for anyone who wants to label them; a catch rate over them would mix defects with design reversals and housekeeping.

## The other commands

    python3 corpus/verify.py

It re-opens every clone, checks that each known-bad commit exists, that its revert body names that exact commit, that no control commit has a revert naming it, and that every fixture has a truth line. It prints `68/68 revert fixtures verified` and `54/54 clean fixtures verified`. `tests/test_readme_numbers.py` reads this sentence, so a new row fails the suite here rather than leaving the page behind. It needs the clones, which are not in this repository (see below).

    python3 corpus/score.py

`results/matrix.json` records the sha256 of the fixtures and of the scorer it was computed
from. `python3 corpus/provenance.py` compares that record with this tree and answers with one
of three words: `holds` (inputs match, clones present, `corpus/score.py` reproduces it),
`incomplete` (inputs match, clones absent, so the numbers stand and cannot be re-derived here,
exit 3), or `refuted` (an input changed after the matrix was written, exit 1). A matrix whose
inputs are not recorded is refuted on principle: it is tied to no tree.

runs the four deterministic scorers and writes `results/matrix.json` and `results/matrix.md`.

## Use it from an MCP client

The corpus is also an MCP server, so an agent can work through it rather than read about it.

    uvx --from git+https://github.com/phanindrasai27/undone undone-mcp

From a clone, with nothing installed and no network:

    python3 corpus/mcp_server.py

Any client that launches a stdio server will take it. The JSON config most of them read:

    {
      "mcpServers": {
        "undone": {
          "command": "uvx",
          "args": ["--from", "git+https://github.com/phanindrasai27/undone", "undone-mcp"]
        }
      }
    }

Five tools:

| tool | what it does |
|---|---|
| `corpus_stats` | counts by class, tier, repository and `catchable_by` |
| `list_fixtures` | ids, subjects and file counts, filtered by class, tier, repo or `catchable_by`, with labels withheld |
| `get_fixture` | one fixture, the commands that reproduce it and where to clone it. `view=blind` (the default) is what a reviewer had at merge time; `view=truth` adds the label |
| `get_diff` | the patch, from a local clone if there is one, otherwise from github.com |
| `score_submission` | verdicts in, catches and false alarms out, with the coverage behind each number |

The server is standard-library Python and writes nothing. It reads `fixtures/*.jsonl`, and the only thing it fetches from the network is a commit diff, when you ask for one and no local clone has it.

```json
{
  "catches": {"flagged": 5, "judged": 5, "rate": 100.0},
  "false_alarms": {
    "controls": {"flagged": 0, "judged": 5, "rate": 0.0},
    "reverted_but_not_a_defect": {"flagged": 0, "judged": 3, "rate": 0.0},
    "total": {"flagged": 0, "judged": 8, "rate": 0.0}
  },
  "precision": {"flagged": 5, "judged": 5, "rate": 100.0},
  "coverage": {"reverted_changes": "8/68", "clean_changes": "5/54"}
}
```

That is a real response: a grader that flagged the five tier-A changes a machine could have caught, declined the three that were never defects, and flagged none of five controls. The response also carries a `caveats` list, left out of the block above for length; `tests/test_readme_numbers.py` makes the same call and compares every number here with what comes back, so this block cannot drift from the server.

The same grader with everything flagged reads 5 catches, 8 false alarms and 38.5% precision. A flag on one of the three never-defect reverts is a false alarm, not a catch, because the corpus label says that change was not wrong.

More detail, including the argument for each tool and what the server does not do: `docs/mcp.md`.

## Getting the clones

`repos/` is gitignored. `corpus/clones.json` records the 11 repositories and the HEAD sha each was pinned to on 2026-12-20:

    git clone https://github.com/<owner>/<name> repos/<owner>_<name>
    git -C repos/<owner>_<name> checkout <head_sha>

`corpus/build.py --from-manifest` does that for you, and can find candidate fixtures in any other repository (see below).

## Repository map

    VERSION                  the one version, read by the build and printed by the server
    fixtures/reverts.jsonl   the known-bad changes, one JSON object per line
    fixtures/clean.jsonl     the control set, same shape
    fixtures/manifest.json   counts, tiers, per-repo coverage
    fixtures/README.md       the data dictionary: every field, and how to add a fixture
    corpus/build.py          finds candidate reverts in a repository, and clones the corpus
    corpus/verify.py         re-checks every fixture against its clone
    corpus/show.py           prints one fixture and its reproduction
    corpus/score.py          the deterministic scorers and the matrix
    corpus/mcp_server.py     the corpus as an MCP server, standard library only
    corpus/clones.json       the clones and their pinned HEAD shas
    corpus/contributors.py   the credits list, printed from the fixtures rather than kept by hand
    pyproject.toml           packaging, so the MCP server runs from `uvx`
    docs/guide.md            how to check whether a review catches anything, worked through
    docs/datasheet.md        what the corpus is, how it was built, and what it must not be used to claim
    docs/limits.md           what this corpus cannot support
    docs/mcp.md              the MCP server: tools, arguments, client config, limits
    paper/paper.md           the protocol draft for the audit, results as placeholders
    paper/SOPs.md            the operating procedures for running that audit
    packets/                 the paper's working packets: 30 cases, a commit pair and the commands, not copies
    sampling/                the paper's sampling frame: 147 cases drawn from a wider set of repositories
    tests/                   the suite: the data, the server over stdio, the scoring, this page
    tools/acceptance.py      this README executed in a fresh virtualenv
    .github/workflows/       test, corpus and release
    Makefile                 the commands a contributor runs
    CHANGELOG.md             what changed, and what was measured
    docs/releasing.md        the tag-and-publish sequence

## Growing the corpus

`corpus/build.py` is the harness the fixtures came from. It finds every commit whose body says `This reverts commit <sha>`, resolves the target, and emits a candidate with the git fields filled and `truth`, `tier` and `catchable_by` left empty on purpose:

    python3 corpus/build.py --repo pytest-dev/pytest --clone
    python3 corpus/build.py --from-file sampling/repos.txt --out candidates.jsonl

Nothing in it writes a label. A person writes labels from the revert and the change, before any scorer exists, and `corpus/verify.py` refuses a fixture with no truth line. Scaling the corpus does not change that.

## Adding one fixture

One reverted commit is the whole unit of work, and it takes about twenty minutes:

1. Find a public revert whose body says `This reverts commit <sha>` and whose reverted change
   touched a source file.
2. Open "A fixture to add" in the issue templates and fill in the two shas. That is the form; a
   maintainer answers with whether it is in scope before you write anything.
3. Add the row to `fixtures/reverts.jsonl` following `fixtures/README.md`, with `contributor`
   set to the name you want in the corpus.
4. Run `python3 corpus/verify.py --lint`. It names the rule you broke, if you broke one, and it
   needs no clone.
5. Open the pull request. `corpus.yml` clones the repositories and re-derives your fixture, and
   `fixture.yml` lints it in seconds.

What you get: your name on the fixture, in `fixtures/reverts.jsonl`, and in the contributors
list `python3 corpus/contributors.py` prints. A dataset is cited by the people who contributed
to it, which is the only payment this repository can offer.

## Running the checks

Everything this repository claims is checked by something a stranger can run:

    make test        # the data, the server over stdio, the scoring, this page, the version
    make acceptance  # every command in this README, in a fresh virtualenv
    make selftest    # the server's own pass over all five tools

`make test` needs nothing but python3. `make acceptance` builds a virtualenv and installs the package into it, which is the one step that needs the network.

## What CI proves

Three workflows, on every push and pull request:

- `test.yml` runs the suite on 3.9 to 3.13, builds the wheel, speaks MCP to it from a clean environment, and runs this page in a fresh virtualenv.
- `corpus.yml` clones the repositories in `corpus/clones.json` at their pinned shas, re-derives every fixture, requires every row to verify rather than a count typed into the workflow, and fails if `results/` changes. That is the job that keeps the numbers here re-executed rather than inherited.
- `release.yml` builds the wheel and the sdist on a tag and serves the corpus from the installed wheel.

The page is checked twice. `tests/test_readme_numbers.py` fails when a number on the page disagrees with what the commands print. `tools/acceptance.py` fails when a command block no longer runs. Neither stores an expected number: the page is the expectation and the command is the fact.

## Releasing

A tag is a version marker until a PyPI trusted publisher exists for this repository, and only the account owner can add one. `docs/releasing.md` has the sequence. The publish job stays behind `publish: true`, so a tag produces a green run with the wheel and the sdist attached.

## Limits

Read `docs/datasheet.md` before deciding whether to trust the corpus, and `docs/limits.md` before quoting a number. The short version: the unit is a reverted change, not an agent run; tier A is 8 fixtures; the control set is a floor, because a change with no revert is weaker evidence than a revert; the sample is biased toward changes somebody noticed and undid; the eleven repositories are Python, with a Go one admitted on 2027-01-02.

## Licence

MIT, in `LICENSE`, and it covers everything in the repository: the code, the tests, the docs and
the fixture metadata in `fixtures/`.

The metadata is facts about public commits (shas, subjects, dates, file paths, URLs) plus two
sentences written here for each fixture, `truth` and `catchable_why`. Facts are not
copyrightable and no other project's code is copied into `fixtures/`. `packets/` stores a commit
pair and the commands that re-derive a diff rather than the diff itself, so the repository
redistributes no third-party source under its own licence.

There is no separate data licence, because there is no separate data corpus to license: what
ships is a list of pointers to public commits and the labels written for them.

## How to cite it

Cite the version you used, not `main`. The block below is the one in `CITATION.cff`, which is
the copy tools like GitHub and Zenodo read:

```
Bollarapu, Phanindra Sai. undone: a corpus of changes projects merged and then undid.
Version 0.2.0. 2026. https://github.com/phanindrasai27/undone
```

`CITATION.cff` carries `version: 0.3.0` because that is the version in the repository, and says
in the same file that 0.3.0 is not released: the latest release is v0.2.0, tagged on 20 December
2026. Cite the tag you used.

A release is citable by its tag: `https://github.com/phanindrasai27/undone/releases` lists them, and the tag for the version you used is the one to name.
Zenodo archives each release and mints a DOI once the repository's Zenodo integration is
switched on, which only the account owner can do; from that release on, `CITATION.cff` carries
the DOI and this block gains it. Until then, do not cite a DOI for this corpus, because there
isn't one.
