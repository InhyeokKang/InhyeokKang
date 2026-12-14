#!/bin/bash
# Experiment R campaign: reviewer-compliant validated operating point
# (3-D 15x15x3 m, log-normal shadowing, 1 usable channel, SO/MO/BO 4/5/6).
#
#   Legacy/TPS/TaTSA-Rev     20 pairs (headline table)
#   Legacy/TPS/TaTSA-RevN    10/20/30/40 pairs (scalability sweep)
#   Legacy/TPS/TaTSA-RevN2   15/25 pairs (intermediate sweep points)
#   TaTSA-RevConv            690 s Q-learning convergence (vectors recorded)
#
# Usage: ./runrev.sh [jobs] [config ...]
#   default jobs   = number of cores
#   default configs = all of the above
# Resumable: runs whose log already ends in "End." are skipped.
#
# Paths: set OMNETPP_ROOT and INET_ROOT if the toolchain is not under
# /home/user/sim (see SETUP.md).
OMNETPP_ROOT=${OMNETPP_ROOT:-/home/user/sim/omnetpp-5.7}
source "$OMNETPP_ROOT/setenv" -f >/dev/null 2>&1 || true
export INET_ROOT=${INET_ROOT:-/home/user/sim/inet}
set -u

JOBS=${1:-$(nproc)}
shift || true
CONFIGS=${*:-"Legacy-Rev TPS-Rev TaTSA-Rev Legacy-RevN TPS-RevN TaTSA-RevN Legacy-RevN2 TPS-RevN2 TaTSA-RevN2 TaTSA-RevConv"}

HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
SIM=../src/inet-dsme
NEDPATH=".:../src:$INET_ROOT/src"
RESULTDIR=results_rev
mkdir -p "$RESULTDIR" logs

RUNLIST=$(mktemp)
for c in $CONFIGS; do
    n=$($SIM -u Cmdenv -c "$c" -n "$NEDPATH" -q numruns tatsa.ini 2>/dev/null | grep -oP "Number of runs: \\K\\d+")
    for ((r=0; r<n; r++)); do
        echo "$c $r"
    done
done > "$RUNLIST"
echo "$(wc -l < "$RUNLIST") runs, $JOBS parallel workers"

run_one() {
    local c=$1
    local r=$2
    local tag="${c}-r${r}"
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
