# Supplementary Material

Companion to "Chaos Engineering and Fault Injection for System-Level
Reliability of Heterogeneous and Chiplet-Based Architectures" (IEEE EIT 2027).
Every table below is regenerated from source by `make repro`; see the
row→run mapping (§S6). All figures are derived from the deterministic
simulator — no external or proprietary data is used.

Regenerate everything:

```bash
python src/run_experiment.py --config configs/default.yaml   # -> runs/<dir>/
python src/aggregate.py table --runs runs --workload W3       # headline table
python src/make_figures.py --run runs/<dir>                   # Fig. 3, Fig. 4
# checker_sweep and location_sweep are in runs/<dir>/results.json
```

## S1. Baseline and ablation (W3) — Comment 2

Conventional baseline (static spare / fixed DVFS / reboot-failover /
timeout-reset) and the two ablations (containment-only, policy-only) for the
two hardest faults. The ablation localizes the gain.

| Fault | Config | Tf/T0 | FCR | MTTR* | DG | A |
|-------|--------|------:|----:|------:|---:|--:|
| F3 die loss | Uncontained | 0.47 | 0.65 | — | 0.55 | 0.00 |
| F3 die loss | Conventional (reboot) | 0.84 | 0.90 | 45 | 0.97 | 0.72 |
| F3 die loss | Containment-only | 0.84 | 0.95 | 9 | 0.97 | 0.94 |
| F3 die loss | Policy-only | 0.47 | 0.65 | — | 0.55 | 0.00 |
| F3 die loss | **Proposed (P3)** | 0.84 | 0.95 | 18 | 0.97 | 0.89 |
| F4 deadlock | Uncontained | 0.03 | 0.00 | — | 0.03 | 0.00 |
| F4 deadlock | Conventional (timeout) | 0.95 | 0.75 | 25 | 0.95 | 0.84 |
| F4 deadlock | Containment-only | 0.71 | 0.50 | — | 0.71 | 0.00 |
| F4 deadlock | Policy-only | 0.95 | 0.00 | 4 | 0.95 | 0.97 |
| F4 deadlock | **Proposed (P4)** | 0.95 | 0.90 | 4 | 0.95 | 0.97 |

\*MTTR in simulator time units. Reading: for **die loss**, *containment* alone
recovers (0.84) while *policy* alone does not (0.47) — containment is the
operative mechanism. For **deadlock**, the *escape policy* alone recovers
(0.95, MTTR 4) while *containment* alone loses half the NoC (0.71) and never
recovers; the proposed config combines both, keeping FCR at 0.90.

## S2. Correctness checker: coverage vs. detection — Comment 4

An independent ground-truth checker scores every arm. **C is reported as
validation-coverage** (fraction of outputs checked). Detection delay is
**derived from coverage, not stipulated**. Model: 3% of outputs corrupt per
step after injection, 100 outputs/step; per-step detection probability
1−(1−0.03)^(C·100); checker overhead scales linearly to 2% at full coverage.

| Checker coverage C | P(detect)/step | Detection delay (steps) | Leaked corrupt outputs before isolation | Overhead |
|-------------------:|---------------:|------------------------:|----------------------------------------:|---------:|
| 0.01 | 0.030 | 33 | 99 | 0.02% |
| 0.05 | 0.141 | 7 | 21 | 0.1% |
| 0.10 | 0.263 | 4 | 12 | 0.2% |
| 0.50 | 0.782 | 1 | 3 | 1.0% |
| 1.00 | 0.952 | 1 | 3 | 2.0% |

**This reconciles the paper's 30-step figure:** a 30-step delay corresponds to
a **~1% sampled checker**, *not* a validator that checks every output (which
detects in ~1 step). Steps with zero outputs neither leak nor detect and are
skipped. Uncontained and conventional arms never isolate (continuous leakage);
the proposed arm isolates after the coverage-dependent delay. The
coverage→delay→leakage→overhead trade-off is the practical detection-cost
knob the reviewer asked for.

## S3. Injection-location sweep — Comment 5

Severity and duration are swept in §S4/§V-D of the paper; here the **location**
is swept. Blast radius scales with the injected site's topology centrality.

**F3 die loss by die role** (4 compute, 1 memory, 1 I/O; 20-unit inventory):

| Injected die | Affected (unc) | FCR (unc) | Affected (con) | FCR (con) | Contained full recovery |
|--------------|---------------:|----------:|---------------:|----------:|:-----------------------:|
| any compute (c0–c3) | 7 | 0.65 | 1 | 0.95 | yes |
| **memory** | **14** | **0.30** | 2 | 0.90 | **partial** |
| I/O | 10 | 0.50 | 2 | 0.90 | partial |

**F1 link loss by site** (8 NoC links): uncontained affected units range 5
(edge links) to 10 (central links); containment bounds every site to ≤2 units
and recovers fully.

**Findings:** the **largest uncontained blast is the memory-die loss (14/20
units)**. Containment bounds the affected set to ≤2 units at *every* injected
location, but a memory- or I/O-die loss is a **structural single point** whose
contained recovery is only *partial* (service-criteria fraction < 1) — the
failed-recovery cases the reviewer asked us to report. The thermal-coupling
value κ=0.15 (neighbour share of own power) is within published 2.5D/3D ranges.

