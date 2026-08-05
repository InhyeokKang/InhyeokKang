#!/usr/bin/env python3
"""Render the manuscript figures from the aggregated CSVs.

For every figure this script writes, next to the rendered previews, a fully
editable artifact:

  results/figures/<name>.pdf      vector preview (for the manuscript draft)
  results/figures/<name>.png      raster preview (300 dpi)
  results/figures/<name>.pickle   pickled matplotlib Figure - reopen with
                                  analysis/open_figure.py and edit interactively

The authoritative, MATLAB-editable versions are produced by the scripts in
analysis/matlab/ (they read the same CSVs and save native .fig files).

Usage: python3 plot_figures.py [csv_dir] [fig_dir]
"""

import os
import pickle
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

CSV_DIR = sys.argv[1] if len(sys.argv) > 1 else "results/csv"
FIG_DIR = sys.argv[2] if len(sys.argv) > 2 else "results/figures"

# fixed scheme identity: color + marker + line style (CVD-safe Okabe-Ito subset,
# validated; markers/line styles provide the secondary encoding)
SCHEMES = [
    ("Legacy", "Legacy DSME", "#0072B2", "o", "--"),
    ("TPS",    "TPS",         "#E69F00", "s", "-."),
    ("TaTSA",  "TaTSA (proposed)", "#009E73", "^", "-"),
]

METRIC_LABELS = {
    "unused_gts":        "Number of unused GTSs",
    "dropped":           "Number of dropped packets",
    "delay_ms":          "Average queuing delay (ms)",
    "ptr":               "Packet transmission ratio",
    "ap_throughput_bps": "Aggregate throughput of aperiodic traffic (bps)",
    "collisions":        "Total number of collisions",
    "gts_requests":      "Number of DSME GTS Request attempts",
}

X_LABELS = {
    "nodes": "Number of node pairs",
    "load":  "Mean inter-burst time of aperiodic traffic (s)",
}

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 11,
    "axes.labelsize": 12,
    "axes.linewidth": 0.8,
    "legend.frameon": True,
    "legend.framealpha": 1.0,
    "legend.edgecolor": "0.7",
    "grid.color": "0.85",
    "grid.linewidth": 0.6,
    "savefig.bbox": "tight",
})


def plot_metric(metric, sweep):
    path = os.path.join(CSV_DIR, f"fig_{metric}__{sweep}.csv")
    if not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    xcol = df.columns[0]

    fig, ax = plt.subplots(figsize=(4.8, 3.6))
    for key, label, color, marker, ls in SCHEMES:
        if f"{key}_mean" not in df.columns:
            continue
        ax.errorbar(df[xcol], df[f"{key}_mean"], yerr=df.get(f"{key}_std"),
                    label=label, color=color, marker=marker, linestyle=ls,
                    linewidth=1.6, markersize=6, capsize=3,
                    markerfacecolor="white", markeredgewidth=1.4)

    ax.set_xlabel(X_LABELS[sweep])
    ax.set_ylabel(METRIC_LABELS[metric])
    ax.grid(True, axis="y")
    ax.set_xticks(df[xcol])
    if metric == "ptr":
        ax.set_ylim(top=1.02)
    ax.legend()

    name = f"fig_{metric}__{sweep}"
    save(fig, name)
    return name


def save(fig, name):
    os.makedirs(FIG_DIR, exist_ok=True)
    fig.savefig(os.path.join(FIG_DIR, f"{name}.pdf"))
    fig.savefig(os.path.join(FIG_DIR, f"{name}.png"), dpi=300)
    with open(os.path.join(FIG_DIR, f"{name}.pickle"), "wb") as f:
        pickle.dump(fig, f)
    plt.close(fig)
    print("wrote", name)


def plot_convergence(csv_name="convergence_vectors.csv", prefix="fig_conv"):
    """Q-learning convergence figures from the exported vector CSV."""
    path = os.path.join(CSV_DIR, csv_name)
    if not os.path.exists(path):
        print(f"no {csv_name} - skipping convergence figures")
        return
    df = pd.read_csv(path)

    specs = [
        ("tatsaReward", f"{prefix}_reward", "Reward per beacon interval", True),
        ("tatsaBE", f"{prefix}_be", "Selected backoff exponent (BE)", False),
        ("tatsaEpsilon", f"{prefix}_epsilon", "Exploration rate epsilon", False),
    ]
    color = "#009E73"
    for vec, name, ylabel, smooth in specs:
        sub = df[df.vector == vec]
        if sub.empty:
            continue
        fig, ax = plt.subplots(figsize=(4.8, 3.2))
        for i, (run, g) in enumerate(sub.groupby("run")):
            g = g.sort_values("time")
            alpha = 0.35 if len(sub.run.unique()) > 1 else 1.0
            if vec == "tatsaBE":
                ax.step(g.time, g.value, where="post", color=color, alpha=alpha, linewidth=1.2)
            else:
                ax.plot(g.time, g.value, color=color, alpha=alpha, linewidth=1.0)
        if smooth:
            # overlay the across-run moving average as the headline series
            g = sub.groupby("time")["value"].mean().rolling(10, min_periods=1).mean()
            ax.plot(g.index, g.values, color="#0072B2", linewidth=2.0,
                    label="moving average (10 BIs)")
            ax.legend()
        ax.set_xlabel("Simulation time (s)")
        ax.set_ylabel(ylabel)
        ax.grid(True, axis="y")
        save(fig, name)


def main():
    for sweep in ("nodes", "load"):
        for metric in METRIC_LABELS:
            plot_metric(metric, sweep)
    plot_convergence()
    plot_convergence("rev_convergence_vectors.csv", "fig_rev_conv")


if __name__ == "__main__":
    main()
