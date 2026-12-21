#!/usr/bin/env python3
"""Build one evidence packet for one reverted change.

A packet is a folder a labeller opens and reads. Everything mechanical is already done:
the checkout, the test suite at the reverted commit and at its parent, the project's own
static checks, the diff summary, and the revert message with its pull request and linked
issue text. The labeller's job is two labels and nothing else.

    python3 paper/packet.py --repo simonw/llm --bad-sha 2bfd039f --revert-sha 31b02ecf
    python3 paper/packet.py --case rev-simonw_llm-31b02ecf --clones corpus/clones.json

Output: packets/<case_id>/ with README.md, case.json, record.md, diff.*, logs/, labels/.
Every step writes its artifact even when it fails, and the failure is recorded in
case.json. A packet that says "the suite did not run" is evidence; a packet that hides it
is not.

Standard library only. Public repositories only. Set GITHUB_TOKEN to raise the API rate
limit above 60 requests an hour.

This runs a third-party repository's test suite. The suite runs inside a per-packet virtualenv
with HOME and TMPDIR redirected and credential-shaped variables removed, which keeps the tool
environment intact (proved by tools/isolation_check.py), but a virtualenv is not a sandbox: the
code runs as your user and can reach the network and the filesystem. Build packets in a
disposable VM or container with no host credentials, no mounted home and restricted networking.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPOS = os.path.join(ROOT, "repos")
PACKETS = os.path.join(ROOT, "packets")
API = "https://api.github.com"
TEST_CMD = os.environ.get("PACKET_TEST_CMD", "")
SUITE_TIMEOUT = int(os.environ.get("PACKET_SUITE_TIMEOUT", "900"))


def sh(cmd, cwd=None, timeout=None, env=None):
    """Run a command, return (rc, output). Never raises on a non-zero exit."""
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s\n"
    except FileNotFoundError as e:
        return 127, f"not found: {e}\n"


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(text)


def make_venv(path):
    """A virtualenv for this packet alone, or (None, why not).

    Building a packet installs the project and runs its suite. Done with the machine's own
    interpreter that replaces the runner's pytest with the project's, and the damage lands in
    the environment the tool itself runs in. Every install and every test below therefore runs
    inside this virtualenv, and pip is told to refuse anything else.
    """
    rc, text = sh([sys.executable, "-m", "venv", path], timeout=300)
    if rc != 0 or not os.path.exists(os.path.join(path, "bin", "python")):
        return None, (text or "python -m venv produced no bin/python").strip()[:400]
    return os.path.join(path, "bin", "python"), ""


SECRET_ENV = re.compile(r"(TOKEN|SECRET|PASSWORD|CREDENTIAL|API_?KEY|^AWS_|^GH_|^GITHUB|^GROQ|^OPENAI)", re.I)


def venv_env(venv, home, tmp):
    """The environment every install and every test in a packet runs under.

    A project's suite can ship a conftest.py or a pytest.ini, which run as code before the first
    test does. Running that with the builder's environment means handing it the builder's HOME
    and whatever credential happens to be exported, so both are replaced: HOME and TMPDIR point
    inside the packet's sandbox, and every token-shaped variable is dropped.
    """
    env = dict(os.environ)
    env["VIRTUAL_ENV"] = venv
    env["PATH"] = os.path.join(venv, "bin") + os.pathsep + env.get("PATH", "")
    env["HOME"] = home
    env["TMPDIR"] = tmp
    # a leaked PYTHONPATH put another interpreter's packages in front of the venv, which is one
    # of the two environment blockers this repository already paid for once
    env.pop("PYTHONPATH", None)
    env["PIP_REQUIRE_VIRTUALENV"] = "1"
    for name in list(env):
        if SECRET_ENV.search(name):
            del env[name]
    return env


def in_venv(cmd, py):
    """Point a detected command at the packet's interpreter instead of the machine's."""
    if cmd and cmd[0] in ("python3", "python"):
        return [py] + list(cmd[1:])
    return list(cmd)


def api(path):
    req = urllib.request.Request(API + path)
    req.add_header("Accept", "application/vnd.github+json")
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode())
    except Exception as e:  # 404, rate limit, offline
        return {"_error": str(e)}


# Layouts where the project's own suite sits below the repository root. Homebrew keeps its
# Gemfile in Library/Homebrew; a root-only check calls that project unsuited and records
# nothing, which is a fact about the detector rather than about the change. Anything not in
# this table stays "no runner detected" until someone adds its line here.
NESTED_MANIFESTS = [
    ("Library/Homebrew/Gemfile",
     (["bundle", "install", "--quiet"], ["bundle", "exec", "rake", "test"])),
]


def detect_suite(repo_dir):
    """Return (install_cmd, test_cmd, subdir) for the project's own suite, or (None, None, "")."""
    if TEST_CMD:
        return [], TEST_CMD.split(), ""
    has = lambda p: os.path.exists(os.path.join(repo_dir, p))
    # The language's own runner first: a monorepo can carry a package.json for its front end
    # while its suite is Go or Maven, and picking the wrong one produces a confident wrong log.
    if has("go.mod"):
        return None, ["go", "test", "./..."], ""
    if has("Cargo.toml"):
        return None, ["cargo", "test", "--quiet"], ""
    if has("pom.xml"):
        return None, ["mvn", "-q", "-B", "-DskipITs", "test"], ""
    if has("gradlew"):
        return None, ["./gradlew", "test", "--console=plain"], ""
    if has("Gemfile"):
        return ["bundle", "install", "--quiet"], ["bundle", "exec", "rake", "test"], ""
    for rel, (inst, test) in NESTED_MANIFESTS:
        if has(rel):
            return inst, test, os.path.dirname(rel)
    if has("package.json"):
        try:
            pkg = json.load(open(os.path.join(repo_dir, "package.json")))
        except Exception:
            pkg = {}
        if "test" in (pkg.get("scripts") or {}):
            return ["npm", "ci", "--no-audit", "--no-fund"], ["npm", "test", "--silent"], ""
    if has("pyproject.toml") or has("setup.py") or has("setup.cfg"):
        return (["python3", "-m", "pip", "install", "-q", "-e", "."],
                ["python3", "-m", "pytest", "-x", "-q", "-rf"], "")
    if has("Makefile"):
        return None, ["make", "test"], ""
    return None, None, ""


