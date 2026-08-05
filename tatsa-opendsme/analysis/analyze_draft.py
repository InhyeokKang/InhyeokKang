#!/usr/bin/env python3
"""Aggregate the original-draft experiment (manuscript Section 4.1 conditions)
using the metric definitions of Section 4.2:

  unused_gts   allocated-but-idle TX GTSs (network total)
  dropped_ap   queue drops at aperiodic transmitters only
  delay_ms_ap  mean MAC service delay of aperiodic transmitters' data frames
  ptr_ap       delivered / generated for aperiodic transmitters (Fig. 13 def)
  thr_ap_bps   aggregate aperiodic throughput
  collisions   corrupted frames received (proxy - the draft counted GTS-request
               collision events; noted in the comparison discussion)
  gts_requests DSME GTS Request commands issued

Aperiodic transmitters: Tx host index i (odd) with pair k=(i-1)/2, k%5<2 (40%).

Usage: python3 analyze_draft.py <results_dir>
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
    dmean, dcnt = {}, {}
    for mod, name, v in scalars:
        hm = HOST.search(mod)
        h = int(hm.group(1)) if hm else -1
        ap = is_aperiodic_tx(h)
        if name == "numUnusedTxGTS":
            m["unused_gts"] += v
        elif name == "numUpperPacketsDroppedFullQueue" and ap:
            m["dropped_ap"] += v
        elif name == "corruptedFrameReceived:count":
            m["collisions"] += v
        elif name == "gtsRequestsSent:count":
            m["gts_requests"] += v
        elif name == "dataDeliveryDelay:mean" and ap and v == v:
            dmean[mod] = v
        elif name == "dataDeliveryDelay:count" and ap:
            dcnt[mod] = v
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

    num = sum(v * dcnt.get(k, 1.0) for k, v in dmean.items())
    den = sum(dcnt.get(k, 1.0) for k in dmean)
    return {
        "config": config,
        "scheme": config.split("-")[0],
        "variant": ("rev-3d-shadow-1ch" if "Rev" in config
                    else "1ch" if "1ch" in config else "16ch"),
        "pairs": (int(attrs.get("N", 0)) - 1) // 2,
        "P": float(attrs.get("P", 0)),
        "rep": int(attrs.get("repetition", 0)),
        "unused_gts": m["unused_gts"],
        "dropped_ap": m["dropped_ap"],
        "delay_ms_ap": 1000.0 * num / den if den else float("nan"),
        "ptr_ap": m["rcvd_ap"] / m["sent_ap"] if m["sent_ap"] > 0 else float("nan"),
        "thr_ap_bps": m["rcvd_ap"] * PACKET_BITS / MEASURE_S,
        "collisions": m["collisions"],
        "gts_requests": m["gts_requests"],
        "ptr_all": m["rcvd"] / m["sent"] if m["sent"] > 0 else float("nan"),
    }


def main():
    rdir = sys.argv[1] if len(sys.argv) > 1 else "results_tatsa"
    pattern = sys.argv[2] if len(sys.argv) > 2 else "*Draft*"
    files = sorted(glob.glob(f"{rdir}/{pattern}.sca"))
    if not files:
        sys.exit(f"no {pattern} .sca files found")
    df = pd.DataFrame([extract(f) for f in files])
    pd.set_option("display.width", 220)
    for variant in ("16ch", "1ch", "rev-3d-shadow-1ch"):
        sub = df[df.variant == variant]
        if sub.empty:
            continue
        print(f"\n===== {variant} (channels for GTS reuse) =====")
        t = (sub.groupby(["P", "pairs", "scheme"])
             [["unused_gts", "dropped_ap", "delay_ms_ap", "ptr_ap", "thr_ap_bps",
               "collisions", "gts_requests"]].mean().round(2))
        print(t.to_string())
    df.to_csv(f"{rdir}/draft_summary.csv", index=False)
    print(f"\nwrote {rdir}/draft_summary.csv")


if __name__ == "__main__":
    main()
