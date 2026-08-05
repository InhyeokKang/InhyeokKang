#!/usr/bin/env python3
"""Render the simulation-environment figures (editable: PDF + PNG + pickle).

  fig_env_deployment      2-D deployment of the validated operating point
                          (15 m x 15 m, PAN coordinator centered, 20 Tx-Rx
                          pairs, 60% periodic / 40% aperiodic)
  fig_env_frame           DSME multi-superframe structure SO/MO/BO = 4/5/6
                          with the TaTSA mechanisms annotated
  fig_env_deployment_3d   3-D deployment of the reviewer-compliant campaign
                          (15 m x 15 m x 3 m, log-normal shadowing)

Usage: python3 plot_environment.py [fig_dir]
"""

import os
import pickle
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle

FIG_DIR = sys.argv[1] if len(sys.argv) > 1 else "results/figures"

C_PERIODIC = "#0072B2"   # blue
C_APERIODIC = "#009E73"  # green
C_COORD = "#E69F00"      # orange
C_GRAY = "0.45"

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10,
    "axes.labelsize": 11,
    "axes.linewidth": 0.8,
    "legend.frameon": True,
    "legend.framealpha": 1.0,
    "legend.edgecolor": "0.7",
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


def make_pairs(rng, n_pairs):
    """Random positions like the simulation: every node uniform in the room."""
    tx = rng.uniform(0.5, 14.5, size=(n_pairs, 2))
    rx = rng.uniform(0.5, 14.5, size=(n_pairs, 2))
    return tx, rx


def deployment_2d():
    rng = np.random.default_rng(7)
    n_pairs = 20
    tx, rx = make_pairs(rng, n_pairs)
    aperiodic = np.array([k % 5 < 2 for k in range(n_pairs)])  # 40%

    fig, ax = plt.subplots(figsize=(5.6, 5.6))
    ax.add_patch(Rectangle((0, 0), 15, 15, fill=False, lw=1.2, ec="0.3"))

    for k in range(n_pairs):
        color = C_APERIODIC if aperiodic[k] else C_PERIODIC
        ax.add_patch(FancyArrowPatch(tx[k], rx[k], arrowstyle="-|>",
                                     mutation_scale=9, lw=0.9, color=color,
                                     alpha=0.55, zorder=1))
    m_p = ax.scatter(tx[~aperiodic, 0], tx[~aperiodic, 1], s=48, marker="o",
                     c=C_PERIODIC, ec="white", lw=0.8, zorder=3,
                     label="periodic Tx (1 pkt/MD)")
    m_a = ax.scatter(tx[aperiodic, 0], tx[aperiodic, 1], s=55, marker="^",
                     c=C_APERIODIC, ec="white", lw=0.8, zorder=3,
                     label="aperiodic Tx (event, P=0.2/MD)")
    ax.scatter(rx[~aperiodic, 0], rx[~aperiodic, 1], s=42, marker="o",
               fc="white", ec=C_PERIODIC, lw=1.4, zorder=2, label="periodic Rx")
    ax.scatter(rx[aperiodic, 0], rx[aperiodic, 1], s=48, marker="^",
               fc="white", ec=C_APERIODIC, lw=1.4, zorder=2, label="aperiodic Rx")
    ax.scatter([7.5], [7.5], s=260, marker="*", c=C_COORD, ec="black",
               lw=0.8, zorder=4, label="PAN coordinator")

    ax.annotate("15 m", (7.5, -0.55), ha="center", va="top", color="0.25")
    ax.annotate("15 m", (-0.55, 7.5), ha="right", va="center", color="0.25",
                rotation=90)
    ax.set_xlim(-1.4, 16.2)
    ax.set_ylim(-1.4, 16.2)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, -0.02), ncol=2,
              fontsize=8.5, borderaxespad=0)
    ax.set_title("Deployment: 20 Tx-Rx pairs, PAN coordinator centered\n"
                 "(operating point: 1 usable channel, GTS pool 14 slots/MD)",
                 fontsize=10)
    save(fig, "fig_env_deployment")


