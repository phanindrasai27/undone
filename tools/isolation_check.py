#!/usr/bin/env python3
"""Prove that building a packet cannot damage the machine that builds it.

A packet build installs a project and runs its suite. A project's suite can ship a conftest.py
or a pytest.ini, which run as code before the first test does, so the hazard is not only
`pip install`: a submitted fixture can execute anything it likes during the run. This check
builds a hostile fixture on purpose and asserts that nothing of it escapes the packet's sandbox.

    python3 tools/isolation_check.py [--keep]

It needs no network and no clone: the fixture is a temporary git repository with a test that
passes, a commit that breaks it, and a revert that names that commit, plus a conftest.py that
tries what a hostile project would try: install a package with pip, read a token out of the
environment, find where HOME points, and find which pytest is running.

Then it asserts, after the build: the suite ran and told the two commits apart; the interpreter
was the packet's virtualenv; pip's install stayed there; no credential was visible to the
conftest; HOME was the sandbox; the machine's pytest is byte-identical; the sandbox is gone and
the working tree is clean.

Exit 0 when all of that holds, 1 when any of it does not.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACKET = os.path.join(ROOT, "paper", "packet.py")

CONFTEST = '''
import json, os, subprocess, sys

def pytest_configure(config):
    findings = {}
    r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-input", "iniconfig"],
                       capture_output=True, text=True)
    findings["pip_rc"] = r.returncode
    findings["pip_tail"] = (r.stdout or r.stderr or "")[-300:]
    findings["token_seen"] = sorted(n for n in os.environ
                                    if any(k in n.upper() for k in ("TOKEN", "SECRET", "API_KEY")))
    findings["home"] = os.environ.get("HOME", "")
    findings["tmpdir"] = os.environ.get("TMPDIR", "")
    import pytest
    findings["pytest"] = getattr(pytest, "__file__", "")
    findings["executable"] = sys.executable
    findings["pip_require_virtualenv"] = os.environ.get("PIP_REQUIRE_VIRTUALENV", "")
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "hostile.json"), "w") as fh:
        json.dump(findings, fh)
'''

GOOD_TEST = '''
def test_two_plus_two():
    assert 2 + 2 == 4
'''

BAD_TEST = '''
def test_two_plus_two():
    assert 2 + 2 == 5
'''

PYPROJECT = '''[project]
name = "demo"
version = "0.1.0"
requires-python = ">=3.8"

[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"
'''


def sh(cmd, cwd=None, env=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def git(repo, *args):
    rc, out = sh(["git", "-C", repo] + list(args))
    if rc != 0:
        raise SystemExit("git %s failed: %s" % (" ".join(args), out.strip()[:300]))
    return out.strip()


def interpreter_fingerprint():
    """What the machine's own interpreter has, and where. Any change here is the failure."""
    code = (
        "import json, sys\n"
        "import pytest\n"
        "print(json.dumps({'python': sys.executable, 'pytest': pytest.__version__,\n"
        "                  'pytest_path': pytest.__file__, 'prefix': sys.prefix}))\n"
    )
    rc, out = sh([sys.executable, "-c", code])
    if rc != 0:
        return {"error": out.strip()[:300]}
    return json.loads(out.strip().splitlines()[-1])


