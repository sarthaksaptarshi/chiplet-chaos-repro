# Data provenance and licensing

**This study uses no external dataset.** All quantitative results are produced by a
fully deterministic, synthetic simulation (`src/simulator.py`). There is therefore no
third-party data licence to clear, and results are reproducible from source alone.

- **Inputs:** only the parameters in `configs/*.yaml` (mapped to `src/simulator.py::Config`).
- **Generated "data":** `runs/<dir>/summary.csv`, `traces_W3.csv`, `results.json`.
- **Provenance:** each run records git commit, timestamp, hardware, and library versions
  in `metadata.json`, and SHA-256 of every output in `SHA256SUMS`.
- **Code licence:** MIT (see `LICENSE`).

If a future extension ingests a public dataset, use `scripts/fetch_data.py`, which
refuses non-permissive/unclear licences, pins a SHA-256, and records provenance. Note:
a dataset with **no stated licence is not open** — treat it as all-rights-reserved.
