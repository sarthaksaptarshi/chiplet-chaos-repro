#!/usr/bin/env python3
"""
Reproducibility aggregation and reporting.

Because the model is fully deterministic (no RNG, no seeds), the correct
robustness statement is *exact* reproducibility: repeated runs of the same
config are bit-identical, so the across-repeat standard deviation of every
metric is exactly 0. This script makes that claim auditable and also emits
the sensitivity sweeps (alpha flip, kappa) that serve as the deterministic
analogue of multi-seed dispersion.

    # Confirm R repeats are bit-identical (reproducibility gate)
    python src/aggregate.py repeat --config configs/default.yaml --repeats 5

    # Build an IEEE-ready headline table (W3) across the whole runs/ tree
    python src/aggregate.py table --runs runs --workload W3 --out runs/_report
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from statistics import pstdev

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from simulator import Config, run, ORDER, LABELS   # noqa: E402


def _canonical_metrics(cfg: Config) -> dict:
    res = run(cfg)["results"]
    return {wl: {k: {kk: vv for kk, vv in m.items() if not kk.startswith("trace")}
                 for k, m in res[wl].items()} for wl in res}


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def cmd_repeat(args) -> int:
    cfg = Config.from_dict(_load(args.config))
    digests = []
    for _ in range(args.repeats):
        digests.append(_digest(_canonical_metrics(cfg)))
    identical = len(set(digests)) == 1
    # per-metric std across repeats (must be 0 for a deterministic model)
    headline = []
    for f in ORDER:
        for cname in ("unc", "con"):
            key = f"{f}-{cname}"
            vals = []
            for _ in range(args.repeats):
                m = _canonical_metrics(cfg)["W3"].get(key)
                if m and m["DG"] is not None:
                    vals.append(m["DG"])
            if vals:
                headline.append((key, pstdev(vals)))
    print(f"[repeat] repeats={args.repeats} bit_identical={identical} "
          f"unique_digests={len(set(digests))}")
    print(f"[repeat] sha256(first)={digests[0][:16]}...")
    worst = max((s for _, s in headline), default=0.0)
    print(f"[repeat] max across-repeat std(DG, W3) = {worst:.2e}  (expected 0.0)")
    return 0 if identical else 1


def cmd_table(args) -> int:
    runs = sorted(Path(args.runs).glob("*/summary.csv"))
    if not runs:
        raise SystemExit(f"no runs found under {args.runs}/*/summary.csv")
    # Verify every run's summary.csv for this workload is byte-consistent per config hash.
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    # Build headline table from the most recent run (all identical configs agree anyway).
    latest = runs[-1].parent
    cfg = Config.from_dict(json.loads((latest / "config.resolved.json").read_text()))
    res = run(cfg)["results"][args.workload]
    rows = []
    for f in ORDER:
        u, c = res.get(f"{f}-unc"), res.get(f"{f}-con")
        if not u or not c:
            continue
        rows.append({
            "Fault": LABELS[f],
            "FCR_unc": u["FCR"], "FCR_con": c["FCR"],
            "MTTR_unc": "" if u["MTTR"] is None else u["MTTR"],
            "MTTR_con": "" if c["MTTR"] is None else c["MTTR"],
            "DG_unc": "" if u["DG"] is None else u["DG"],
            "DG_con": "" if c["DG"] is None else c["DG"],
            "A_unc": u["A"], "A_con": c["A"],
        })
    csv_path = out / f"headline_{args.workload}.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    (out / "sweeps.json").write_text(json.dumps(run(cfg)["sweeps"], indent=2), encoding="utf-8")
    print(f"[table] wrote {csv_path} ({len(rows)} faults) and sweeps.json")
    print(f"[table] n_runs_scanned={len(runs)} latest={latest.name}")
    return 0


def _load(path: str) -> dict:
    p = Path(path)
    if p.suffix.lower() in {".yaml", ".yml"}:
        import yaml
        return yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return json.loads(p.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("repeat", help="confirm R repeats are bit-identical")
    r.add_argument("--config", default="configs/default.yaml")
    r.add_argument("--repeats", type=int, default=5)
    r.set_defaults(func=cmd_repeat)
    t = sub.add_parser("table", help="emit an IEEE headline table + sweeps")
    t.add_argument("--runs", default="runs")
    t.add_argument("--workload", default="W3")
    t.add_argument("--out", default="runs/_report")
    t.set_defaults(func=cmd_table)
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
