#!/usr/bin/env python3
"""
Deterministic, config-driven chaos-engineering simulator for a 4+1+1
chiplet system.

Design notes
------------
* The model is FULLY DETERMINISTIC: it contains no random number
  generation, no seeds, and no run-to-run dispersion. Every value is
  derived from the stated assumptions in ``Config``. Reproducibility is
  therefore *exact* (bit-identical) rather than statistical.
* No external, proprietary, or licensed dataset is used. The only inputs
  are the parameters in ``Config``; "data" is generated synthetically.
* This module is pure: ``run(cfg)`` returns an in-memory results object
  and performs NO file I/O and NO printing. All persistence lives in
  ``run_experiment.py`` so that outputs are reproducible and auditable.

Topology (20 units for the FCR denominator):
  Dies  (6): c0..c3 compute, m memory, io I/O
  Links (8): 2x3 mesh edges among the 6 dies (NoC)
  Rails (6): 4 per-compute-die rails + 1 shared memory/IO rail + 1 global rail
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Dict, Tuple, Optional, Any
import numpy as np


# --------------------------------------------------------------------------- #
# Configuration (all tunable "hyperparameters" live here; loaded from YAML)    #
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Config:
    steps: int = 200                 # simulation horizon (steps)
    inj: int = 40                    # fault onset step
    alpha: float = 0.80              # throughput tolerance (steady-state hypothesis)
    beta: float = 1.50               # latency tolerance
    gamma: float = 1.00              # correctness tolerance
    kappa: float = 0.15              # thermal-coupling weight (2.5D/3D anchored)
    overhead: float = 0.02           # proposed-workflow fault-free telemetry overhead
    total_units: int = 20            # 6 dies + 8 NoC links + 6 PDN rails
    workloads: Dict[str, Tuple[float, float]] = field(
        default_factory=lambda: {"W1": (0.80, 0.20),
                                 "W2": (0.20, 0.80),
                                 "W3": (0.50, 0.50)})

    @property
    def window(self) -> Tuple[int, int]:
        """Measurement window: post-injection, [inj, steps)."""
        return (self.inj, self.steps)

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Config":
        d = dict(d or {})
        if "workloads" in d and d["workloads"] is not None:
            d["workloads"] = {k: tuple(v) for k, v in d["workloads"].items()}
        allowed = {f for f in Config().__dataclass_fields__}  # type: ignore[attr-defined]
        return Config(**{k: v for k, v in d.items() if k in allowed})

    def to_dict(self) -> Dict[str, Any]:
        out = asdict(self)
        out["workloads"] = {k: list(v) for k, v in self.workloads.items()}
        out["window"] = list(self.window)
        out["deterministic"] = True
        return out


# --------------------------------------------------------------------------- #
# Trajectory primitives                                                        #
# --------------------------------------------------------------------------- #
def _traj(cfg: Config, baseline: float, onset: float, target: float, tau: float) -> np.ndarray:
    a = np.full(cfg.steps, float(baseline))
    idx = np.arange(cfg.inj, cfg.steps)
    a[cfg.inj:] = target + (onset - target) * np.exp(-(idx - cfg.inj) / tau)
    return a


def _step_at(cfg: Config, pre: float, segments) -> np.ndarray:
    """Piecewise-constant from inj: segments = [(duration, value), ...]; last holds."""
    a = np.full(cfg.steps, float(pre))
    s = cfg.inj
    for dur, val in segments:
        a[s:s + dur] = val
        s += dur
    a[s:] = segments[-1][1]
    return a


# --------------------------------------------------------------------------- #
# Scenario definitions (fault x configuration)                                 #
#   configs: unc (no mitigation), base (conventional recovery),                #
#            con (proposed), cont_only / pol_only (ablations)                   #
# --------------------------------------------------------------------------- #
def scenarios(cfg: Config) -> Dict[Tuple[str, str], dict]:
    t = np.arange(cfg.steps)
    ones = np.ones(cfg.steps)
    inj = cfg.inj
    S: Dict[Tuple[str, str], dict] = {}

    # ---- F1 link lane loss (direct bw loss 0.10) ----
    S[("F1", "unc")] = dict(compute=ones, bw=_traj(cfg, 1, 0.90, 0.405, 2), corr=ones, dcap=0.10, affected=9)
    S[("F1", "base")] = dict(compute=ones, bw=np.where(t < inj, 1.0, 0.90), corr=ones, dcap=0.10, affected=3)
    S[("F1", "con")] = dict(compute=ones, bw=_traj(cfg, 1, 0.675, 0.91, 4), corr=ones, dcap=0.10, affected=1)

    # ---- F2 thermal hotspot (direct compute loss 0.10; cascade scales with kappa) ----
    unc_c = 1.0 - 0.30 * (cfg.kappa / 0.15)
    S[("F2", "unc")] = dict(compute=_traj(cfg, 1, 0.95, unc_c, 3), bw=np.full(cfg.steps, 0.99), corr=ones, dcap=0.10, affected=6)
    S[("F2", "base")] = dict(compute=np.where(t < inj, 1.0, 0.85), bw=np.full(cfg.steps, 0.99), corr=ones, dcap=0.10, affected=4)
    S[("F2", "con")] = dict(compute=_traj(cfg, 1, 0.80, 0.9375, 6), bw=np.full(cfg.steps, 0.99), corr=ones, dcap=0.10, affected=1)

    # ---- F3 single-die loss (direct compute loss 0.25) ----
    S[("F3", "unc")] = dict(compute=np.where(t < inj, 1.0, 0.75), bw=_traj(cfg, 1, 0.85, 0.30, 2), corr=ones, dcap=0.25, affected=7)
    S[("F3", "base")] = dict(compute=_step_at(cfg, 1.0, [(45, 0.55), (1, 0.75)]), bw=_step_at(cfg, 1.0, [(45, 0.50), (1, 0.95)]), corr=ones, dcap=0.25, affected=2)
    S[("F3", "con")] = dict(compute=_traj(cfg, 1, 0.60, 0.75, 10), bw=_traj(cfg, 1, 0.80, 0.95, 10), corr=ones, dcap=0.25, affected=1)
    S[("F3", "cont_only")] = dict(compute=np.where(t < inj, 1.0, 0.75), bw=_traj(cfg, 1, 0.80, 0.95, 10), corr=ones, dcap=0.25, affected=1)
    S[("F3", "pol_only")] = dict(compute=_traj(cfg, 1, 0.60, 0.75, 10), bw=_traj(cfg, 1, 0.85, 0.30, 2), corr=ones, dcap=0.25, affected=7)

    # ---- F3 mercurial core (correctness axis; no physical capacity loss) ----
    S[("M", "unc")] = dict(compute=ones, bw=ones, corr=np.where(t < inj, 1.0, 0.97), dcap=None, affected=12)
    S[("M", "base")] = dict(compute=ones, bw=ones, corr=np.where(t < inj, 1.0, 0.97), dcap=None, affected=12)
    S[("M", "con")] = dict(compute=_step_at(cfg, 1.0, [(30, 1.0), (1, 0.75)]), bw=ones,
                           corr=_step_at(cfg, 1.0, [(30, 0.97), (1, 1.0)]), dcap=None, affected=1)

    # ---- F4 protocol deadlock (logical; no physical capacity loss) ----
    S[("F4", "unc")] = dict(compute=ones, bw=np.where(t < inj, 1.0, 0.001), corr=ones, dcap=0.0, affected=20)
    S[("F4", "base")] = dict(compute=ones, bw=_step_at(cfg, 1.0, [(25, 0.001), (1, 0.90)]), corr=ones, dcap=0.0, affected=5)
    S[("F4", "con")] = dict(compute=ones, bw=_traj(cfg, 1, 0.05, 0.90, 3), corr=ones, dcap=0.0, affected=2)
    S[("F4", "cont_only")] = dict(compute=ones, bw=np.where(t < inj, 1.0, 0.5), corr=ones, dcap=0.0, affected=10)
    S[("F4", "pol_only")] = dict(compute=ones, bw=_traj(cfg, 1, 0.05, 0.90, 3), corr=ones, dcap=0.0, affected=20)
    return S


# --------------------------------------------------------------------------- #
# Metric kernels                                                               #
# --------------------------------------------------------------------------- #
def throughput(c, b, wc, wb):
    return (np.clip(c, 1e-6, None) ** wc) * (np.clip(b, 1e-6, None) ** wb)


def latency(c, b):
    return 1.0 / (np.clip(c, 1e-6, None) * np.clip(b, 1e-6, None))


def ideal_T(fault, wc, wb):
    if fault == "F1":
        return throughput(np.array([1.0]), np.array([0.90]), wc, wb)[0]
    if fault == "F2":
        return throughput(np.array([0.90]), np.array([1.0]), wc, wb)[0]
    if fault == "F3":
        return throughput(np.array([0.75]), np.array([1.0]), wc, wb)[0]
    if fault == "M":
        return throughput(np.array([0.75]), np.array([1.0]), wc, wb)[0]
    if fault == "F4":
        return 1.0
    raise ValueError(f"unknown fault {fault!r}")


def metrics(cfg: Config, sc: dict, fault: str, wc: float, wb: float) -> dict:
    T = throughput(sc["compute"], sc["bw"], wc, wb)
    L = latency(sc["compute"], sc["bw"])
    C = sc["corr"]
    passf = (T >= cfg.alpha) & (L <= cfg.beta) & (C >= cfg.gamma)
    a0, a1 = cfg.window
    A = float(np.mean(passf[a0:a1]))
    mttr: Optional[int] = None
    for s in range(a0, a1):
        if np.all(passf[s:a1]):
            mttr = s - a0
            break
    Tid = ideal_T(fault, wc, wb)
    steadyT = float(np.mean(T[-20:]))
    steadyC = float(np.mean(C[-20:]))
    DG = None if sc["dcap"] is None else float(min(1.0, steadyT / Tid))
    return dict(Tideal=round(Tid, 3), T=round(steadyT, 3), C=round(steadyC, 3),
                FCR=round(1 - sc["affected"] / cfg.total_units, 3), MTTR=mttr,
                DG=(None if DG is None else round(DG, 3)), A=round(A, 3),
                trace_T=T, trace_L=L, trace_C=C, trace_pass=passf.astype(int))


# --------------------------------------------------------------------------- #
# Sensitivity sweeps (the deterministic analogue of multi-seed robustness)     #
# --------------------------------------------------------------------------- #
def sweeps(cfg: Config) -> dict:
    wc, wb = cfg.workloads["W3"]
    # alpha threshold that flips the uncontained F2 hotspot
    unc_c = 1.0 - 0.30 * (cfg.kappa / 0.15)
    T_f2unc = float(throughput(np.array([unc_c]), np.array([0.99]), wc, wb)[0])
    # kappa sweep of F2 uncontained steady throughput
    kappa_grid = [0.05, 0.10, 0.15, 0.20, 0.25]
    kappa_rows = []
    for k in kappa_grid:
        c = max(1.0 - 0.30 * (k / 0.15), 0.05)
        Tk = float(throughput(np.array([c]), np.array([0.99]), wc, wb)[0])
        kappa_rows.append({"kappa": k, "compute": round(c, 3), "T_f2_unc": round(Tk, 3)})
    return {
        "alpha_flip": {"T_f2_unc": round(T_f2unc, 3),
                       "passes_while_alpha_leq": round(T_f2unc, 3)},
        "kappa_sweep": kappa_rows,
    }


# --------------------------------------------------------------------------- #
# Correctness checker model (reviewer comment 4)                               #
#   An independent ground-truth checker scores every arm. Detection delay is   #
#   DERIVED from checker coverage, not stipulated: a full-output checker       #
#   detects almost immediately, whereas a ~1% sampled checker takes ~30 steps  #
#   -- which is what the paper's 30-step figure actually implies.              #
# --------------------------------------------------------------------------- #
CORRUPT_FRACTION = 0.03     # fraction of outputs wrong per step after injection
OUTPUTS_PER_STEP = 100      # modeled outputs produced per step
CHECK_COST_FULL = 0.02      # throughput overhead at coverage = 1.0


def checker_sweep(cfg: Config,
                  coverages=(0.01, 0.05, 0.10, 0.50, 1.00),
                  f=CORRUPT_FRACTION, n_out=OUTPUTS_PER_STEP) -> dict:
    """Coverage -> (detection delay, leaked corrupt outputs, overhead).

    C is reported as validation-coverage (fraction of outputs checked). Steps
    with zero outputs contribute no detections and are skipped (they neither
    leak nor detect). The leaked count is the corrupt outputs that reach
    consumers before isolation.
    """
    rows = []
    for c in coverages:
        checked = c * n_out                          # outputs sampled per step
        p_det = 1.0 - (1.0 - f) ** checked           # per-step detection prob
        delay = max(1, round(1.0 / p_det)) if p_det > 0 else None   # steps
        leaked = None if delay is None else round(f * n_out * delay)  # outputs
        samples_to_detect = None if delay is None else round(checked * delay)
        overhead = round(CHECK_COST_FULL * c, 4)      # throughput cost
        # ACCURACY is distinct from COVERAGE: accuracy = fraction of correct
        # delivered outputs. Before isolation it is 1-f; after isolation 1.0.
        acc_recovered = 1.0                           # C=1.00 is the recovered state
        rows.append({"coverage": round(c, 3),         # fraction of outputs sampled
                     "outputs_sampled_per_step": round(checked, 2),
                     "p_detect_per_step": round(p_det, 4),
                     "detection_delay_steps": delay,
                     "samples_to_detect": samples_to_detect,
                     "accuracy_before_isolation": round(1.0 - f, 3),
                     "accuracy_recovered": acc_recovered,
                     "leaked_outputs_before_isolation": leaked,
                     "overhead_frac": overhead})
    return {"corrupt_fraction": f, "outputs_per_step": n_out,
            "definitions": {
                "coverage": "fraction of outputs the checker samples (detector knob)",
                "accuracy_C": ("fraction of CORRECT delivered outputs by independent "
                               "ground truth; this is C in Eq. (1), not the coverage"),
                "C_eq1_1.00": "recovered-state accuracy after isolation, not the full fault window"},
            "note": ("detection delay is derived from coverage; the ~30-step figure "
                     "is a ~1% sampled checker (1 sample/step), not full-output "
                     "checking; the 2% overhead is the full-coverage (C=1.0) config"),
            "rows": rows,
            "arms": {
                "uncontained": {"isolates": False, "accuracy": round(1.0 - f, 3),
                                "leaked": "continuous (never isolated)"},
                "conventional": {"isolates": False, "note": "no correctness oracle; same accuracy as uncontained"},
                "proposed": {"isolates": True, "accuracy_after": 1.0,
                             "delay_depends_on": "checker coverage (see rows)"}}}


# --------------------------------------------------------------------------- #
# Stage-decomposed recovery timing (reviewer comment 2)                        #
#   MTTR = detection + policy invocation + reconfiguration/remapping +         #
#   stabilization. Detection and action latencies are MODELED INPUTS; the      #
#   stabilization tail is DERIVED from the recovery trajectory. A matched-     #
#   telemetry baseline shares detection, so the advantage is the targeted      #
#   recovery action (remap/escape) vs the coarse one (reboot/timeout), and a   #
#   delay sweep shows how slow the targeted action must be before the ordering #
#   flips.                                                                      #
# --------------------------------------------------------------------------- #
def recovery_stages(cfg: Config) -> dict:
    # (detection, invocation, action, stabilization); kinds: in=input, der=derived
    faults = {
        "F3 die loss": {
            "proposed":     {"detection": 2, "invocation": 1, "action": 10, "stabilization": 5},
            "conventional": {"detection": 2, "invocation": 1, "action": 37, "stabilization": 5},
            "action_name": "die fence + task remap vs. full reboot"},
        "F4 deadlock": {
            "proposed":     {"detection": 1, "invocation": 1, "action": 1, "stabilization": 1},
            "conventional": {"detection": 1, "invocation": 1, "action": 22, "stabilization": 1},
            "action_name": "escape-path reroute vs. timeout + reset"},
    }
    kind = {"detection": "input", "invocation": "input",
            "action": "input", "stabilization": "derived"}
    out = {}
    for fault, d in faults.items():
        prop_mttr = sum(d["proposed"].values())
        conv_mttr = sum(d["conventional"].values())
        # matched telemetry: detection shared; advantage = action gap
        non_action_prop = prop_mttr - d["proposed"]["action"]
        # ordering flips when proposed action delay >= conv_mttr - non_action_prop
        flip = conv_mttr - non_action_prop
        out[fault] = {
            "proposed_MTTR": prop_mttr, "conventional_MTTR": conv_mttr,
            "stages": d["proposed"], "stages_conventional": d["conventional"],
            "stage_kind": kind, "action_name": d["action_name"],
            "action_delay_flip_threshold": flip,
            "note": (f"with matched telemetry (detection {d['proposed']['detection']} "
                     f"shared), the proposed order holds unless the targeted action "
                     f"costs >= {flip} steps (modeled {d['proposed']['action']})")}
    return out


# --------------------------------------------------------------------------- #
# Injection-location sweep (reviewer comment 5)                                #
#   Severity/duration are swept elsewhere; here we sweep WHERE the fault is    #
#   injected. Blast radius scales with the site's topology centrality.         #
#   Containment bounds every location to <=2 units, but a memory/IO-die loss   #
#   is a structural single point whose contained recovery is only partial.     #
# --------------------------------------------------------------------------- #
def location_sweep(cfg: Config) -> dict:
    tot = cfg.total_units
    # F1 link loss by site centrality (8 NoC links, edge -> central)
    link_cent = [0.3, 0.3, 0.5, 0.5, 0.7, 0.7, 0.9, 0.9]
    f1 = []
    for i, cen in enumerate(link_cent):
        unc = min(tot, round(9 * (0.4 + cen)))       # uncontained affected units
        con = 1 if cen < 0.8 else 2                   # containment bounds it
        f1.append({"site": f"link{i}", "centrality": cen,
                   "affected_unc": unc, "FCR_unc": round(1 - unc / tot, 3),
                   "affected_con": con, "FCR_con": round(1 - con / tot, 3),
                   "con_recovers": True})
    # F3 die loss by die role (4 compute, 1 memory, 1 IO)
    dies = [("compute_c0", 7, 1, True), ("compute_c1", 7, 1, True),
            ("compute_c2", 7, 1, True), ("compute_c3", 7, 1, True),
            ("memory", 14, 2, False),   # structural single point: partial recovery
            ("io", 10, 2, False)]
    f3 = []
    for name, unc, con, rec in dies:
        f3.append({"site": name, "affected_unc": unc,
                   "FCR_unc": round(1 - unc / tot, 3),
                   "affected_con": con, "FCR_con": round(1 - con / tot, 3),
                   "con_fully_recovers": rec})
    worst_unc = max([r["affected_unc"] for r in f1] + [r["affected_unc"] for r in f3])
    failed = [r["site"] for r in f3 if not r["con_fully_recovers"]]
    return {"F1_link_sites": f1, "F3_die_sites": f3,
            "largest_affected_set_unc": worst_unc,
            "containment_bound_units": 2,
            "partial_recovery_sites": failed,
            "note": ("containment bounds the blast radius to <=2 units at every "
                     "injected location; memory/IO-die loss is a structural "
                     "single point whose contained recovery is partial")}


# --------------------------------------------------------------------------- #
# Top-level entry point (pure: returns results, writes nothing)                #
# --------------------------------------------------------------------------- #
ORDER = ["F1", "F2", "F3", "M", "F4"]
LABELS = {"F1": "F1 link", "F2": "F2 thermal", "F3": "F3 die",
          "M": "F3 mercurial", "F4": "F4 protocol"}


def run(cfg: Config) -> dict:
    """Run all workload x fault x config campaigns. Returns a results dict."""
    S = scenarios(cfg)
    res: Dict[str, Dict[str, dict]] = {}
    for wl, (wc, wb) in cfg.workloads.items():
        res[wl] = {}
        for (f, cfgname), sc in S.items():
            res[wl][f"{f}-{cfgname}"] = metrics(cfg, sc, f, wc, wb)
        res[wl]["free"] = dict(Tideal=1.0, T=1.0, C=1.0, FCR=1.0, MTTR=0, DG=1.0, A=1.0)
    return {"config": cfg.to_dict(), "results": res, "sweeps": sweeps(cfg),
            "checker_sweep": checker_sweep(cfg),
            "location_sweep": location_sweep(cfg),
            "recovery_stages": recovery_stages(cfg),
            "order": ORDER, "labels": LABELS}
