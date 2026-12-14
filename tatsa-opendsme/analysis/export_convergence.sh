#!/bin/bash
# Export the Q-learning trajectory vectors (reward / BE / epsilon) of the
# TaTSA-Convergence runs to results/csv/convergence_vectors.csv.
#
# Usage: ./export_convergence.sh [results_dir] [out_csv] [config_prefix]
#   config_prefix defaults to TaTSA-Convergence (use TaTSA-RevConv for experiment R)
set -eu

RESULTS=${1:-../simulations/results_tatsa}
OUT=${2:-../results/csv/convergence_vectors.csv}
PREFIX=${3:-TaTSA-Convergence}
mkdir -p "$(dirname "$OUT")"

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

echo "run,vector,time,value" > "$OUT"
for vec in "$RESULTS"/"$PREFIX"-*.vec; do
    [ -f "$vec" ] || continue
    run=$(basename "$vec" .vec)
    scavetool export -f 'name(tatsaBE:vector) OR name(tatsaReward:vector) OR name(tatsaEpsilon:vector)' \
        -F CSV-R -o "$TMP/x.csv" "$vec"
    python3 - "$TMP/x.csv" "$run" >> "$OUT" <<'EOF'
import csv, sys
path, run = sys.argv[1], sys.argv[2]
w = csv.writer(sys.stdout, lineterminator="\n")
with open(path) as f:
    for r in csv.DictReader(f):
        if r.get("type") != "vector":
            continue
        name = r["name"].replace(":vector", "")
        times = r["vectime"].split()
        vals = r["vecvalue"].split()
        for t, v in zip(times, vals):
            w.writerow([run, name, t, v])
EOF
done
echo "wrote $OUT"
