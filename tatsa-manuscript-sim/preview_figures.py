"""PNG previews of Figs. 10-17 (same data and layout as make_figures.m), for checking without MATLAB.

    python3 preview_figures.py results previews
"""

import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.io import loadmat

d = sys.argv[1] if len(sys.argv) > 1 else "results"
out = sys.argv[2] if len(sys.argv) > 2 else "previews"
os.makedirs(out, exist_ok=True)
S = loadmat(f"{d}/figdata.mat")
pairs = S["pairs"].ravel()
Ts = S["T"].ravel().astype(int)
plt.rcParams.update({"font.family": "serif", "font.size": 11})

C1 = [(0.33, 0.33, 0.33), (0.85, 0.33, 0.10), (0.47, 0.67, 0.19), (0.00, 0.45, 0.74)]
M1 = ["o", "s", "^", "*"]
N1 = ["DSME", "i-DSME", "STREAM-E", "TaTSA"]
C2 = [(0.00, 0.45, 0.74), (0.33, 0.33, 0.33), (0.85, 0.33, 0.10), (0.47, 0.67, 0.19)]
M2 = ["*", "o", "s", "^"]
N2 = ["TaTSA", "DSME", "I-ABA", "Per-node Q-Learning"]
PANEL = "abc"

spec = [("unusedGTS", 10, "Number of unused GTSs", "upper center", None),
        ("dropped", 11, "Number of dropped packets", "upper center", None),
        ("delay", 12, "Average queueing delay (ms)", "upper center", None),
        ("ptr", 13, "Packet transmission ratio", "lower center", (0, 1)),
        ("throughput", 14, "Aggregate throughput (kbps)", "lower center", None)]
for key, fig, ylab, loc, ylim in spec:
    Y = S[key]
    for j, T in enumerate(Ts):
        f, ax = plt.subplots(figsize=(5.6, 4.3), dpi=100)
        for i in range(4):
            ax.plot(pairs, Y[i, j], "-" + M1[i], color=C1[i], mfc=C1[i], ms=7 if M1[i] == "*" else 5,
                    lw=1.2, label=N1[i])
        ax.set_xlim(95, 135)
        ax.set_xticks(pairs)
        ax.set_ylim(*(ylim if ylim else (0, max(1, ax.get_ylim()[1]))))
        ax.grid(alpha=0.4)
        ax.set_xlabel("Number of node pairs")
        ax.set_ylabel(ylab)
        ax.set_title(f"Fig. {fig}({PANEL[j]})  T = {T} MD", fontsize=10)
        ax.legend(ncol=2, loc=loc, fontsize=9)
        f.tight_layout()
        f.savefig(f"{out}/Figure_{fig}_{PANEL[j]}.png")
        plt.close(f)

for key, fig, ylab in [("initialBE", 15, "Initial BE"), ("collisionRate", 16, "Collision rate")]:
    Y = S[key]
    md = np.arange(1, Y.shape[2] + 1)
    for j, T in enumerate(Ts):
        f, ax = plt.subplots(figsize=(10.5, 3.65), dpi=100)
        for i in range(4):
            ax.plot(md, Y[i, j], "-" + M2[i], color=C2[i], mfc=C2[i], ms=3, lw=1, label=N2[i])
        ax.set_xlim(0, len(md))
        ax.grid(alpha=0.4)
        ax.set_xlabel("MD index")
        ax.set_ylabel(ylab)
        ax.set_title(f"Fig. {fig}({PANEL[j]})  T = {T} MD", fontsize=10)
        ax.legend(loc="upper left", fontsize=9)
        f.tight_layout()
        f.savefig(f"{out}/Figure_{fig}_{PANEL[j]}.png")
        plt.close(f)

for j, T in enumerate(Ts):
    f, ax = plt.subplots(figsize=(5.6, 4.3), dpi=100)
    x = np.arange(4)
    ax.bar(x - 0.18, S["requests"][:, j], 0.36, color=(0.00, 0.45, 0.74), label="Requests")
    ax.bar(x + 0.18, S["txAttempts"][:, j], 0.36, color=(0.85, 0.33, 0.10), label="Tx attempts")
    ax.set_xticks(x)
    ax.set_xticklabels(N2, fontsize=9)
    ax.set_ylabel("Number of GTS allocation requests")
    ax.set_title(f"Fig. 17({PANEL[j]})  T = {T} MD", fontsize=10)
    ax.grid(axis="y", alpha=0.4)
    ax.legend(fontsize=9)
    f.tight_layout()
    f.savefig(f"{out}/Figure_17_{PANEL[j]}.png")
    plt.close(f)
print(f"previews written to {out}")
