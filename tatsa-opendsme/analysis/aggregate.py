#!/usr/bin/env python3
"""Aggregate the OMNeT++ scalar results of the TaTSA campaign into tidy CSVs.

Reads every ``*.sca`` file in the results directory, extracts the per-run
network-wide metrics of the manuscript, and writes:

  results/csv/summary_runs.csv     one row per (config, N, apMean, repetition)
  results/csv/fig_<metric>__nodes.csv   mean/std per scheme over node pairs
  results/csv/fig_<metric>__load.csv    mean/std per scheme over aperiodic load

Metrics (all network-wide sums / averages over the measurement window):
  unused_gts        number of unused (idle) TX GTSs
  dropped           packets dropped due to full MAC queues
  delay_ms          mean MAC service delay of data frames [ms]
  ptr               packet transmission ratio (app-level end-to-end PDR)
  ap_throughput_bps aggregate throughput of aperiodic traffic [bit/s]
  collisions        corrupted frames received (collision indicator)
  gts_requests      total number of DSME GTS Request attempts
  transient_deallocs autonomously deallocated temporary GTSs (TaTSA only)
"""

import glob
import os
import re
import sys
from collections import defaultdict

import pandas as pd

RESULTS_DIR = sys.argv[1] if len(sys.argv) > 1 else "results_tatsa"
OUT_DIR = sys.argv[2] if len(sys.argv) > 2 else "results/csv"

PACKET_BITS = 75 * 8
MEASURE_SECONDS_DEFAULT = 300.0  # sim-time-limit 390s - warmup 90s
MEASURE_SECONDS_CONV = 600.0     # convergence runs: 690s - 90s


def parse_sca(path):
    """Return (attrs, scalars) where scalars is a list of (module, name, value)."""
    attrs = {}
    scalars = []
    with open(path) as f:
        for line in f:
            if line.startswith("attr "):
                parts = line.split(None, 2)
                if len(parts) == 3:
                    attrs[parts[1]] = parts[2].strip().strip('"')
            elif line.startswith("scalar"):
                parts = line.split()
                if len(parts) >= 4:
                    try:
                        scalars.append((parts[1], parts[2], float(parts[3])))
                    except ValueError:
                        pass
            elif line.startswith("itervar "):
                parts = line.split(None, 2)
                if len(parts) == 3:
                    attrs["itervar:" + parts[1]] = parts[2].strip().strip('"')
    return attrs, scalars


HOST_RE = re.compile(r"\.host\[(\d+)\]\.")


def extract_run(path):
    attrs, scalars = parse_sca(path)

    config = attrs.get("configname", "?")
    scheme = config.split("-")[0]
    experiment = config.split("-", 1)[1] if "-" in config else "?"
    rep = int(attrs.get("repetition", attrs.get("itervar:repetition", 0)))
    n_hosts = int(attrs.get("itervar:N", 0))
    ap_mean = float(attrs.get("itervar:apMean", 5))

    measure_s = MEASURE_SECONDS_CONV if "Convergence" in config else MEASURE_SECONDS_DEFAULT
    if n_hosts == 0:
        n_hosts = 61 if "Load" in config else 81  # fixed-size configs

    m = defaultdict(float)
    delay_means = {}
    delay_counts = {}
    for module, name, value in scalars:
        hm = HOST_RE.search(module)
        host = int(hm.group(1)) if hm else -1

        if name == "numUnusedTxGTS":
            m["unused_gts"] += value
        elif name == "numUpperPacketsDroppedFullQueue":
            m["dropped"] += value
        elif name == "corruptedFrameReceived:count":
            m["collisions"] += value
        elif name == "gtsRequestsSent:count":
            m["gts_requests"] += value
        elif name == "transientDeallocations:sum":
            m["transient_deallocs"] += value
        elif name == "dataDeliveryDelay:mean" and value == value:  # not NaN
            delay_means[module] = value
        elif name == "dataDeliveryDelay:count":
            delay_counts[module] = value
        elif name == "packetSent:count":
            m["sent_total"] += value
        elif name == "sentDummyPk:count":
            m["sent_dummy"] += value
        elif name == "sinkRcvdPk:count" and host > 0:
            m["rcvd"] += value
            if host % 4 == 1:  # aperiodic transmitters
                m["rcvd_aperiodic"] += value

    delay_num = sum(v * delay_counts.get(k, 1.0) for k, v in delay_means.items())
    delay_den = sum(delay_counts.get(k, 1.0) for k in delay_means)

    sent_real = m["sent_total"] - m["sent_dummy"]
    row = {
        "config": config,
        "scheme": scheme,
        "experiment": experiment,
        "pairs": (n_hosts - 1) // 2,
        "ap_mean_s": ap_mean,
        "repetition": rep,
        "unused_gts": m["unused_gts"],
        "dropped": m["dropped"],
        "delay_ms": 1000.0 * delay_num / delay_den if delay_den else float("nan"),
        "ptr": m["rcvd"] / sent_real if sent_real > 0 else float("nan"),
        "ap_throughput_bps": m["rcvd_aperiodic"] * PACKET_BITS / measure_s,
        "collisions": m["collisions"],
        "gts_requests": m["gts_requests"],
        "transient_deallocs": m["transient_deallocs"],
        "sent_packets": sent_real,
        "rcvd_packets": m["rcvd"],
    }
    return row


METRICS = ["unused_gts", "dropped", "delay_ms", "ptr", "ap_throughput_bps",
           "collisions", "gts_requests"]


def main():
    files = sorted(glob.glob(os.path.join(RESULTS_DIR, "*.sca")))
    if not files:
        sys.exit(f"no .sca files found in {RESULTS_DIR}")

    rows = [extract_run(f) for f in files]
    df = pd.DataFrame(rows)
    os.makedirs(OUT_DIR, exist_ok=True)
    df.sort_values(["config", "pairs", "ap_mean_s", "repetition"]).to_csv(
        os.path.join(OUT_DIR, "summary_runs.csv"), index=False)
    print(f"parsed {len(df)} runs -> summary_runs.csv")

    # experiment A: metric vs number of pairs
    nodes = df[df.experiment == "Nodes"]
    for metric in METRICS:
        g = (nodes.groupby(["scheme", "pairs"])[metric]
             .agg(["mean", "std", "count"]).reset_index())
        piv = g.pivot(index="pairs", columns="scheme", values=["mean", "std"])
        piv.columns = [f"{s}_{v}" for v, s in piv.columns]
        piv.reset_index().to_csv(os.path.join(OUT_DIR, f"fig_{metric}__nodes.csv"), index=False)

    # experiment B: metric vs aperiodic inter-burst mean
    load = df[df.experiment == "Load"]
    for metric in METRICS:
        g = (load.groupby(["scheme", "ap_mean_s"])[metric]
             .agg(["mean", "std", "count"]).reset_index())
        piv = g.pivot(index="ap_mean_s", columns="scheme", values=["mean", "std"])
        piv.columns = [f"{s}_{v}" for v, s in piv.columns]
        piv.reset_index().to_csv(os.path.join(OUT_DIR, f"fig_{metric}__load.csv"), index=False)

    print(f"wrote per-figure CSVs to {OUT_DIR}")


if __name__ == "__main__":
    main()