## S4. Public-data calibration anchor — Comment 2

The simulator's time unit is abstract; this anchors it to published
measurements (order-of-magnitude only, no wall-clock fidelity claimed).

| Quantity | Public anchor | Source |
|----------|---------------|--------|
| D2D link latency (Tx+Rx) | < 2 ns (vs. ~20 ns PCIe) | UCIe specification |
| NoC routing reconfiguration | ~10³–10⁴ cycles (8×8 mesh) | BLINC, DATE 2014 |
| HW/SW NoC reconfiguration | 2–5×10⁴ cycles at ~4.5% impact | Cardio, IEEE TCAD 2014 |

Mapping: one simulator step ≈ one reconfiguration epoch (~10³–10⁴ cycles). The
proposed recovery of 4–18 steps (F4, F3) is therefore ~10⁴–10⁵ cycles — the
same order as published hardware/software reconfiguration, so the *relative*
recovery-speed advantage is credible even though absolute times are not
calibrated. **All recovery delays and transitions in the model are stipulated
inputs or derived values; none emerge from a traffic simulation.**

Citations:
- D. Lee, R. Parikh, V. Bertacco, "Brisk and limited-impact NoC routing
  reconfiguration," DATE 2014, pp. 1–6, doi:10.7873/DATE.2014.319.
- A. Pellegrini, V. Bertacco, "Cardio: CMP adaptation for reliability through
  dynamic introspective operation," IEEE TCAD 33(8):1269–1273, 2014,
  doi:10.1109/TCAD.2014.2316092.

## S5. Workload sensitivity (W1/W2/W3)

Full per-workload results are in `runs/<dir>/summary.csv` (all three workloads
are emitted by default). Ordering holds with shifted magnitudes: W2
(bandwidth-bound) suffers most uncontained as faults hit memory links; W1
(compute-bound) tolerates link/protocol faults better but die loss stays
costly. The α-threshold flip (uncontained F2 passes while α≤0.83) and the κ
sweep are in `results.json → sweeps`.

## S6. Row→run mapping — Comment 6

Each main-paper Table III row and Fig. 3 curve, and the exact artifact that
produces it:

| Paper element | Config key | Output file |
|---------------|-----------|-------------|
| Table III, F1/F2/F3/F4 rows | `<fault>-unc`, `<fault>-con` | `runs/<dir>/summary.csv` (workload W3) |
| Table III, mercurial rows | `M-unc`, `M-con` | `runs/<dir>/summary.csv` |
| Fig. 3 — Uncontained | `F3-unc` trace_T | `runs/<dir>/traces_W3.csv` |
| Fig. 3 — Conventional | `F3-base` trace_T | `runs/<dir>/traces_W3.csv` |
| Fig. 3 — Proposed | `F3-con` trace_T | `runs/<dir>/traces_W3.csv` |
| Fig. 4 — DG bars | `<fault>-con/-unc` DG | `runs/<dir>/results.json` |
| §S1 ablation | `F3/F4 -base/-cont_only/-pol_only` | `runs/<dir>/summary.csv` |
| §S2 checker | `checker_sweep` | `runs/<dir>/results.json` |
| §S3 location | `location_sweep` | `runs/<dir>/results.json` |
| §S4 sweeps (α, κ) | `sweeps` | `runs/<dir>/results.json` |

A clean checkout reproduces all of the above: `make repro` (run → figures →
checksum → determinism gate → tables). Headline numbers are pinned by
`pytest`.

---

# Revised-manuscript review (round 2) — additional evidence

## S7. Stage-decomposed recovery timing — Comment 2

Recovery MTTR = detection + policy invocation + reconfiguration/remapping +
stabilization. Detection, invocation and the action latency are **modeled
inputs**; the stabilization tail is **derived** from the recovery trajectory.
The conventional baseline is given the **same telemetry** (so detection is
matched), which isolates the advantage to the *targeted* recovery action.

| Fault | Arm | Detection (in) | Invocation (in) | Action (in) | Stabilization (der) | MTTR |
|-------|-----|---------------:|----------------:|------------:|--------------------:|-----:|
| F3 die loss | Proposed | 2 | 1 | 10 (fence+remap) | 5 | **18** |
| F3 die loss | Conventional | 2 | 1 | 37 (full reboot) | 5 | **45** |
| F4 deadlock | Proposed | 1 | 1 | 1 (escape reroute) | 1 | **4** |
| F4 deadlock | Conventional | 1 | 1 | 22 (timeout+reset) | 1 | **25** |

**Where the ordering flips (stage-delay sweep):** with detection matched, the
proposed order holds unless the *targeted action itself* is as slow as the
coarse one — F3 reverses only if fence+remap ≥ **37** steps (modeled 10); F4
reverses only if escape reroute ≥ **22** steps (modeled 1). The advantage is
therefore attributable to *targeted vs. coarse recovery*, not to a detection
head-start. (The detection latency is a modeled input shared by both arms, so
it cannot explain the gap.)

## S8. Correctness: accuracy vs. coverage — Comment 4

