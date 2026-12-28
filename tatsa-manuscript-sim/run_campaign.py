"""
Runs both experiments of the manuscript with the slot-level simulator and stores raw results.

    python3 run_campaign.py --runs 100            # full campaign (manuscript: 100 replications)
    python3 run_campaign.py --runs 5 --out quick  # quick check

Outputs (in --out):
    exp1_runs.csv    one row per run: scheme, pairs, T, seed, metrics       (Figs. 10-14)
    exp2_runs.csv    one row per run at 130 pairs: backoff scheme, T, seed   (Tables 3-5, Fig. 17)
    exp2_series.npz  per-MD initial BE / Jain index / collision rate         (Figs. 15-16)
"""

import argparse
import csv
import os
import time
from multiprocessing import Pool

import numpy as np

from tatsa_sim import ALLOC_SCHEMES, BACKOFF_SCHEMES, Sim

PAIRS = (100, 110, 120, 130)
TS = (20, 25, 30)
EXP2_PAIRS = 130


def job(args):
    exp, scheme, pairs, T, seed = args
    if exp == 1:
        res, ser = Sim(pairs, T, alloc=scheme, backoff="std", seed=seed).run()
    else:
        res, ser = Sim(pairs, T, alloc="tatsa", backoff=scheme, seed=seed).run()
    return exp, scheme, pairs, T, seed, res, ser


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=100)
    ap.add_argument("--out", default="results")
    ap.add_argument("--procs", type=int, default=os.cpu_count())
    ap.add_argument("--exp", default="12")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    jobs = []
    if "1" in a.exp:
        jobs += [(1, s, n, T, seed) for seed in range(a.runs) for T in TS for n in PAIRS for s in ALLOC_SCHEMES]
    if "2" in a.exp:
        jobs += [(2, s, EXP2_PAIRS, T, seed) for seed in range(a.runs) for T in TS for s in BACKOFF_SCHEMES]

    rows = {1: [], 2: []}
    series = {}
    t0 = time.time()
    with Pool(a.procs) as pool:
        for i, (exp, s, n, T, seed, res, ser) in enumerate(pool.imap_unordered(job, jobs, chunksize=4)):
            rows[exp].append(dict(scheme=s, pairs=n, T=T, seed=seed, **res))
            if exp == 2:
                for key, v in ser.items():
                    series.setdefault((s, T, key), []).append(v)
            if (i + 1) % 200 == 0:
                print(f"{i + 1}/{len(jobs)} runs, {time.time() - t0:.0f} s", flush=True)

    for exp in (1, 2):
        if rows[exp]:
            rs = sorted(rows[exp], key=lambda r: (r["scheme"], r["pairs"], r["T"], r["seed"]))
            with open(os.path.join(a.out, f"exp{exp}_runs.csv"), "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rs[0].keys()))
                w.writeheader()
                w.writerows(rs)
    if series:
        np.savez(os.path.join(a.out, "exp2_series.npz"),
                 **{f"{s}_T{T}_{key}": np.array(v) for (s, T, key), v in series.items()})
    print(f"done: {len(jobs)} runs in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
