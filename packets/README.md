# packets

Working packets for the audit in `paper/`, one directory per case. This is **not** the corpus
in `fixtures/`: the packets come from a wider sampling frame (see `sampling/`), and the shipped
benchmark is the 68 reverted changes and 54 controls in `fixtures/`. Nothing in the README's
counts refers to this directory.

Thirty packets, drawn from eleven repositories across six languages. `batch-1.md` is the index
for the seven that were rebuilt on era-matched interpreters, with the block rate and what it
measured.

## Before you build one

Building a packet clones a third-party repository and **runs its test suite**, which means
running that project's `conftest.py`, `pytest.ini` and build scripts. The builder keeps that run
inside a per-packet virtualenv with a redirected HOME and a filtered environment
(`python3 tools/isolation_check.py` proves the tool environment survives), but a virtualenv is
not a sandbox: the code still runs as your user and can reach the network and the filesystem.

Run packet builds in a disposable VM or container with no host credentials, no mounted home
directory and restricted networking. Reading an existing packet, running `corpus/verify.py`,
`corpus/score.py`, `corpus/verify.py --lint` and `make test` touch only the committed corpus
and need none of that.

## What a packet contains

| file | what it is |
|---|---|
| `record.md` | the revert commit, its pull request, and any issue either names, verbatim |
| `case.json` | the two shas, the metadata, the interpreter, and the exit code of every step |
| `diff.stat.txt`, `diff.numstat.txt` | what the change touched: file names and line counts |
| `logs/` | the project's own suite at the reverted commit and at its parent, and its static checks |
| `labels/stated.jsonl`, `labels/verified.jsonl` | the two labels, written by a person |
| `README.md` | what to read, in what order, and the commands that re-derive the rest |

## Why there is no diff in here

An earlier version of this directory stored `diff.patch`, the change itself. Those files were
verbatim code from eleven other projects, under eleven other licences (Apache-2.0 among them),
inside a repository that is MIT. Rather than write a licence note explaining why that was fine,
the packets store the pointer and the commands:

    git clone https://github.com/<owner>/<name> <clone>
    git -C <clone> show <bad_sha>
    git -C <clone> show -s --format=%B <revert_sha>

Every packet's `README.md` has these lines with its own shas filled in, and `case.json` records
the tree the commands were run at, so the packet is reproducible without redistributing anyone's
source. It also makes the packets the same kind of object as `fixtures/`: a pointer to a public
commit plus a label written here.
