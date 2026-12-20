#!/usr/bin/env python3
"""
Regenerate the IEEE figures for a given run directory.

Figures are rebuilt deterministically from the run's resolved config, so a
figure is always consistent with the numbers in that run's summary.csv.

    python src/make_figures.py --run runs/<dir>            # -> <dir>/figures/
    python src/make_figures.py --run runs/<dir> --outdir figures
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np                              # noqa: E402
import matplotlib                               # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                 # noqa: E402

from simulator import Config, run               # noqa: E402

# Okabe-Ito colourblind-safe palette
BLUE, VERM, GREY = "#0072B2", "#D55E00", "#555555"
plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.linewidth": 0.6,
                     "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 6.5,
                     "axes.grid": True, "grid.linewidth": 0.4, "grid.alpha": 0.4})


def fig_trace(cfg: Config, res: dict, out: Path) -> None:
    """Fig. 3 - F3 die-loss throughput trace (uncontained / conventional / proposed)."""
    t = np.arange(cfg.steps)
    Tu = res["W3"]["F3-unc"]["trace_T"]
    Tb = res["W3"]["F3-base"]["trace_T"]
    Tc = res["W3"]["F3-con"]["trace_T"]
    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    ax.axvspan(cfg.inj, cfg.steps, color="0.92", lw=0, zorder=0, label="injection window")
    ax.axhline(cfg.alpha, ls=":", color="0.35", lw=0.9)
    ax.text(cfg.steps - 2, cfg.alpha + 0.015, rf"$\alpha={cfg.alpha:.2f}$",
            ha="right", va="bottom", fontsize=6.5, color="0.3")
    ax.plot(t, Tc, color=BLUE, ls="-", lw=1.6, label="Proposed (P3)")
    ax.plot(t, Tb, color=GREY, ls="-.", lw=1.4, label="Conventional (reboot)")
    ax.plot(t, Tu, color=VERM, ls="--", lw=1.6, label="Uncontained")
    ax.set_xlabel("Simulation step")
    ax.set_ylabel("Throughput (norm.)")
    ax.set_ylim(0, 1.08)
    ax.set_xlim(0, cfg.steps)
    ax.legend(loc="lower right", frameon=False, handlelength=1.9)
    fig.tight_layout(pad=0.3)
    fig.savefig(out / "fig3.pdf")
    fig.savefig(out / "fig3.png", dpi=300)
    plt.close(fig)


def fig_dg(cfg: Config, res: dict, out: Path) -> None:
    """Fig. 4 - degradation gracefulness across F1-F4 (contained vs uncontained)."""
    labels = ["F1\nlink", "F2\nthermal", "F3\ndie", "F4\nprotocol"]
    con = [res["W3"][f"{k}-con"]["DG"] for k in ("F1", "F2", "F3", "F4")]
    unc = [res["W3"][f"{k}-unc"]["DG"] for k in ("F1", "F2", "F3", "F4")]
    x = np.arange(len(labels))
    w = 0.38
    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    b1 = ax.bar(x - w / 2, con, w, color=BLUE, edgecolor="0.2", lw=0.5, label="Contained")
    b2 = ax.bar(x + w / 2, unc, w, color=VERM, edgecolor="0.2", lw=0.5, hatch="///", label="Uncontained")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Degradation gracefulness")
    ax.set_ylim(0, 1.15)
    ax.axhline(1.0, ls=":", color="0.4", lw=0.8)
    for b in list(b1) + list(b2):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.02,
                f"{b.get_height():.2f}", ha="center", va="bottom", fontsize=6)
    ax.legend(loc="lower left", frameon=False, ncol=2, handlelength=1.4)
    fig.tight_layout(pad=0.3)
    fig.savefig(out / "fig4.pdf")
    fig.savefig(out / "fig4.png", dpi=300)
    plt.close(fig)


def main() -> int:
    ap = argparse.ArgumentParser(description="Regenerate IEEE figures from a run directory.")
    ap.add_argument("--run", required=True, help="path to a runs/<dir> directory")
    ap.add_argument("--outdir", default=None, help="output dir (default: <run>/figures)")
    args = ap.parse_args()

    run_dir = Path(args.run)
    cfg_dict = json.loads((run_dir / "config.resolved.json").read_text(encoding="utf-8"))
    cfg = Config.from_dict(cfg_dict)
    res = run(cfg)["results"]                    # deterministic -> matches this run exactly

    out = Path(args.outdir) if args.outdir else run_dir / "figures"
    out.mkdir(parents=True, exist_ok=True)
    fig_trace(cfg, res, out)
    fig_dg(cfg, res, out)
    print(f"[make_figures] wrote fig3.(pdf|png), fig4.(pdf|png) to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
