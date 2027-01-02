# undone: the corpus, the checks a contributor runs, and the wheel.
# Everything here works on a bare Python 3.9+ with no dependencies.

.PHONY: help test blind-summary acceptance selftest rules verify score counting coverage rescan frame2 recount corpus wheel isolation provenance clean

help:
	@echo "make test        the suite: the data, the server, the scoring, this page, the version"
	@echo "make blind-summary  rewrite results/blind-run.json from the blind-run verdicts"
	@echo "make acceptance  run this README's commands in a fresh virtualenv"
	@echo "make selftest    the server's own pass over all five tools"
	@echo "make rules       rewrite the rule tables in CONTRIBUTING.md from the code"
	@echo "make corpus      clone every repository in corpus/clones.json at its pinned sha"
	@echo "make verify      re-derive every fixture against its clone"
	@echo "make score       run the four scorers and rewrite results/"
	@echo "make provenance  say whether results/matrix.json still describes this tree"
	@echo "make counting    print the counting result and rewrite its tables in paper/paper.md"
	@echo "make coverage    rewrite the coverage tables in paper/paper.md from the committed frame"
	@echo "make rescan      scan the clones again and rewrite sampling/coverage.json"
	@echo "make frame2      check out the fourteen replication clones and rescan them into sampling/frame2.json"
	@echo "make recount     rebuild screened.jsonl and every counting table from the pinned clones"
	@echo "make wheel       build the sdist and the wheel into dist/"
	@echo "make isolation   prove a packet build cannot touch the machine that runs it"
	@echo "make clean       remove build output and the clones"

test:
	python3 -m unittest discover -s tests -t . -p "test_*.py"

blind-summary:
	python3 results/blind_summary.py

provenance:
	python3 corpus/provenance.py

acceptance:
	python3 tools/acceptance.py

selftest:
	python3 corpus/mcp_server.py --selftest

rules:
	python3 tools/rules.py --write

counting:
	python3 sampling/counting.py --paper
	python3 sampling/counting.py

coverage:
	python3 sampling/coverage.py --tables-from sampling/coverage.json --paper

rescan:
	python3 sampling/coverage.py --since 2020-01-01 --out sampling/coverage.json

frame2:
	python3 sampling/pin_clones.py --manifest sampling/clones-frame2.json --dir .frame2-clones
	python3 sampling/coverage.py --repos .frame2-clones --since 2020-01-01 --out sampling/frame2.json \
	  --only $$(python3 -c "import json;print(','.join(r['repo'] for r in json.load(open('sampling/clones-frame2.json'))['repos']))")

recount:
	python3 sampling/pin_clones.py --dir .counting-clones
	python3 corpus/build.py --refresh sampling/candidates.jsonl --repos .counting-clones
	python3 sampling/screen.py --repos .counting-clones
	python3 sampling/counting.py --paper
	python3 sampling/coverage.py --repos .counting-clones --since 2020-01-01 --paper

corpus:
	python3 corpus/build.py --from-manifest

verify:
	python3 corpus/verify.py

score:
	python3 corpus/score.py

wheel:
	python3 -m build

isolation:
	python3 tools/isolation_check.py

clean:
	rm -rf .counting-clones .frame2-clones
	rm -rf dist build *.egg-info repos .undone-acceptance