def static_checks(repo_dir, paths):
    """The checks the project itself configures, over the changed files."""
    out, cmds = [], []
    py = [p for p in paths if p.endswith(".py")]
    cfg = ""
    for f in ("pyproject.toml", "setup.cfg", "tox.ini", ".flake8"):
        p = os.path.join(repo_dir, f)
        if os.path.exists(p):
            cfg += open(p, errors="ignore").read()
    if py:
        cmds.append(["python3", "-m", "compileall", "-q"] + py)
        if "ruff" in cfg:
            cmds.append(["python3", "-m", "ruff", "check"] + py)
        if "mypy" in cfg:
            cmds.append(["python3", "-m", "mypy"] + py)
    if not cmds:
        out.append("no project-configured static check applies to the changed files\n")
    for cmd in cmds:
        rc, text = sh(cmd, cwd=repo_dir, timeout=180)
        out.append(f"$ {' '.join(cmd)}\nexit {rc}\n{text[:8000]}\n")
    return "\n".join(out)


def record(repo, bad_sha, revert_sha, revert_body):
    """Revert message, its pull request, and any issue it names, as text with URLs."""
    parts = [f"# Record for {repo}@{bad_sha[:8]}\n"]
    parts.append(f"## Revert commit {revert_sha}\nhttps://github.com/{repo}/commit/{revert_sha}\n\n```\n{revert_body.strip()}\n```\n")

    pulls = api(f"/repos/{repo}/commits/{revert_sha}/pulls")
    if isinstance(pulls, list) and pulls:
        for pr in pulls[:2]:
            n = pr.get("number")
            parts.append(f"## Pull request #{n}: {pr.get('title','')}\n{pr.get('html_url','')}\n\n{pr.get('body') or '(empty body)'}\n")
            comments = api(f"/repos/{repo}/issues/{n}/comments?per_page=30")
            if isinstance(comments, list):
                for c in comments:
                    parts.append(f"- @{c.get('user',{}).get('login','?')} ({c.get('created_at','')}): {c.get('body','')}\n")
            reviews = api(f"/repos/{repo}/pulls/{n}/reviews?per_page=20")
            if isinstance(reviews, list):
                for r in reviews:
                    if r.get("body"):
                        parts.append(f"- review by @{r.get('user',{}).get('login','?')} [{r.get('state','')}]: {r.get('body','')}\n")
    else:
        parts.append("## Pull request\nnone linked to the revert commit\n")

    refs = sorted(set(re.findall(r"(?:^|\s)#(\d{1,6})", revert_body)))
    for num in refs[:3]:
        issue = api(f"/repos/{repo}/issues/{num}")
        if "_error" in issue:
            parts.append(f"## Issue #{num}\nnot retrievable: {issue['_error']}\n")
            continue
        parts.append(f"## Issue #{num}: {issue.get('title','')}\n{issue.get('html_url','')}\nstate: {issue.get('state','')}\n\n{issue.get('body') or '(empty body)'}\n")
        comments = api(f"/repos/{repo}/issues/{num}/comments?per_page=30")
        if isinstance(comments, list):
            for c in comments:
                parts.append(f"- @{c.get('user',{}).get('login','?')} ({c.get('created_at','')}): {c.get('body','')}\n")
    return "\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo")
    ap.add_argument("--bad-sha")
    ap.add_argument("--revert-sha")
    ap.add_argument("--case", help="case id, as in the corpus")
    ap.add_argument("--clones", default=os.path.join(ROOT, "corpus", "clones.json"))
    ap.add_argument("--local-repo", help="build from a local git repository instead of cloning")
    ap.add_argument("--out-dir", help="write the packet here instead of packets/<case_id>")
    ap.add_argument("--skip-suite", action="store_true", help="skip install and test runs")
    ap.add_argument("--keep-venv", action="store_true", help="keep the packet's virtualenv")
    args = ap.parse_args()

    repo, bad, revert = args.repo, args.bad_sha, args.revert_sha
    if args.local_repo and not repo:
        # a packet from a local repository is for the isolation check and for a project that is
        # not on GitHub yet; the record's API calls then fail and say so, which is a fact about
        # the packet rather than a reason to refuse it
        repo = "local/" + os.path.basename(os.path.abspath(args.local_repo))
    if args.case:
        m = re.match(r"^rev-(.+)-([0-9a-f]{8})$", args.case)
        if not m:
            sys.exit("case id must look like rev-owner_repo-sha8")
        repo = m.group(1).replace("_", "/", 1)
        revert = args.case.split("-")[-1]
        clones = json.load(open(args.clones)) if os.path.exists(args.clones) else {"repos": []}
        for r in clones["repos"]:
            if r["repo"] == repo:
                args.clone_pin = r.get("head_sha")
        fixtures = os.path.join(ROOT, "fixtures", "reverts.jsonl")
        if os.path.exists(fixtures):
            for line in open(fixtures):
                row = json.loads(line)
                if row["id"] == args.case:
                    bad = row["bad_sha"]
                    revert = row["revert_sha"]
                    break
    if not (repo and bad and revert):
        ap.error("give --repo, --bad-sha and --revert-sha, or --case")

    case_id = f"rev-{repo.replace('/', '_', 1)}-{revert[:8]}"
    out = args.out_dir or os.path.join(PACKETS, case_id)
    os.makedirs(out, exist_ok=True)
    logs = os.path.join(out, "logs")
    os.makedirs(logs, exist_ok=True)
    repo_dir = args.local_repo or os.path.join(REPOS, repo.replace("/", "_", 1))
    steps = {}

    # 1. clone and checkout
    if args.local_repo:
        steps["clone"] = {"local": os.path.abspath(args.local_repo)}
    elif not os.path.isdir(os.path.join(repo_dir, ".git")):
        os.makedirs(REPOS, exist_ok=True)
        rc, text = sh(["git", "clone", "--filter=blob:none", "--quiet",
                       f"https://github.com/{repo}.git", repo_dir], timeout=600)
        steps["clone"] = {"exit": rc, "note": text[:400]}
    rc, tree = sh(["git", "-C", repo_dir, "rev-parse", f"{bad}^{{tree}}"])
    rc2, head = sh(["git", "-C", repo_dir, "rev-parse", "HEAD"])
    steps["checkout"] = {"exit": rc, "tree": tree.strip(), "head": head.strip()}
    write(os.path.join(logs, "checkout.txt"),
          f"head {head.strip()}\nbad_sha {bad}\ntree_at_bad {tree.strip()}\n")

    # 2. metadata and diff
    rc, meta = sh(["git", "-C", repo_dir, "show", "-s", "--format=%H%n%ad%n%s%n%b", "--date=short", bad])
    write(os.path.join(out, "diff.stat.txt"), sh(["git", "-C", repo_dir, "show", "--stat", "--format=", bad])[1])
    write(os.path.join(out, "diff.numstat.txt"), sh(["git", "-C", repo_dir, "show", "--numstat", "--format=", bad])[1])
    # The diff is deliberately not written into the packet: it is another project's code under
    # another project's licence. The packet keeps the pointer and the commands (see README.md).

    paths = [l.split("\t")[-1] for l in sh(["git", "-C", repo_dir, "show", "--numstat", "--format=", bad])[1].splitlines() if l.strip()]
    rc, revert_body = sh(["git", "-C", repo_dir, "show", "-s", "--format=%B", revert])

    # a project can require a newer interpreter than the machine has; that is a fact a
    # labeller needs to see, not something to paper over
    requires, local = "", ".".join(map(str, sys.version_info[:3]))
    for f in ("pyproject.toml", "setup.py", "setup.cfg"):
        rc_f, blob = sh(["git", "-C", repo_dir, "show", f"{bad}:{f}"])
        if rc_f == 0 and blob:
            m = re.search(r"requires-python\s*=\s*[\"']([^\"']+)[\"']", blob)
            if m:
                requires = m.group(1)
                break
    env_note = ""
    if requires and re.search(r">=\s*3\.(1[1-9])", requires) and sys.version_info < (3, 11):
        env_note = f"project requires {requires}, this machine has {local}; the suite may not run"

    # 3. suite, at the reverted commit and at its parent, inside this packet's own sandbox
    if args.skip_suite:
        steps["suite"] = {"skipped": True}
    else:
        sh(["git", "-C", repo_dir, "checkout", "--quiet", bad])
        install, test, sub = detect_suite(repo_dir)
        suite_cwd = os.path.join(repo_dir, sub) if sub else repo_dir
        steps["suite"] = {"install": install, "test": test}
        if sub:
            steps["suite"]["dir"] = sub

        # A virtualenv, a HOME and a TMPDIR for this packet alone, and no credential in the
        # environment. The project's own conftest.py or pytest.ini runs as code before the first
        # test does, so a packet build that used the machine's interpreter would hand a
        # submitted project the builder's environment and let it install over the runner.
        sandbox = tempfile.mkdtemp(prefix="undone-packet-")
        venv, home, tmp = (os.path.join(sandbox, n) for n in ("venv", "home", "tmp"))
        for d in (home, tmp):
            os.makedirs(d, exist_ok=True)
        steps["suite"]["sandbox"] = {"root": sandbox, "home": home, "tmp": tmp}
        py, why = make_venv(venv)
        if py:
            steps["suite"]["isolated"] = {"python": py, "credentials": "stripped",
                                          "home": home, "tmp": tmp}
            env = venv_env(venv, home, tmp)
        else:
            # No fallback to the shared interpreter. A suite that cannot be run inside the
            # packet's own sandbox is recorded as blocked, with the reason.
            steps["suite"]["blocked"] = "no virtualenv: " + why
            write(os.path.join(logs, "suite_at_bad.log"),
                  "this packet's suite was not run: a virtualenv could not be created, and "
                  "installing into the shared interpreter is not an option.\n" + why + "\n")
            write(os.path.join(logs, "suite_at_bad.rc"), "125\n")
            test = None
        if test and py and shutil.which(test[0]) is None and test[0] not in ("python3", "python"):
            # Ruby, Go and the rest: the toolchain has to exist on the machine. That is a fact
            # about the packet, not a passing test, so it is a block with its reason.
            steps["suite"]["blocked"] = "toolchain absent: " + test[0]
            write(os.path.join(logs, "suite_at_bad.log"),
                  "the toolchain for this project is not installed here: %s\n" % test[0])
            write(os.path.join(logs, "suite_at_bad.rc"), "127\n")
            test = None
        if not test and "blocked" not in steps["suite"]:
            steps["suite"]["note"] = "no suite detected; record it in evidence_notes"
            write(os.path.join(logs, "suite_at_bad.log"), "no test command detected for this project\n")
        elif test:
            install, test = in_venv(install, py), in_venv(test, py)
            steps["suite"]["install"], steps["suite"]["test"] = install, test
            if install:
                rc, text = sh(install, cwd=suite_cwd, timeout=SUITE_TIMEOUT, env=env)
                write(os.path.join(logs, "install.log"), text[:200000])
                steps["suite"]["install_exit"] = rc
                # a bare install often leaves the test runner out; the project's own test or dev
                # extra is the honest second attempt, inside the same virtualenv
                for req in ("requirements/tests.txt", "requirements/test.txt",
                            "requirements/dev.txt", "dev-requirements.txt",
                            "requirements.txt"):
                    if sh(["git", "-C", repo_dir, "cat-file", "-e", f"{bad}:{req}"])[0] == 0:
                        sh(["git", "-C", repo_dir, "show", f"{bad}:{req}"], timeout=30)
                        rc_r, text_r = sh([py, "-m", "pip", "install", "-q", "-r", req],
                                          cwd=suite_cwd, timeout=SUITE_TIMEOUT, env=env)
                        write(os.path.join(logs, "install.log"), text + f"\n# {req} exit {rc_r}\n" + text_r[:200000])
                        steps["suite"].setdefault("requirements", []).append({"file": req, "exit": rc_r})
                if rc != 0 or sh(test[:3] + ["--version"], cwd=suite_cwd, timeout=60, env=env)[0] != 0:
                    for extra in (".[test]", ".[dev]", ".[tests]"):
                        rc2, text2 = sh([py, "-m", "pip", "install", "-q", "-e", extra],
                                        cwd=suite_cwd, timeout=SUITE_TIMEOUT, env=env)
                        write(os.path.join(logs, "install.log"), text + "\n" + text2[:200000])
                        if rc2 == 0:
                            steps["suite"]["install_extra"] = extra
                            break
                    # pytest goes into the packet's virtualenv, never into the machine's
                    sh([py, "-m", "pip", "install", "-q", "pytest"], cwd=suite_cwd,
                       timeout=300, env=env)
            for label, ref in (("bad", bad), ("parent", f"{bad}^")):
                sh(["git", "-C", repo_dir, "checkout", "--quiet", ref])
                rc, text = sh(test, cwd=suite_cwd, timeout=SUITE_TIMEOUT, env=env)
                write(os.path.join(logs, f"suite_at_{label}.log"), text[:400000])
                write(os.path.join(logs, f"suite_at_{label}.rc"), f"{rc}\n")
                steps["suite"][f"{label}_exit"] = rc
            sh(["git", "-C", repo_dir, "checkout", "--quiet", bad])
        if args.keep_venv:
            steps["suite"]["venv_kept"] = venv
        else:
            shutil.rmtree(sandbox, ignore_errors=True)
            steps["suite"]["sandbox"]["removed"] = True

            # a failure that is identical at the parent is not attributable to the change
            def failing_tests(path):
                out = []
                try:
                    for line in open(path, errors="ignore"):
                        m = re.match(r"^FAILED\s+(\S+)", line.strip())
                        if m:
                            out.append(m.group(1))
                except OSError:
                    pass
                return out

            def first_error(path):
                try:
                    for line in open(path, errors="ignore"):
                        if re.match(r"^(E\s+\w*Error|ImportError|ModuleNotFoundError|\w*Error:)", line.strip()):
                            return line.strip()[:200]
                except OSError:
                    return ""
                return ""
            e_bad = first_error(os.path.join(logs, "suite_at_bad.log"))
            e_par = first_error(os.path.join(logs, "suite_at_parent.log"))
            bad_rc = steps["suite"].get("bad_exit")
            par_rc = steps["suite"].get("parent_exit")
            f_bad = failing_tests(os.path.join(logs, "suite_at_bad.log"))
            f_par = failing_tests(os.path.join(logs, "suite_at_parent.log"))
            steps["suite"]["failing_at_bad"] = f_bad[:10]
            steps["suite"]["failing_at_parent"] = f_par[:10]
            if bad_rc == 0:
                steps["suite"]["verdict"] = "suite_passed"
            elif par_rc == 0:
                steps["suite"]["verdict"] = "fails_only_at_bad"
            elif f_bad and set(f_bad) & set(f_par):
                steps["suite"]["verdict"] = "same_failure_at_both"
                steps["suite"]["note"] = ("this test fails at both commits, so it is not attributable "
                                          "to the change: " + ", ".join(sorted(set(f_bad) & set(f_par))[:5]))
            else:
                steps["suite"]["verdict"] = "fails_at_both"
                steps["suite"]["note"] = (
                    "the suite fails at the reverted commit and at its parent "
                    f"(exit {bad_rc} and {par_rc}), so nothing here is attributable to the change "
                    "until the environment is rebuilt. " + (e_bad or "no error line found"))

    # 4. static checks
    write(os.path.join(logs, "static.log"), static_checks(repo_dir, paths))
    steps["static"] = {"paths": len(paths)}

    # 5. the record
    write(os.path.join(out, "record.md"), record(repo, bad, revert, revert_body))

    # 6. case.json and the labeller's README
    case = {"case_id": case_id, "repo": repo, "bad_sha": bad, "revert_sha": revert,
            "meta": meta.strip().splitlines()[:3], "changed_paths": paths,
            "requires_python": requires, "local_python": local, "env_note": env_note,
            "steps": steps, "built_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    write(os.path.join(out, "case.json"), json.dumps(case, indent=1))

    template = {"case_id": case_id, "repo": repo, "bad_sha": bad, "revert_sha": revert,
                "bad_date": case["meta"][1] if len(case["meta"]) > 1 else "",
                "revert_date": "", "labeller": "", "labelled_on": "",
                "stated_reason": "", "stated_reason_quote": "", "stated_reason_source": "",
                "verified_cause": "", "catchable_by": "", "evidence_paths": [],
                "evidence_notes": "", "minutes_spent": 0, "disputed": False,
                "schema_version": "1.0"}
    for which in ("stated", "verified"):
        write(os.path.join(out, "labels", f"{which}.jsonl"), json.dumps(template) + "\n")

    write(os.path.join(out, "README.md"), f"""# Packet {case_id}

Everything mechanical is done. Your job is two labels, about fifteen minutes.

Read in this order:

1. `record.md` the revert message, its pull request, and any issue it names
2. `diff.stat.txt` what the change touched, then the diff itself from git:
   `git -C <clone> show {bad}` (see Reproduce below; the packet does not store the diff)
3. `logs/suite_at_bad.rc` and `logs/suite_at_parent.rc` the suite at the reverted commit and at its parent
4. `logs/suite_at_bad.log` the first failing test, if the suite failed
5. `logs/static.log` the project's own static checks
6. `case.json` the commands and exit codes behind all of it

The suite ran inside a virtualenv of its own, with HOME and TMPDIR inside a sandbox and every
credential-shaped variable removed from the environment, because a project's `conftest.py` runs
as code before the first test does. `steps.suite.sandbox` in `case.json` records where, and
`steps.suite.isolated` records the interpreter. `python3 tools/isolation_check.py` proves it.

Then write:

- `labels/stated.jsonl`: the reason the project gives, S1 to S10, quoted verbatim, from `record.md` only
- `labels/verified.jsonl`: what the evidence shows, V1 to V9, with `evidence_paths` naming the files above

Do not open `labels/verified.jsonl` while writing `labels/stated.jsonl`.

Where the packet is thin, say so in `evidence_notes` rather than guessing.
{("**Environment warning:** " + env_note + ". If the suite could not run, record `catchable_by: none` only if nothing else could have caught it, and say what was blocked.") if env_note else ""}

## Reproduce

The packet stores pointers, not other projects' code. The diff and the revert body come from
the repository:

    git clone https://github.com/{repo} <clone>
    git -C <clone> show {bad}
    git -C <clone> show -s --format=%B {revert}

Then run:

    python3 paper/verify_labels.py packets/{case_id}/labels/*.jsonl
""")
    print(f"packet {case_id}")
    for k, v in steps.items():
        print(f"  {k}: {v}")
    print(f"  size: {sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(out) for f in fs)//1024} KB")


if __name__ == "__main__":
    main()
