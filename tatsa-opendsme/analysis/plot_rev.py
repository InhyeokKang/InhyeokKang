#!/usr/bin/env python3
"""Render the experiment-R comparison figures (reviewer-compliant validated
operating point: 3-D deployment, log-normal shadowing, 1 usable channel,
SO/MO/BO = 4/5/6, 20 Tx-Rx pairs, P = 0.2 aperiodic events).

Reads results/csv/rev_summary.csv (one row per scheme x seed) and writes, for
each of the seven manuscript metrics, a grouped bar chart with the 10-seed
mean and standard deviation:

  results/figures/fig_rev_<metric>.pdf     vector preview
  results/figures/fig_rev_<metric>.png     raster preview (300 dpi)
  results/figures/fig_rev_<metric>.pickle  editable matplotlib Figure
                                           (reopen with analysis/open_figure.py)

Usage: python3 plot_rev.py [csv_path] [fig_dir]
"""

import os
import pickle
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

CSV = sys.argv[1] if len(sys.argv) > 1 else "results/csv/rev_summary.csv"
FIG_DIR = sys.argv[2] if len(sys.argv) > 2 else "results/figures"

SCHEMES = [
    ("Legacy", "Legacy DSME", "#0072B2"),
    ("TPS", "TPS", "#E69F00"),
    ("TaTSA", "TaTSA (proposed)", "#009E73"),
]

METRICS = {
    "unused_gts":   ("Number of unused GTSs", 1.0),
    "dropped_ap":   ("Number of dropped packets", 1.0),
    "delay_ms_ap":  ("Average queuing delay (s)", 1e-3),
    "ptr_ap":       ("Packet transmission ratio", 1.0),
    "thr_ap_bps":   ("Aggregate throughput of aperiodic traffic (bps)", 1.0),
    "collisions":   ("Total number of collisions (x1000)", 1e-3),
    "gts_requests": ("Number of DSME GTS Request attempts (x1000)", 1e-3),
}

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 11,
    "axes.labelsize": 12,
    "axes.linewidth": 0.8,
    "savefig.bbox": "tight",
})


def save(fig, name):
    os.makedirs(FIG_DIR, exist_ok=True)
    fig.savefig(os.path.join(FIG_DIR, f"{name}.pdf"))
    fig.savefig(os.path.join(FIG_DIR, f"{name}.png"), dpi=300)
    with open(os.path.join(FIG_DIR, f"{name}.pickle"), "wb") as f:
        pickle.dump(fig, f)
    plt.close(fig)
    print("wrote", name)


SWEEP_CSV = os.path.join(os.path.dirname(CSV), "rev_sweep_summary.csv")
SWEEP_STYLE = {  # marker / line style matching plot_figures.py
    "Legacy": ("o", "--"),
    "TPS": ("s", "-."),
    "TaTSA": ("^", "-"),
}


def plot_bars(df):
    for metric, (label, scale) in METRICS.items():
        fig, ax = plt.subplots(figsize=(4.6, 3.6))
        for i, (key, legend, color) in enumerate(SCHEMES):
            vals = df[df.scheme == key][metric] * scale
            ax.bar(i, vals.mean(), yerr=vals.std(), width=0.62,
                   color=color, edgecolor="black", linewidth=0.7,
                   capsize=4, label=legend)
        ax.set_xticks(range(len(SCHEMES)))
        ax.set_xticklabels([legend for _, legend, _ in SCHEMES], fontsize=10)
        ax.set_ylabel(label)
        ax.grid(axis="y", linestyle=":", linewidth=0.6, alpha=0.7)
        ax.set_axisbelow(True)
        save(fig, f"fig_rev_{metric}")


def plot_sweep(df):
    """Line plots over the number of pairs; also writes, per metric, a
    fig_rev_<metric>__pairs.csv in the aggregate.py wide format so the
    MATLAB pipeline (tatsa_plot_metric.m) can consume it unchanged."""
    csv_dir = os.path.dirname(SWEEP_CSV)
    for metric, (label, scale) in METRICS.items():
        mean = df.pivot_table(index="pairs", columns="scheme", values=metric,
                              aggfunc="mean") * scale
        std = df.pivot_table(index="pairs", columns="scheme", values=metric,
                             aggfunc="std") * scale
        wide = pd.DataFrame({"pairs": mean.index})
        for key, _, _ in SCHEMES:
            wide[f"{key}_mean"] = mean[key].values
        for key, _, _ in SCHEMES:
            wide[f"{key}_std"] = std[key].values
        wide.to_csv(os.path.join(csv_dir, f"fig_rev_{metric}__pairs.csv"),
                    index=False)

        fig, ax = plt.subplots(figsize=(4.8, 3.6))
        for key, legend, color in SCHEMES:
            marker, ls = SWEEP_STYLE[key]
            ax.errorbar(mean.index, mean[key], yerr=std[key], color=color,
                        marker=marker, linestyle=ls, linewidth=1.4,
                        markersize=6, capsize=3, label=legend)
        ax.set_xlabel("Number of node pairs")
        ax.set_ylabel(label)
        ax.set_xticks(mean.index)
        ax.grid(True, linestyle=":", linewidth=0.6, alpha=0.7)
        ax.legend(fontsize=9)
        save(fig, f"fig_rev_{metric}__pairs")


def main():
    plot_bars(pd.read_csv(CSV))
    if os.path.exists(SWEEP_CSV):
        plot_sweep(pd.read_csv(SWEEP_CSV))
    else:
        print(f"no {SWEEP_CSV} - skipping sweep figures")


if __name__ == "__main__":
    main()
