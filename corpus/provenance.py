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
import hashlib, json, os, sys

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

def main(argv):
    here = inputs()
    path = os.path.join(ROOT, "results", "matrix.json")
    matrix = json.load(open(path))
    if "--write" in argv:
        matrix["inputs"] = here
        json.dump(matrix, open(path, "w"), indent=1)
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
    repos = os.path.join(ROOT, "repos")
    have = sorted(os.listdir(repos)) if os.path.isdir(repos) else []
    want = json.load(open(os.path.join(ROOT, "corpus", "clones.json")))
    want = want.get("repos", want) if isinstance(want, dict) else want
    if len(have) < len(want):
        print(f"incomplete: inputs match ({here['fixtures_n']} fixture files, scorers {here['scorers'][:12]}), "
              f"but {len(want)-len(have)} of {len(want)} clones are absent, so the numbers stand and cannot be re-derived here")
        return 3
    print("holds: inputs match and every clone is present; python3 corpus/score.py reproduces the matrix")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