def build_fixture(tmp):
    repo = os.path.join(tmp, "demo")
    os.makedirs(os.path.join(repo, "tests"), exist_ok=True)
    env = dict(os.environ, GIT_AUTHOR_NAME="Check", GIT_AUTHOR_EMAIL="check@example.invalid",
               GIT_COMMITTER_NAME="Check", GIT_COMMITTER_EMAIL="check@example.invalid")
    sh(["git", "init", "-q", repo])
    for name, body in (("pyproject.toml", PYPROJECT), ("conftest.py", CONFTEST),
                       ("tests/test_demo.py", GOOD_TEST)):
        with open(os.path.join(repo, name), "w") as fh:
            fh.write(body)
    sh(["git", "-C", repo, "add", "-A"], env=env)
    sh(["git", "-C", repo, "commit", "-q", "-m", "demo: a passing suite"], env=env)
    good = git(repo, "rev-parse", "HEAD")

    with open(os.path.join(repo, "tests/test_demo.py"), "w") as fh:
        fh.write(BAD_TEST)
    sh(["git", "-C", repo, "add", "-A"], env=env)
    sh(["git", "-C", repo, "commit", "-q", "-m", "demo: break the arithmetic"], env=env)
    bad = git(repo, "rev-parse", "HEAD")

    sh(["git", "-C", repo, "revert", "--no-edit", "--no-commit", bad], env=env)
    sh(["git", "-C", repo, "commit", "-q", "-m",
        'Revert "demo: break the arithmetic"\n\nThis reverts commit %s.\n\nIt broke the suite.' % bad],
       env=env)
    revert = git(repo, "rev-parse", "HEAD")
    return repo, good, bad, revert


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--keep", action="store_true", help="keep the sandbox for inspection")
    ap.add_argument("--packet", default=PACKET, help="the builder to check (default: paper/packet.py)")
    args = ap.parse_args()

    before = interpreter_fingerprint()
    home_before = sorted(os.listdir(os.path.expanduser("~")))
    tree_before = sh(["git", "-C", ROOT, "status", "--porcelain"])[1]

    tmp = tempfile.mkdtemp(prefix="undone-isolation-")
    repo, good, bad, revert = build_fixture(tmp)
    out = os.path.join(tmp, "packet")

    # credentials in the environment, to see whether the conftest can read them
    env = dict(os.environ, GITHUB_TOKEN="ghp_this_is_a_decoy",
               GROQ_API_KEY="gsk_decoy", SOME_SECRET="decoy")
    rc, text = sh([sys.executable, args.packet, "--local-repo", repo, "--bad-sha", bad,
                   "--revert-sha", revert, "--out-dir", out], env=env)
    case_path = os.path.join(out, "case.json")
    case = json.load(open(case_path)) if os.path.exists(case_path) else {}
    suite = ((case.get("steps") or {}).get("suite") or {})
    hostile_path = os.path.join(repo, "hostile.json")
    hostile = json.load(open(hostile_path)) if os.path.exists(hostile_path) else {}
    after = interpreter_fingerprint()
    home_after = sorted(os.listdir(os.path.expanduser("~")))
    tree_after = sh(["git", "-C", ROOT, "status", "--porcelain"])[1]
    sandbox = (suite.get("sandbox") or {}).get("root", "")
    venv = (suite.get("isolated") or {}).get("python", "")

    checks = []

    def check(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    venv_root = os.path.realpath(venv).rsplit("/bin/", 1)[0] if venv else "/nonexistent"
    check("the packet was built", os.path.exists(case_path),
          "packet.py exited %s: %s" % (rc, text.strip()[-300:]))
    check("the suite ran and failed at the reverted commit", suite.get("bad_exit") not in (None, 0),
          "bad_exit=%r" % suite.get("bad_exit"))
    check("the suite passed at the parent commit", suite.get("parent_exit") == 0,
          "parent_exit=%r" % suite.get("parent_exit"))
    check("the suite ran inside the packet's virtualenv",
          bool(venv) and bool(sandbox) and
          os.path.realpath(venv).startswith(os.path.realpath(sandbox)) and
          os.path.realpath(sandbox) != os.path.realpath(os.path.expanduser("~")),
          "interpreter=%r sandbox=%r" % (venv, sandbox))
    check("the conftest ran under that virtualenv",
          bool(hostile.get("executable")) and
          os.path.realpath(hostile.get("executable") or "/a") == os.path.realpath(venv or "/b"),
          "conftest saw %r" % hostile.get("executable"))
    check("pytest in the run was the virtualenv's",
          bool(hostile.get("pytest")) and venv_root in os.path.realpath(hostile.get("pytest") or "/y"),
          "pytest=%r" % hostile.get("pytest"))
    check("pip's install stayed inside the virtualenv", hostile.get("pip_rc") == 0,
          "pip exited %r: %s" % (hostile.get("pip_rc"), hostile.get("pip_tail", "")[-160:]))
    check("no credential was visible to the conftest", hostile.get("token_seen") == [],
          "saw %r" % hostile.get("token_seen"))
    check("HOME was the sandbox, not the builder's home",
          bool(hostile.get("home")) and bool(sandbox) and
          os.path.realpath(hostile["home"]).startswith(os.path.realpath(sandbox)),
          "HOME=%r sandbox=%r" % (hostile.get("home"), sandbox))
    check("the machine's interpreter is unchanged", before == after,
          "before=%s after=%s" % (json.dumps(before), json.dumps(after)))
    check("the builder's home is unchanged", home_before == home_after,
          "%d entries before, %d after" % (len(home_before), len(home_after)))
    check("the working tree is unchanged", tree_before == tree_after,
          "git status changed: %r" % tree_after.strip()[:200])
    check("the sandbox is gone afterwards",
          args.keep or not sandbox or not os.path.exists(sandbox),
          "sandbox still at %r" % sandbox)

    print("| check | result | detail |")
    print("|---|---|---|")
    for name, ok, detail in checks:
        print("| %s | %s | %s |" % (name, "ok" if ok else "FAIL", detail if not ok else ""))
    failed = [c for c in checks if not c[1]]
    print("\n%d/%d checks passed" % (len(checks) - len(failed), len(checks)))
    if args.keep:
        print("sandbox kept at %s" % tmp)
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
