"""
Averages the raw campaign results and writes the data the figure scripts need.

    python3 export_figdata.py results

Outputs in <dir>:
    figdata.mat        input of make_figures.m (MATLAB)
    fig_values.csv     every plotted value (Figs. 10-14, 17) in long format
    exp2_tables.csv    Tables 3-5 (Jain index, cumulative collision events, Tx efficiency)
"""

import sys

import numpy as np
import pandas as pd
from scipy.io import savemat

d = sys.argv[1] if len(sys.argv) > 1 else "results"
PAIRS = [100, 110, 120, 130]
TS = [20, 25, 30]
A_SCH = ["legacy", "idsme", "streame", "tatsa"]
B_SCH = ["tatsa", "std", "iaba", "pnql"]

e1 = pd.read_csv(f"{d}/exp1_runs.csv")
e1["unused_total"] = e1.unused_gts + e1.unused_periodic
e2 = pd.read_csv(f"{d}/exp2_runs.csv")
z = np.load(f"{d}/exp2_series.npz")

out = {"pairs": np.array(PAIRS, float), "T": np.array(TS, float),
       "allocNames": np.array(["DSME", "i-DSME", "STREAM-E", "TaTSA"], dtype=object),
       "backoffNames": np.array(["TaTSA", "DSME", "I-ABA", "Per-node Q-Learning"], dtype=object),
       "runs": float(e1.seed.nunique())}

long = []
metrics = {"unusedGTS": "unused_total", "unusedGTSaperiodic": "unused_gts", "dropped": "dropped",
           "delay": "delay_ms", "ptr": "ptr", "throughput": "thr_kbps"}
g = e1.groupby(["scheme", "T", "pairs"])
for name, col in metrics.items():
    mean = np.zeros((len(A_SCH), len(TS), len(PAIRS)))
    ci = np.zeros_like(mean)
    for i, s in enumerate(A_SCH):
        for j, T in enumerate(TS):
            for k, n in enumerate(PAIRS):
                v = g.get_group((s, T, n))[col].to_numpy(float)
                mean[i, j, k] = np.nanmean(v)
                ci[i, j, k] = 1.96 * np.nanstd(v, ddof=1) / np.sqrt(np.sum(~np.isnan(v)))
                long.append(dict(figure=name, scheme=s, T=T, pairs=n, mean=mean[i, j, k], ci95=ci[i, j, k]))
    out[name] = mean
    out[name + "CI"] = ci

be = np.zeros((len(B_SCH), len(TS), 150))
coll = np.zeros_like(be)
req = np.zeros((len(B_SCH), len(TS)))
txa = np.zeros_like(req)
rows = []
g2 = e2.groupby(["scheme", "T"])
for i, s in enumerate(B_SCH):
    for j, T in enumerate(TS):
        be[i, j] = np.nanmean(z[f"{s}_T{T}_be"], axis=0)
        coll[i, j] = np.nanmean(z[f"{s}_T{T}_coll"], axis=0)
        r = g2.get_group((s, T))
        req[i, j] = r.requests.mean()
        txa[i, j] = r.tx_attempts.mean()
        jn = z[f"{s}_T{T}_jain"]
        rows.append(dict(scheme=s, T=T,
                         initial_BE_last30=np.nanmean(z[f"{s}_T{T}_be"][:, -30:]),
                         jain=np.nanmean(jn),
                         collision_rate=np.nanmean(z[f"{s}_T{T}_coll"]),
                         collision_events=r.coll_events.mean(),
                         requests=r.requests.mean(), tx_attempts=r.tx_attempts.mean(),
                         tx_efficiency=r.requests.sum() / r.tx_attempts.sum()))
        long.append(dict(figure="requests", scheme=s, T=T, pairs=130, mean=req[i, j], ci95=np.nan))
        long.append(dict(figure="txAttempts", scheme=s, T=T, pairs=130, mean=txa[i, j], ci95=np.nan))
out.update(initialBE=be, collisionRate=coll, requests=req, txAttempts=txa)
tab = pd.DataFrame(rows)
for c in ("jain", "collision_rate", "collision_events", "tx_efficiency"):
    out[{"jain": "jain", "collision_rate": "meanCollisionRate", "collision_events": "collisionEvents",
         "tx_efficiency": "txEfficiency"}[c]] = tab.pivot(index="scheme", columns="T", values=c).loc[B_SCH].to_numpy()

savemat(f"{d}/figdata.mat", out, oned_as="row")
pd.DataFrame(long).to_csv(f"{d}/fig_values.csv", index=False, float_format="%.4f")
tab.to_csv(f"{d}/exp2_tables.csv", index=False, float_format="%.4f")
print(f"wrote {d}/figdata.mat, fig_values.csv, exp2_tables.csv")
