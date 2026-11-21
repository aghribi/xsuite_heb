#!/bin/bash
# ============================================================================
# V23 step 6 benchmark (V23_PLAN.md) on a compute site: centroid tunes
# against N, map and lattice, dipolar wake at the local beta.
#
#   bash submit_wake_beta_bench.sh fixed
#   CONTROL_CLONE=<checkout of the code before the fix> \
#       bash submit_wake_beta_bench.sh control
#   bash submit_wake_beta_bench.sh blowup
#   DRY_RUN=1 ... prints the submit commands only
#
# fixed: N 0 (wake off), 2.5e9, 5e9, 1e10; control: 1e10 from CONTROL_CLONE;
# blowup: map at 1e11 after the fix (step 4 finding, recorded only).
# Read with bench_wake_beta.py FIXED CONTROL.
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"

SEEDS="1 2 3"
RUN="IBS=0 DAMPER=0 CHROMA=1 BUNCH=matched MOMENTS=0 COMPUTE_TUNES=0 \
TURNS=1024 CHUNK_SIZE=128 PARTICLES=50000 JITTER_T=1 JITTER_T_AMPLITUDE=0.1 \
AUTO_RESUBMIT=0"
MAP="--ntasks 1 --cpus 4 --mem 16G --time 00:30:00 --name v23_wbeta_map"
LATTICE="--ntasks 4 --cpus 28 --mem 64G --time 03:30:00 --name v23_wbeta_lat"

submit() {   # $1 = checkout, $2 = xsh-submit options, then job parameters
    local cmd="$1/tools/xsh-submit $2 $1/code/submit_tmci.sh ${*:3}"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

both() {     # $1 = checkout, then job parameters
    submit "$1" "$MAP" ORIGIN=map "${@:2}"
    submit "$1" "$LATTICE" ORIGIN=lattice "${@:2}"
}

here="$(cd .. && pwd)"
case "${1:?usage: submit_wake_beta_bench.sh fixed|control|blowup}" in
  fixed)
    for seed in $SEEDS; do
      both "$here" $RUN WAKE=0 INTENSITY=1e10 SEED=$seed
      for n in 2.5e9 5e9 1e10; do
        both "$here" $RUN WAKE=1 INTENSITY=$n SEED=$seed
      done
    done
    ;;
  control)
    for seed in $SEEDS; do
      both "${CONTROL_CLONE:?}" $RUN WAKE=1 INTENSITY=1e10 SEED=$seed
    done
    ;;
  blowup)
    for seed in $SEEDS; do
      submit "$here" "--ntasks 4 --cpus 4 --mem 32G --time 01:00:00 --name v23_wbeta_C" \
             ORIGIN=map WAKE=1 IBS=0 DAMPER=0 CHROMA=1 BUNCH=matched MOMENTS=0 \
             COMPUTE_TUNES=0 INTENSITY=1e11 TURNS=2000 PARTICLES=200000 SEED=$seed
    done
    ;;
esac