def frame_structure():
    fig, ax = plt.subplots(figsize=(9.2, 3.4))

    slot_w = 1.0
    sf_slots = 16
    n_sf = 4  # 2 superframes per MD x 2 MDs per BI
    y0, h = 0.0, 1.0

    for sf in range(n_sf):
        x0 = sf * sf_slots * slot_w
        for s in range(sf_slots):
            x = x0 + s * slot_w
            if s == 0:
                fc, label = "0.15", None            # beacon
            elif s <= 8:
                fc = "#e8f0f7"                       # CAP
                label = None
            else:
                fc = "#d3ede4"                       # CFP/GTS
                label = None
            ax.add_patch(Rectangle((x, y0), slot_w, h, fc=fc, ec="0.4", lw=0.5))
        ax.annotate(f"superframe {sf % 2}", (x0 + 8, y0 + h + 0.08),
                    ha="center", fontsize=8.5, color="0.25")

    # zone labels inside the bar (every superframe)
    for sf in range(n_sf):
        x0 = sf * sf_slots * slot_w
        ax.annotate("EB", (x0 + 0.5, y0 + h / 2), ha="center", va="center",
                    fontsize=6.5, color="white", rotation=90)
        ax.annotate("CAP", (x0 + 5.0, y0 + h / 2), ha="center", va="center",
                    fontsize=8.5, color=C_PERIODIC)
        ax.annotate("CFP", (x0 + 12.5, y0 + h / 2), ha="center", va="center",
                    fontsize=8.5, color=C_APERIODIC)
    ax.annotate("EB: enhanced beacon (carries the Q-learning BE)   "
                "CAP: 8 slots, CSMA/CA + GTS request/response/notify   "
                "CFP: 7 GTS data slots",
                (32, y0 - 2.0), ha="center", va="top", fontsize=8,
                color="0.25")

    # MD / BI braces
    for i, x in enumerate((0, 32)):
        ax.annotate("", (x + 32, y0 + h + 0.55), (x, y0 + h + 0.55),
                    arrowprops=dict(arrowstyle="<->", lw=1.0, color="0.2"))
        ax.annotate(f"multi-superframe {i} (MD = 491.52 ms)",
                    (x + 16, y0 + h + 0.62), ha="center", fontsize=8.5)
    ax.annotate("", (64, y0 + h + 1.05), (0, y0 + h + 1.05),
                arrowprops=dict(arrowstyle="<->", lw=1.0, color="0.2"))
    ax.annotate("beacon interval (BI = 983.04 ms)   SO/MO/BO = 4/5/6",
                (32, y0 + h + 1.12), ha="center", fontsize=9)

    # TaTSA mechanism annotations at MD boundaries
    for x in (32, 64):
        ax.annotate("transient GTSs\nauto-released", (x, y0 - 1.30),
                    ha="center", va="top", fontsize=8, color=C_APERIODIC)
        ax.add_patch(FancyArrowPatch((x, y0 - 1.22), (x, y0 - 0.04),
                                     arrowstyle="-|>", mutation_scale=10,
                                     color=C_APERIODIC, lw=1.2))
    ax.annotate("Q-learning agent selects BE\nper BI, broadcast in EB",
                (0.5, y0 - 1.30), ha="left", va="top", fontsize=8,
                color=C_COORD)
    ax.add_patch(FancyArrowPatch((0.5, y0 - 1.22), (0.5, y0 - 0.04),
                                 arrowstyle="-|>", mutation_scale=10,
                                 color=C_COORD, lw=1.2))

    ax.set_xlim(-1, 66)
    ax.set_ylim(-2.6, 3.0)
    ax.axis("off")
    save(fig, "fig_env_frame")


def deployment_3d():
    rng = np.random.default_rng(11)
    n_pairs = 20
    tx = np.column_stack([rng.uniform(0.5, 14.5, n_pairs),
                          rng.uniform(0.5, 14.5, n_pairs),
                          rng.uniform(0.0, 3.0, n_pairs)])
    rx = np.column_stack([rng.uniform(0.5, 14.5, n_pairs),
                          rng.uniform(0.5, 14.5, n_pairs),
                          rng.uniform(0.0, 3.0, n_pairs)])
    aperiodic = np.array([k % 5 < 2 for k in range(n_pairs)])

    fig = plt.figure(figsize=(6.6, 5.2))
    ax = fig.add_subplot(111, projection="3d")

    for k in range(n_pairs):
        color = C_APERIODIC if aperiodic[k] else C_PERIODIC
        ax.plot([tx[k, 0], rx[k, 0]], [tx[k, 1], rx[k, 1]],
                [tx[k, 2], rx[k, 2]], color=color, alpha=0.45, lw=0.9)
    ax.scatter(tx[~aperiodic, 0], tx[~aperiodic, 1], tx[~aperiodic, 2],
               s=40, marker="o", c=C_PERIODIC, label="periodic Tx")
    ax.scatter(tx[aperiodic, 0], tx[aperiodic, 1], tx[aperiodic, 2],
               s=48, marker="^", c=C_APERIODIC, label="aperiodic Tx")
    ax.scatter(rx[:, 0], rx[:, 1], rx[:, 2], s=26, marker="s",
               fc="white", ec=C_GRAY, lw=1.0, label="Rx")
    ax.scatter([7.5], [7.5], [1.5], s=220, marker="*", c=C_COORD,
               ec="black", lw=0.8, label="PAN coordinator (1.5 m)")

    ax.set_xlim(0, 15)
    ax.set_ylim(0, 15)
    ax.set_zlim(0, 3)
    ax.set_xlabel("x (m)")
    ax.set_ylabel("y (m)")
    ax.set_zlabel("z (m)")
    ax.set_box_aspect((15, 15, 4.5))
    ax.legend(loc="upper left", fontsize=8.5)
    ax.set_title("Reviewer-compliant deployment: 15 m x 15 m x 3 m,\n"
                 "log-normal shadowing (alpha 2.4, sigma 6 dB)", fontsize=10)
    save(fig, "fig_env_deployment_3d")


if __name__ == "__main__":
    deployment_2d()
    frame_structure()
    deployment_3d()
