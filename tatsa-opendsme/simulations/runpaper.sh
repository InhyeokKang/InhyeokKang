#!/bin/bash
source /home/user/sim/omnetpp-5.7/setenv -f >/dev/null 2>&1 || true
export INET_ROOT=${INET_ROOT:-/home/user/sim/inet}
cd "$(dirname "$0")"
mkdir -p results_tatsa logs
run_one() {
    local c=$1 r=$2
    local tag="${c}-r${r}"
    if [ -f "logs/$tag.log" ] && tail -3 "logs/$tag.log" | grep -q "^End.$"; then echo "SKIP $tag"; return 0; fi
    if ../src/inet-dsme -u Cmdenv -c "$c" -r "$r" -n ".:../src:$INET_ROOT/src" \
        --cmdenv-express-mode=true --result-dir=results_tatsa tatsa.ini > "logs/$tag.log" 2>&1; then
        echo "DONE $tag"
    else
        echo "FAIL $tag"
    fi
}
export -f run_one; export INET_ROOT
for c in Legacy-Draft TaTSA-Draft Legacy-Draft1ch TaTSA-Draft1ch; do for r in $(seq 0 23); do echo "$c $r"; done; done \
  | xargs -P 4 -n 2 bash -c 'run_one "$@"' _
echo "paper campaign finished"
