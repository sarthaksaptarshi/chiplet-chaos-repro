# Convenience targets. `make repro` is the one-command reproduction.
PY ?= python
CFG ?= configs/default.yaml

.PHONY: setup run figures repeat table verify test repro clean

setup:
	$(PY) -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt

run:
	$(PY) src/run_experiment.py --config $(CFG)

figures:
	@d=$$(ls -dt runs/*/ | head -1); $(PY) src/make_figures.py --run $$d

repeat:
	$(PY) src/aggregate.py repeat --config $(CFG) --repeats 5

table:
	$(PY) src/aggregate.py table --runs runs --workload W3 --out runs/_report

verify:
	@d=$$(ls -dt runs/*/ | head -1); $(PY) scripts/verify_checksums.py $$d/SHA256SUMS

test:
	$(PY) -m pytest -q

# Full pipeline: run -> figures -> checksum -> determinism gate -> tables
repro: run figures verify repeat table
	@echo "[repro] complete."

clean:
	rm -rf runs/* figures/* .pytest_cache __pycache__ src/__pycache__
	@touch runs/.gitkeep figures/.gitkeep
