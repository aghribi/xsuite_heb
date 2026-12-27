#!/bin/bash
# ============================================================================
# V23 step 5 benchmark (V23_PLAN.md), parts B and C on a compute site.
#
#   INPUTS=<output_combined.h5> bash submit_wake_sign_bench.sh haissinski
#   bash submit_wake_sign_bench.sh production
#   DRY_RUN=1 ... prints the submit commands only
#
# B: wake_sign_job.sh, read with bench_wake_sign.py read INPUTS DIR.
# C: submit_tmci.sh as step 4 A (map, matched, wake, SR, CHROMA=1, 1e11).
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"
: "${WAKE_DZ:?WAKE_DZ, the wake and damper slice width [m], is required}"

SEEDS="1 2 3"
K=10

submit() {   # $1 = xsh-submit options, $2 = script, then job parameters
    local cmd="../tools/xsh-submit $1 $2 ${*:3} WAKE_DZ=$WAKE_DZ"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

case "${1:?usage: submit_wake_sign_bench.sh haissinski|production}" in
  haissinski)
    run="INPUTS=${INPUTS:?} OLD_SIGN=0 SUBSTEPS=$K"
    for n in 0 2.5e10 5e10 1e11; do
      for seed in $SEEDS; do
        submit "" wake_sign_job.sh $run N=$n SEED=$seed
      done
      submit "" wake_sign_job.sh INPUTS=$INPUTS OLD_SIGN=0 SUBSTEPS=$((2 * K)) N=$n SEED=1
    done
    for seed in $SEEDS; do
      submit "--ntasks 4" wake_sign_job.sh $run N=1e11 SEED=$seed
      submit "" wake_sign_job.sh INPUTS=$INPUTS OLD_SIGN=1 SUBSTEPS=$K N=1e11 SEED=$seed
    done
    ;;
  production)
    for seed in $SEEDS; do
      submit "--ntasks 4 --cpus 4 --mem 32G --time 01:00:00 --name v23_wsign_C" submit_tmci.sh \
             ORIGIN=map WAKE=1 IBS=0 DAMPER=0 CHROMA=1 BUNCH=matched MOMENTS=0 COMPUTE_TUNES=0 \
             INTENSITY=1e11 TURNS=2000 PARTICLES=200000 SEED=$seed
    done
    ;;
esac
