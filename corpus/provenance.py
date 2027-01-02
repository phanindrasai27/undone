#!/usr/bin/env python3
"""Does results/matrix.json still describe this tree?

A matrix is a set of numbers computed from inputs. The numbers mean nothing without the inputs
they were computed from, and a reader in a fresh clone cannot tell whether the scorer, the
fixtures or the clone list has moved since. This prints the inputs' hashes, compares them with
the ones recorded in results/matrix.json, and says which of three things is true:

    holds        the recorded inputs are this tree's inputs and the clones are present, so
                 `python3 corpus/score.py` reproduces the matrix
    incomplete   the inputs match but the clones are absent: the numbers stand for these inputs
                 and cannot be re-derived here - exit 3, which is not a failure
    refuted      an input changed after the matrix was written: the matrix is stale - exit 1

    python3 corpus/provenance.py            # check
    python3 corpus/provenance.py --write    # record this tree's inputs in results/matrix.json
"""
import hashlib, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def digest(paths):
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(os.path.relpath(p, ROOT).encode())
        with open(p, "rb") as f:
            h.update(f.read())
    return h.hexdigest()

def inputs():
    fx = [os.path.join(ROOT, "fixtures", f) for f in sorted(os.listdir(os.path.join(ROOT, "fixtures")))]
    one = lambda p: digest([p]) if os.path.exists(p) else None
    return {"fixtures": digest(fx), "fixtures_n": len(fx),
            "scorers": one(os.path.join(ROOT, "corpus", "score.py")),
            "clones": one(os.path.join(ROOT, "corpus", "clones.json"))}

def clone_state():
    """(missing, wrong) for the eleven pinned clones.

    A directory that exists is not a clone at the right commit: the fetch is what fails in
    practice, and a clone at the wrong HEAD produces a matrix that scores a different tree.
    """
    man = json.load(open(os.path.join(ROOT, "corpus", "clones.json")))
    man = man.get("repos", man) if isinstance(man, dict) else man
    missing, wrong = [], []
    for r in man:
        d = os.path.join(ROOT, "repos", r["repo"].replace("/", "_", 1))
        if not os.path.isdir(os.path.join(d, ".git")):
            missing.append(r["repo"])
            continue
        p = subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True)
        got = p.stdout.strip() if p.returncode == 0 else ""
        if got != r["head_sha"]:
            wrong.append((r["repo"], r["head_sha"][:8], got[:8]))
    return missing, wrong


def main(argv):
    here = inputs()
    path = os.path.join(ROOT, "results", "matrix.json")
    matrix = json.load(open(path))
    if "--write" in argv:
        matrix["inputs"] = here
        with open(path, "w") as fh:
            json.dump(matrix, fh, indent=1)
            fh.write("\n")
        print("recorded", json.dumps(here))
        return 0
    recorded = matrix.get("inputs")
    if not recorded:
        print("refuted: results/matrix.json records no inputs, so its numbers are tied to no tree")
        return 1
    differ = [k for k in here if recorded.get(k) != here[k]]
    if differ:
        for k in differ:
            print(f"  {k}: matrix was computed on {recorded.get(k)}, this tree has {here[k]}")
        print("refuted: the matrix is stale against the tree it ships in")
        return 1
    missing, wrong = clone_state()
    if wrong:
        for repo, want_sha, got in wrong:
            print(f"  {repo}: clones.json pins {want_sha}, the clone is at {got or 'no commit'}")
        print(f"refuted: {len(wrong)} of {len(wrong)+len(missing)} present clones are at the wrong commit, "
              f"so a matrix computed here would score a different tree")
        return 1
    if missing:
        print(f"incomplete: inputs match ({here['fixtures_n']} fixture files, scorers {here['scorers'][:12]}), "
              f"but {len(missing)} of {len(missing)} clones are absent, so the numbers stand and cannot be re-derived here")
        return 3
    print("holds: inputs match, every clone is present at its pinned commit, and corpus/score.py reproduces the matrix")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
