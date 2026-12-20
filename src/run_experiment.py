#!/usr/bin/env python3
"""
Config-driven experiment runner.

Example
-------
    python src/run_experiment.py --config configs/default.yaml
    python src/run_experiment.py --config configs/default.yaml --tag kappa020 \
        --set kappa=0.20

Each invocation creates an immutable run directory:

    runs/<UTC-timestamp>_<githash>[_<tag>]/
        config.resolved.json   resolved parameters actually used
        metadata.json          git commit, timestamp, hardware, versions
        summary.csv            per-workload/fault/config metrics (IEEE table source)
        traces_W3.csv          per-step traces for W3 (figure source)
        results.json           full machine-readable results + sweeps
        SHA256SUMS             checksums of every output file above
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from simulator import Config, run              # noqa: E402
import env_capture                             # noqa: E402

ROOT = HERE.parent


def load_config(path: str | None) -> dict:
    if not path:
        return {}
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() in {".yaml", ".yml"}:
        try:
            import yaml
        except ImportError as exc:                       # pragma: no cover
            raise SystemExit("PyYAML is required for YAML configs: pip install pyyaml") from exc
        return yaml.safe_load(text) or {}
    return json.loads(text)


def apply_overrides(d: dict, overrides: list[str]) -> dict:
    """Apply --set key=value overrides (value parsed as JSON, else string)."""
    for item in overrides or []:
        if "=" not in item:
            raise SystemExit(f"--set expects key=value, got {item!r}")
        key, val = item.split("=", 1)
        try:
            d[key] = json.loads(val)
        except json.JSONDecodeError:
            d[key] = val
    return d


def write_summary_csv(path: Path, results: dict) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["workload", "fault_config", "Tideal", "T", "C", "FCR", "MTTR", "DG", "A"])
        for wl in results:
            for key, m in results[wl].items():
                w.writerow([wl, key, m["Tideal"], m["T"], m["C"], m["FCR"],
                            "" if m["MTTR"] is None else m["MTTR"],
                            "" if m["DG"] is None else m["DG"], m["A"]])


def write_traces_csv(path: Path, results: dict, steps: int, workload: str = "W3") -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["step", "fault_config", "throughput", "latency", "correctness", "pass"])
        for key, m in results[workload].items():
            if "trace_T" not in m:
                continue
            for i in range(steps):
                w.writerow([i, key,
                            round(float(m["trace_T"][i]), 4),
                            round(float(m["trace_L"][i]), 4),
                            round(float(m["trace_C"][i]), 4),
                            int(m["trace_pass"][i])])


def strip_traces(results: dict) -> dict:
    return {wl: {k: {kk: vv for kk, vv in m.items() if not kk.startswith("trace")}
                 for k, m in results[wl].items()} for wl in results}


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the chiplet chaos-engineering experiment.")
    ap.add_argument("--config", default="configs/default.yaml", help="YAML/JSON config path")
    ap.add_argument("--set", dest="overrides", action="append", default=[],
                    metavar="key=value", help="override a config field (repeatable)")
    ap.add_argument("--tag", default="", help="optional label appended to the run directory")
    ap.add_argument("--outdir", default="runs", help="parent directory for run outputs")
    args = ap.parse_args()

    raw = apply_overrides(load_config(args.config), args.overrides)
    cfg = Config.from_dict(raw)
    out = run(cfg)
    results = out["results"]

    meta = env_capture.collect({"config_path": args.config, "overrides": args.overrides})
    stamp = meta["timestamp_utc"].replace(":", "").replace("-", "")
    short = (meta["git"]["commit"] or "nogit")[:8]
    name = f"{stamp}_{short}" + (f"_{args.tag}" if args.tag else "")
    run_dir = Path(args.outdir) / name
    run_dir.mkdir(parents=True, exist_ok=True)

    (run_dir / "config.resolved.json").write_text(json.dumps(cfg.to_dict(), indent=2), encoding="utf-8")
    (run_dir / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    write_summary_csv(run_dir / "summary.csv", results)
    write_traces_csv(run_dir / "traces_W3.csv", results, cfg.steps, "W3")
    dump = {"config": cfg.to_dict(), "results": strip_traces(results),
            "sweeps": out["sweeps"], "checker_sweep": out["checker_sweep"],
            "location_sweep": out["location_sweep"],
            "recovery_stages": out["recovery_stages"]}
    (run_dir / "results.json").write_text(json.dumps(dump, indent=2), encoding="utf-8")

    outputs = [run_dir / f for f in
               ("config.resolved.json", "metadata.json", "summary.csv",
                "traces_W3.csv", "results.json")]
    env_capture.write_sha256sums(outputs, run_dir / "SHA256SUMS")

    print(f"[run_experiment] wrote {run_dir}")
    print(f"[run_experiment] git={short} dirty={meta['git']['dirty']} "
          f"python={meta['software']['python']} numpy={meta['software']['numpy']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