Two distinct quantities: **coverage** = fraction of outputs the checker samples
(detector knob); **accuracy** = fraction of *correct delivered outputs* by
independent ground truth — this is C in Eq. (1), scored identically for every
arm. 3% of outputs are corrupt per step after injection; 100 outputs/step.

| Coverage | Sampled/step | Samples to detect | Detection delay | Accuracy before isolation | Accuracy recovered | Leaked outputs | Overhead |
|---------:|-------------:|------------------:|----------------:|--------------------------:|-------------------:|---------------:|---------:|
| 0.01 | 1 | 33 | 33 | 0.97 | 1.00 | 99 | 0.02% |
| 0.05 | 5 | 35 | 7 | 0.97 | 1.00 | 21 | 0.1% |
| 0.10 | 10 | 40 | 4 | 0.97 | 1.00 | 12 | 0.2% |
| 0.50 | 50 | 50 | 1 | 0.97 | 1.00 | 3 | 1.0% |
| 1.00 | 100 | 100 | 1 | 0.97 | 1.00 | 3 | 2.0% |

- **C = 1.00 in Table III is the recovered-state accuracy** (after isolation),
  not the full-window value. For the 1%-coverage checker the full-window
  accuracy is (0.97·33 + 1.00·127)/160 = **0.994**.
- The **2% throughput cost** is the full-coverage (coverage = 1.0) configuration;
  the 30-step/1% configuration costs 0.02%.
- Uncontained and conventional arms never isolate (accuracy stays 0.97);
  only the proposed arm restores 1.00 after the coverage-dependent delay.

## S9. Diagnostic walkthrough, both workflows (F4) — Comment 6

Bandwidth health is an **independent per-link telemetry signal** (the taps in
Fig. 1). It also enters the throughput T and latency proxy of Eq. (1), but
diagnosis uses the per-link signal directly to localize the fault; the
hypothesis failure triggers the policy.

| Phase | Proposed workflow | Conventional |
|-------|-------------------|--------------|
| Observe | per-step hypothesis on T, Lat, C; per-link bandwidth-health taps | aggregate throughput monitor |
| Diagnose | hypothesis fails on the bandwidth term; per-link health localizes the deadlocked router pair | global stall, undiagnosed |
| Decide | invoke escape-path policy (P4) at the fenced region | timeout → full reset |
| Outcome | MTTR 4, FCR 0.90, blast ≤ 2 units | MTTR 25, FCR 0.75 |

**Table I capability mapping:** NoC fault tolerance [10] — containment/
rerouting (Blast partial), no service hypothesis, no cross-layer observability.
HW fault injection [7,9] — injection/observation (Obs partial), no containment,
no hypothesis. SW chaos engineering [1,2] — hypothesis + blast-radius, no
hardware/integration semantics. This work — all three at integration boundaries.

## S10. Protocol and metric definitions — Comment 5

- **Window:** steps [40, 200) — the 160 steps after injection at step 40;
  horizon 200.
- **MTTR-analog:** measured from **fault onset (step 40)** as the first step
  offset from which the pass predicate holds continuously to the horizon; "—"
  if never, 0 if never violated.
- **Verdict vs. A vs. MTTR (three distinct quantities):** the experiment
  *verdict* is pass iff the hypothesis holds at steady state; *A* (service-
  criteria fraction) is the fraction of window steps that pass; *MTTR* is the
  time to sustained recovery.
- **Per-unit affected criterion:** a unit (die/link/rail) is "affected" if its
  health signal is below nominal at steady state; FCR = 1 − affected/20,
  reported at **steady state** (last 20 steps). The transient (peak) affected
  set during the cascade can be larger; the sweep reports the steady set.
- **No-output steps:** contribute no samples to the checker and are excluded
  from the accuracy denominator; they are not counted as passing steps for A.
- **Location-sweep protocol:** sites — F1: 8 links by centrality; F3: 6 dies by
  role. Magnitudes — the class's modeled capacity loss (F1 lane 0.10, F3 die
  0.25). Durations — permanent (held to horizon).
- **Memory-die case:** uncontained affected 14/20 (FCR 0.30), residual
  throughput ≈ 0.30; contained affected 2/20 (FCR 0.90) but residual throughput
  is only partial — memory is a structural single point, so the service-criteria
  fraction stays < 1 even contained.

## S11. Calibration-anchor scope — Comment 3

BLINC [16] (Lee, Parikh, Bertacco, DATE 2014) measures **routing
reconfiguration** latency — localized route recomputation — **not** end-to-end
service recovery. In the stage model (§S7) it anchors **only the
reconfiguration stage** (~10³–10⁴ cycles); the detection, fence+remap, and
stabilization stages are modeled inputs or derived, not anchored by [16]. F3
service recovery additionally requires die fencing, task remapping, and
stabilization, which BLINC does not cover. The model therefore claims a
*relative* ordering under the stated per-stage assumptions, not a calibrated
wall-clock recovery. **Independent end-to-end validation of one case (preferably
F4) in a cycle-level NoC model or RTL emulation, with explicit recovery stages,
remains the key open item** — it needs tooling outside this package.
