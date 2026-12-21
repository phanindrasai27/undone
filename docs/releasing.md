# Releasing

The wheel carries the fixtures, so a release is the corpus and the server at one version. That
version lives in `VERSION` and nowhere else: `pyproject.toml` reads it at build time, the server
prints it, and `tests/test_version.py` fails when `CITATION.cff`, `fixtures/manifest.json` or the
README's status line disagrees.

## What a tag does on its own

Push a tag and `release.yml` runs. It builds the sdist and the wheel, checks the metadata with
`twine`, installs the wheel into a clean environment, starts the server from it and calls
`corpus_stats`, then publishes a GitHub release named after the tag with both artifacts attached
and prints their names in the log. That part needs nothing from PyPI.

Publishing is the second job, and it is off unless the workflow is dispatched with
`publish: true`. A tag therefore produces a green run with the artifacts attached, not a red one.

## The one step that needs the account owner

PyPI's trusted publishing has to be configured once, by whoever owns the PyPI account, before
the publish job can work:

1. Sign in at https://pypi.org/manage/account/publishing/ and add a pending publisher:
   project `undone-mcp`, owner `phanindrasai27`, repository `undone`, workflow `release.yml`,
   environment `pypi`.
2. That is the whole configuration. There is no API token to store: the job authenticates with
   the OIDC identity of the run, which is why `release.yml` asks for `id-token: write`.

Until that exists, leave the publish job alone. Nothing in this repository is blocked by it: the
`uvx --from git+...` route in the README works from the tag or from `main` today.

## The sequence

    # 1. the version, in the one file that holds it
    echo 0.3.0 > VERSION
    # 2. the two files that state it, kept in step by hand and checked by the suite
    #    CITATION.cff  version:
    #    README.md     **Status: 0.3.0.**
    # 3. the entry that says what changed and what was measured
    #    CHANGELOG.md
    # 4. the checks, which must pass before the tag
    make test && make acceptance && make isolation
    # 5. the tag, and the run it starts
    git tag -a v0.3.0 -m "0.3.0" && git push origin v0.3.0

## What `make isolation` proves, and what it does not

It proves the tool environment is unchanged: the builder runs each packet's suite inside that
packet's own virtualenv, with HOME and TMPDIR redirected and credential-shaped variables
removed, and the machine's interpreter, the builder's home and the working tree are identical
afterwards. It does **not** sandbox the checkout. A third-party `conftest.py` still runs as an
unprivileged user and can write to world-writable paths, open network connections and read
files outside HOME. A green check here is a statement about the tool, not about the code being
built. For that, see the warning in `packets/README.md`: a disposable VM or container.

## The DOI

Zenodo archives a GitHub release and mints a DOI for it, and it only archives releases made
after the repository is switched on. The order matters:

1. The account owner signs in at https://zenodo.org/account/settings/github/ with GitHub, finds
   `phanindrasai27/undone` in the list and flips it on. `.zenodo.json` is already in the
   repository, so the archived record takes its title, creators, licence, keywords and
   description from there rather than from the repository name.
2. Push the next tag after that. The release it creates is the first one Zenodo archives, and
   the DOI appears on the record within a minute or two of the release.
3. Put the DOI in three places, in one commit: the `identifiers` block in `CITATION.cff`, the
   citation block in the README, and the badge line under the README's title if there is one.
   `tests/test_version.py` keeps the version in step; nothing checks the DOI, so it is a
   deliberate edit or it does not happen.

A DOI cannot be backdated onto v0.2.0: enabling the integration today archives the next release,
not the last one. That is the whole reason this file puts the step before the tag.

## After the run

- Download the wheel from the release's assets (or from the run's artifacts, which hold the same
  files), and install it into an empty environment. `undone-mcp --version` must print the version you tagged.
- If publishing is switched on, check that https://pypi.org/project/undone-mcp/ serves that
  version, and only then add the PyPI install line to the README. `tests/test_readme_numbers.py`
  fails while a `pip install` line in the README names anything that is not a release URL, so a
  page that promises a package before it exists cannot ship.

## What is not automated

The PyPI click in step 1, and the decision that a release is worth making. Everything else in
this document is a workflow or a test.
