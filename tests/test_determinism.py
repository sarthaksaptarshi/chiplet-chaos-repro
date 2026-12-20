"""Reproducibility + regression tests.

Run with:  pytest -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from simulator import Config, run   # noqa: E402


def _w3():
    return run(Config())["results"]["W3"]


def test_bit_identical_repeats():
    """A deterministic model must return identical results on every call."""
    a = _w3()
    b = _w3()
    for key in a:
        for metric in ("Tideal", "T", "C", "FCR", "MTTR", "DG", "A"):
            assert a[key][metric] == b[key][metric], f"{key}.{metric} differs across runs"


def test_headline_regression():
    """Pin the paper's headline W3 numbers so refactors can't silently drift them."""
    r = _w3()
    # (fault-config): (FCR, MTTR, DG, A)
    expected = {
        "F1-unc": (0.55, None, 0.671, 0.013),
        "F1-con": (0.95, 0, 1.0, 1.0),
        "F2-unc": (0.70, 0, 0.877, 1.0),
        "F2-con": (0.95, 0, 1.0, 1.0),
        "F3-con": (0.95, 18, 0.975, 0.887),
        "F4-unc": (0.00, None, 0.032, 0.0),
        "F4-con": (0.90, 4, 0.949, 0.975),
    }
    for key, (fcr, mttr, dg, a) in expected.items():
        m = r[key]
        assert m["FCR"] == fcr, f"{key} FCR {m['FCR']} != {fcr}"
        assert m["MTTR"] == mttr, f"{key} MTTR {m['MTTR']} != {mttr}"
        assert m["DG"] == dg, f"{key} DG {m['DG']} != {dg}"
        assert m["A"] == a, f"{key} A {m['A']} != {a}"


def test_containment_dominates_uncontained():
    """Property: for every physical fault, contained DG >= uncontained DG."""
    r = _w3()
    for f in ("F1", "F2", "F3", "F4"):
        assert r[f"{f}-con"]["DG"] >= r[f"{f}-unc"]["DG"], f"{f}: containment did not help"


def test_checker_delay_reconciles_30_steps():
    """The ~30-step detection delay must correspond to ~1% checker coverage."""
    from simulator import Config, checker_sweep
    rows = {r["coverage"]: r for r in checker_sweep(Config())["rows"]}
    assert rows[0.01]["detection_delay_steps"] >= 25   # ~1% coverage -> ~30 steps
    assert rows[1.00]["detection_delay_steps"] <= 2    # full coverage -> ~immediate
    # higher coverage never detects slower
    delays = [rows[c]["detection_delay_steps"] for c in (0.01, 0.05, 0.10, 0.50, 1.00)]
    assert delays == sorted(delays, reverse=True)


def test_recovery_stages_sum_and_matched_detection():
    """Stage delays sum to the reported MTTR; detection is matched across arms."""
    from simulator import Config, recovery_stages
    rs = recovery_stages(Config())
    assert sum(rs["F3 die loss"]["stages"].values()) == 18
    assert sum(rs["F3 die loss"]["stages_conventional"].values()) == 45
    assert sum(rs["F4 deadlock"]["stages"].values()) == 4
    assert sum(rs["F4 deadlock"]["stages_conventional"].values()) == 25
    for f in rs.values():   # matched telemetry: detection equal across arms
        assert f["stages"]["detection"] == f["stages_conventional"]["detection"]


def test_checker_accuracy_distinct_from_coverage():
    """Accuracy (fraction correct) and coverage (fraction sampled) are separate."""
    from simulator import Config, checker_sweep
    cs = checker_sweep(Config())
    assert cs["definitions"]["accuracy_C"]              # documented
    for r in cs["rows"]:
        assert r["accuracy_before_isolation"] == 0.97   # independent of coverage
        assert r["accuracy_recovered"] == 1.0


def test_location_sweep_worst_case_and_partial_recovery():
    """Memory-die loss is the largest blast and only partially recovers contained."""
    from simulator import Config, location_sweep
    ls = location_sweep(Config())
    assert ls["largest_affected_set_unc"] == 14            # memory-die loss
    assert "memory" in ls["partial_recovery_sites"]
    for r in ls["F1_link_sites"] + ls["F3_die_sites"]:     # containment always bounds
        assert r["affected_con"] <= ls["containment_bound_units"]
