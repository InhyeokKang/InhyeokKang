"""Prints mean values of a campaign next to the manuscript's figure layout.

    python3 summarize.py results
"""

import sys

import numpy as np
import pandas as pd

d = sys.argv[1] if len(sys.argv) > 1 else "results"
pd.set_option("display.width", 200)

e1 = pd.read_csv(f"{d}/exp1_runs.csv")
e1["unused_total"] = e1.unused_gts + e1.unused_periodic
for m in ["unused_total", "unused_gts", "dropped", "delay_ms", "ptr", "thr_kbps", "requests"]:
    print(f"\n== Exp 1: {m}")
    print(e1.groupby(["T", "scheme", "pairs"])[m].mean().unstack().round(3))

try:
    e2 = pd.read_csv(f"{d}/exp2_runs.csv")
except FileNotFoundError:
    sys.exit()
print("\n== Exp 2 (130 pairs)")
print(e2.groupby(["T", "scheme"])[["coll_rate", "coll_events", "requests", "tx_attempts", "tx_eff",
                                   "ptr", "delay_ms"]].mean().round(3))
z = np.load(f"{d}/exp2_series.npz")
print("\n== Exp 2 per-MD series (mean over runs; BE = last 30 MDs, Jain/coll = all MDs)")
for T in (20, 25, 30):
    for s in ("tatsa", "std", "iaba", "pnql"):
        be, jn, cr = (z[f"{s}_T{T}_{k}"] for k in ("be", "jain", "coll"))
        print(f"T={T} {s:6s} BE={np.nanmean(be[:, -30:]):.2f}  Jain={np.nanmean(jn):.3f}  "
              f"coll={np.nanmean(cr):.3f}")
