#!/usr/bin/env python3
"""Aggregate the reviewer-compliant operating-point experiment (*-Event*).

Setup: log-normal shadowing + 3-D deployment + SO/MO/BO 4/5/6, 2 usable
channels (Wi-Fi coexistence), 60% periodic (1 pkt/MD) / 40% aperiodic
(correlated event bursts, inter-event mean evMean).

Reports the manuscript's seven metrics with the aperiodic-focused
definitions (PTR / drops / delay of aperiodic transmitters, aperiodic
aggregate throughput) plus network totals.

Usage: python3 analyze_event.py <results_dir>
"""

import glob
import re
import sys
from collections import defaultdict

import pandas as pd

HOST = re.compile(r"\.host\[(\d+)\]\.")
PACKET_BITS = 75 * 8
MEASURE_S = 300.0


def is_aperiodic_tx(h):
    return h % 2 == 1 and ((h - 1) // 2) % 5 < 2


def parse(path):
    attrs, rows = {}, []
    for line in open(path):
        if line.startswith("attr ") or line.startswith("itervar "):
            p = line.split(None, 2)
            if len(p) == 3:
                attrs[p[1]] = p[2].strip().strip('"')
        elif line.startswith("scalar"):
            p = line.split()
            if len(p) >= 4:
                try:
                    rows.append((p[1], p[2], float(p[3])))
                except ValueError:
                    pass
    return attrs, rows


def extract(path):
    attrs, scalars = parse(path)
    config = attrs.get("configname", "?")
    m = defaultdict(float)
    dmean_ap, dcnt_ap = {}, {}
    dmean_all, dcnt_all = {}, {}
    for mod, name, v in scalars:
        hm = HOST.search(mod)
        h = int(hm.group(1)) if hm else -1
        ap = is_aperiodic_tx(h)
        if name == "numUnusedTxGTS":
            m["unused_gts"] += v
        elif name == "numUpperPacketsDroppedFullQueue":
            m["dropped_all"] += v
            if ap:
                m["dropped_ap"] += v
        elif name == "corruptedFrameReceived:count":
            m["collisions"] += v
        elif name == "gtsRequestsSent:count":
            m["gts_requests"] += v
        elif name == "transientDeallocations:sum":
            m["transient_deallocs"] += v
        elif name == "dataDeliveryDelay:mean" and v == v:
            dmean_all[mod] = v
            if ap:
                dmean_ap[mod] = v
        elif name == "dataDeliveryDelay:count":
            dcnt_all[mod] = v
            if ap:
                dcnt_ap[mod] = v
        elif name == "packetSent:count" and h > 0:
            m["sent"] += v
            if ap:
                m["sent_ap"] += v
        elif name == "sentDummyPk:count" and h > 0:
            m["sent"] -= v
            if ap:
                m["sent_ap"] -= v
        elif name == "sinkRcvdPk:count" and h > 0:
            m["rcvd"] += v
            if ap:
                m["rcvd_ap"] += v

    def wmean(dm, dc):
        num = sum(v * dc.get(k, 1.0) for k, v in dm.items())
        den = sum(dc.get(k, 1.0) for k in dm)
        return 1000.0 * num / den if den else float("nan")

    return {
        "config": config,
        "scheme": config.split("-")[0],
        "sweep": "load" if "Load" in config else "nodes",
        "pairs": (int(attrs.get("N", 61)) - 1) // 2,
        "evMean": float(attrs.get("evMean", 10)),
        "rep": int(attrs.get("repetition", 0)),
        "unused_gts": m["unused_gts"],
        "dropped_ap": m["dropped_ap"],
        "delay_ms_ap": wmean(dmean_ap, dcnt_ap),
        "delay_ms_all": wmean(dmean_all, dcnt_all),
        "ptr_ap": m["rcvd_ap"] / m["sent_ap"] if m["sent_ap"] > 0 else float("nan"),
        "ptr_all": m["rcvd"] / m["sent"] if m["sent"] > 0 else float("nan"),
        "thr_ap_bps": m["rcvd_ap"] * PACKET_BITS / MEASURE_S,
        "collisions": m["collisions"],
        "gts_requests": m["gts_requests"],
        "transient_deallocs": m["transient_deallocs"],
    }


def main():
    rdir = sys.argv[1] if len(sys.argv) > 1 else "results_tatsa"
    files = sorted(glob.glob(f"{rdir}/*Event*.sca"))
    if not files:
        sys.exit("no Event .sca files found")
    df = pd.DataFrame([extract(f) for f in files])
    pd.set_option("display.width", 240)
    cols = ["unused_gts", "dropped_ap", "delay_ms_ap", "ptr_ap", "thr_ap_bps",
            "collisions", "gts_requests", "ptr_all", "delay_ms_all"]

    print("===== node sweep (evMean = 10 s) =====")
    n = df[df.sweep == "nodes"].groupby(["pairs", "scheme"])[cols].mean().round(2)
    print(n.to_string())

    print("\n===== event-intensity sweep (30 pairs) =====")
    l = df[df.sweep == "load"].groupby(["evMean", "scheme"])[cols].mean().round(2)
    print(l.to_string())

    df.to_csv(f"{rdir}/event_summary.csv", index=False)
    print(f"\nwrote {rdir}/event_summary.csv")


if __name__ == "__main__":
    main()
