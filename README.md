# Chiplet Chaos-Engineering — Reproducibility Package

Reproducible experiments for the IEEE EIT 2027 paper *"Chaos Engineering and Fault
Injection for System-Level Reliability of Heterogeneous and Chiplet-Based Architectures."*

- **Baseline:** conventional static-redundancy / reboot-failover recovery.
- **Proposed:** chaos-engineering framework — steady-state hypothesis, blast-radius
  containment, and graceful-degradation policies.
- **Environment:** Python 3.11 + NumPy + Matplotlib.
- **Data:** none external. A fully **deterministic synthetic simulator** generates all
  numbers, so reproduction is *exact* (bit-identical), not statistical.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python src/run_experiment.py --config configs/default.yaml   # -> runs/<ts>_<git>/
make figures                                                 # fig3/fig4 for the latest run
make repeat                                                  # bit-identical reproduction gate
make test                                                    # determinism + headline regression
```

Or one command for the whole pipeline (run → figures → checksums → determinism → tables):

```bash
make repro        # or: docker build -t chiplet-chaos . && docker run --rm chiplet-chaos
```

> **Peer-review evidence:** `SUPPLEMENT.md` holds the F3/F4 baseline+ablation table,
> the correctness-checker coverage/delay/leakage/overhead sweep, the injection-location
> sweep, the public-data calibration anchor, and the row→run mapping. The checker and
> location sweeps are emitted in `runs/<dir>/results.json`.

## Repository layout

```
chiplet-chaos-repro/
├── configs/              # YAML hyperparameters (the only experiment inputs)
│   ├── default.yaml      #   canonical parameters -> reproduces the paper
│   └── sweep_kappa020.yaml
├── src/
│   ├── simulator.py      # pure, deterministic model: Config + run(cfg) -> results
│   ├── run_experiment.py # CLI: config -> immutable runs/<ts>_<git>/ with metadata+checksums
│   ├── make_figures.py   # rebuild IEEE figures from a run (Okabe–Ito palette)
│   ├── aggregate.py      # reproducibility gate (repeat) + IEEE headline table (table)
│   └── env_capture.py    # git/time/hardware/version capture + SHA-256 helpers
├── scripts/
│   ├── verify_checksums.py  # verify any SHA256SUMS manifest
│   └── fetch_data.py        # OPTIONAL template for a future public-dataset extension
├── tests/test_determinism.py
├── data/{raw,processed,checksums}/   # raw/ & processed/ are git-ignored, tracked by checksum
├── runs/                 # git-ignored experiment outputs (regenerated)
├── figures/              # git-ignored generated figures
├── .vscode/              # recommended extensions, settings, launch configs
├── requirements.txt · environment.yml · Dockerfile · Makefile
└── LICENSE (MIT) · DATA_LICENSE.md · CITATION.cff
```

---

## 1. Dataset licensing & provenance

**There is no external dataset to license.** This is a strength for an IEEE artifact:
the whole experiment is derivable from source, so a reviewer can regenerate every number
without downloading anything. See `DATA_LICENSE.md`. What stands in for "data provenance":

- every run pins its exact inputs (`config.resolved.json`) and environment
  (`metadata.json`: git commit + dirty flag, UTC timestamp, hardware, Python/NumPy versions);
- every output file is fingerprinted in `SHA256SUMS`, so results can be proven unaltered
  (`python scripts/verify_checksums.py runs/<dir>/SHA256SUMS`).

**If you later add a public dataset**, use `scripts/fetch_data.py`. It encodes the policy
you asked for: it only accepts a clear, redistribution-permitting licence (CC0, CC BY 4.0,
ODbL, MIT, Apache-2.0, public domain, …); it **refuses** restricted / research-only /
missing licences unless you explicitly override (because *no licence stated ≠ open*); it
downloads over HTTPS without touching the bytes; and it pins a SHA-256 plus a provenance
sidecar. To confirm a candidate dataset's licence: check the landing page's stated terms
(not just a README), the host's licence field (Kaggle/HF "License", data.gov "License"),
and prefer an SPDX identifier; archive the licence text alongside the checksum.

## 2. VS Code reproducible workspace

Open the folder in VS Code and accept the recommended extensions (`.vscode/extensions.json`):
Python, Pylance, Black, Ruff/isort, Jupyter, YAML, GitLens, Docker. `.vscode/settings.json`
points the interpreter at `.venv`, enables pytest, sets `PYTHONHASHSEED=0` in integrated
terminals, format-on-save, and a 100-col ruler. `.vscode/launch.json` has one-click
"Run experiment" and "Reproducibility: repeat ×5" debug targets.

Environment isolation — pick one, all pinned:

```bash
python -m venv .venv && pip install -r requirements.txt   # venv
conda env create -f environment.yml                       # conda
docker build -t chiplet-chaos .                           # docker (most reproducible)
```

`.gitignore` keeps `data/raw/`, `runs/`, `figures/`, and envs out of version control —
large/regenerable artifacts are tracked by checksum, not committed.

## 3. Experiment execution & logging

- **Config-driven.** All hyperparameters live in `configs/*.yaml` → `Config` (no magic
  numbers in code). Override per run without editing files:
  `python src/run_experiment.py --config configs/default.yaml --set kappa=0.20 --tag k020`.
- **Determinism.** The model uses no RNG; `PYTHONHASHSEED=0` and pinned versions make runs
  bit-identical across machines. (A `seed` field is unnecessary here; the determinism gate
  proves it.)
- **Structured logging.** Each run writes `summary.csv` (IEEE table source), `traces_W3.csv`
  (figure source), `results.json` (full + sweeps), `config.resolved.json`, and
  `metadata.json` (git commit, timestamp, hardware, library versions), then `SHA256SUMS`.
- **Robustness reporting.** For a deterministic model the honest "multi-seed" statement is
  *zero across-repeat variance*: `python src/aggregate.py repeat --repeats 5` confirms
  bit-identical reproduction (max std = 0). The paper's **sensitivity sweeps** (α-threshold
  that flips the uncontained hotspot; thermal-coupling κ sweep; W1/W2/W3 workload mix) are
  the deterministic analogue of dispersion and are emitted to `runs/_report/sweeps.json`.
  *If you later introduce any stochastic component, add a `seed` to `Config`, loop it in
  `run_experiment.py`, and report mean ± 95% CI / a paired test across seeds.*

## 4. IEEE submission-readiness checklist

Document in the paper and the supplementary artifact package:

- [ ] **Method:** baseline and proposed framework, with the steady-state hypothesis,
      containment rule, and degradation policies stated precisely.
- [ ] **Data statement:** "No external dataset; fully deterministic synthetic simulation,"
      plus the unit inventory (20 units) and workload definitions.
- [ ] **Metrics:** FCR, MTTR-analogue, DG = min(1, T_f/T_ideal), availability A over the
      measurement window, each with its formula and tolerances (α, β, γ).
- [ ] **Protocol:** fault × config matrix (uncontained / conventional / proposed +
      containment-only / policy-only ablations) across W1/W2/W3.
- [ ] **Environment:** OS, Python 3.11, pinned `requirements.txt`, and the per-run
      `metadata.json` (commit, hardware, versions).
- [ ] **Exact commands:** `make repro`, or the explicit `run_experiment.py` /
      `make_figures.py` / `aggregate.py` invocations above.
- [ ] **Reproducibility evidence:** determinism gate output (bit-identical, std = 0) and
      the regression test pinning headline numbers (`pytest`).
- [ ] **Artifact integrity:** `SHA256SUMS` for every result file; `verify_checksums.py`.
- [ ] **Licensing:** code under MIT (`LICENSE`); data statement in `DATA_LICENSE.md`;
      `CITATION.cff` for how to cite.
- [ ] **Availability:** public repo URL + tagged release/commit hash cited in the paper.

## Headline W3 result (reproduced by this package)

| Fault | FCR (unc→con) | MTTR (unc→con) | DG (unc→con) | A (unc→con) |
|-------|---------------|----------------|--------------|-------------|
| F1 link       | 0.55 → 0.95 | — → 0   | 0.67 → 1.00 | 0.01 → 1.00 |
| F2 thermal    | 0.70 → 0.95 | 0 → 0   | 0.88 → 1.00 | 1.00 → 1.00 |
| F3 die loss   | 0.65 → 0.95 | — → 18  | 0.55 → 0.97 | 0.00 → 0.89 |
| F4 protocol   | 0.00 → 0.90 | — → 4   | 0.03 → 0.95 | 0.00 → 0.97 |

Generate it yourself: `python src/aggregate.py table --runs runs --workload W3`.
