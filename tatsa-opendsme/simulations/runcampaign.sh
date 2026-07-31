#!/bin/bash
# Runs the full TaTSA evaluation campaign (tatsa.ini) with parallel workers.
# Usage: ./runcampaign.sh [jobs]   (default: number of cores)
source /home/user/sim/omnetpp-5.7/setenv -f >/dev/null 2>&1 || true
export INET_ROOT=${INET_ROOT:-/home/user/sim/inet}
set -u

JOBS=${1:-$(nproc)}
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"

SIM=../src/inet-dsme
NEDPATH=".:../src:$INET_ROOT/src"
RESULTDIR=results_tatsa
mkdir -p "$RESULTDIR" logs

CONFIGS="Legacy-Nodes TPS-Nodes TaTSA-Nodes Legacy-Load TPS-Load TaTSA-Load TaTSA-Convergence"

# enumerate all (config, run) combinations
RUNLIST=$(mktemp)
for c in $CONFIGS; do
    n=$($SIM -u Cmdenv -c "$c" -n "$NEDPATH" -q numruns tatsa.ini 2>/dev/null | grep -oP "Number of runs: \\K\\d+")
    for ((r=0; r<n; r++)); do
        echo "$c $r"
    done
done > "$RUNLIST"

echo "$(wc -l < "$RUNLIST") runs, $JOBS parallel workers"

run_one() {
    local c=$1 r=$2
    local tag="${c}-r${r}"
    # resumability: skip runs whose log already ends in a clean "End."
    if [ -f "logs/$tag.log" ] && tail -3 "logs/$tag.log" | grep -q "^End.$"; then
        echo "SKIP $tag"
        return 0
    fi
    if $SIM -u Cmdenv -c "$c" -r "$r" -n "$NEDPATH" \
            --cmdenv-express-mode=true --result-dir="$RESULTDIR" \
            tatsa.ini > "logs/$tag.log" 2>&1; then
        echo "DONE $tag"
    else
        echo "FAIL $tag (see logs/$tag.log)"
    fi
}
export -f run_one
export SIM NEDPATH RESULTDIR

xargs -a "$RUNLIST" -P "$JOBS" -n 2 bash -c 'run_one "$@"' _
rm -f "$RUNLIST"
echo "campaign finished"
