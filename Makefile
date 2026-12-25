# undone: the corpus, the checks a contributor runs, and the wheel.
# Everything here works on a bare Python 3.9+ with no dependencies.

.PHONY: help test acceptance selftest verify score counting coverage recount corpus wheel isolation clean

help:
	@echo "make test        the suite: the data, the server, the scoring, this page, the version"
	@echo "make acceptance  run this README's commands in a fresh virtualenv"
	@echo "make selftest    the server's own pass over all five tools"
	@echo "make corpus      clone the eleven repositories at their pinned shas"
	@echo "make verify      re-derive every fixture against its clone"
	@echo "make score       run the four scorers and rewrite results/"
	@echo "make counting    print the counting result and rewrite its tables in paper/paper.md"
	@echo "make coverage    measure what the harness misses, and rewrite its tables in paper/paper.md"
	@echo "make recount     rebuild screened.jsonl and every counting table from the pinned clones"
	@echo "make wheel       build the sdist and the wheel into dist/"
	@echo "make isolation   prove a packet build cannot touch the machine that runs it"
	@echo "make clean       remove build output and the clones"

test:
	python3 -m unittest discover -s tests -t . -p "test_*.py"

acceptance:
	python3 tools/acceptance.py

selftest:
	python3 corpus/mcp_server.py --selftest

counting:
	python3 sampling/counting.py --paper
	python3 sampling/counting.py

coverage:
	python3 sampling/coverage.py --since 2020-01-01 --out sampling/coverage.json
	python3 sampling/coverage.py --tables-from sampling/coverage.json --paper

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
	rm -rf .counting-clones
	rm -rf dist build *.egg-info repos .undone-acceptance
