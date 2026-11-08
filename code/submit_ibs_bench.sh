#!/bin/bash
# ============================================================================
# IBS benchmark at fixed parameters, map against lattice: SR and IBS only,
# 20 GeV, matched bunch (design in V22_PLAN.md). Submits submit_tmci.sh jobs.
#
#   bash submit_ibs_bench.sh pilot         # short jobs on the test queue: cost
#   PARTICLES=N bash submit_ibs_bench.sh uncorrected   # code before the map fix
#   PARTICLES=N bash submit_ibs_bench.sh corrected     # code with the map fix
#   DRY_RUN=1 ... prints the submit commands only
#
# A site copy follows the last deploy, so uncorrected jobs must have ended
# before the code with the map fix is deployed.
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"

STUDY=${1:?usage: submit_ibs_bench.sh pilot|uncorrected|corrected}
TURNS=20000
INTENSITIES="2.5e10 1e11"
SEEDS="1 2 3"    # the same in every case: cases are compared seed by seed

submit() {   # $1 = xsh-submit options, $2 = job parameters (comma-separated)
    local cmd="../tools/xsh-submit $1 submit_tmci.sh ${2//,/ }"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

common() { echo "ORIGIN=$1,WAKE=0,DAMPER=0,CHROMA=1,BUNCH=matched,MOMENTS=0,COMPUTE_TUNES=0"; }

sr_only() {   # $1 = origin
    for seed in $SEEDS; do
        submit "--name v22_ibsb_$1_sr" \
               "$(common "$1"),IBS=0,INTENSITY=2.5e10,TURNS=$TURNS,PARTICLES=$PARTICLES,SEED=$seed"
    done
}

with_ibs() {   # $1 = origin, $2 = label of the case
    for np in $INTENSITIES; do
        for seed in $SEEDS; do
            submit "--name v22_ibsb_$2_$np" \
                   "$(common "$1"),IBS=1,INTENSITY=$np,TURNS=$TURNS,PARTICLES=$PARTICLES,SEED=$seed"
        done
    done
}

case "$STUDY" in
  pilot)
    for origin in map lattice; do
      submit "--test --time 01:00:00 --mem 32G --name v22_ibsb_pilot" \
             "$(common $origin),IBS=1,INTENSITY=2.5e10,TURNS=300,PARTICLES=20000,AUTO_RESUBMIT=0"
    done
    ;;
  uncorrected)
    : "${PARTICLES:?set PARTICLES from the pilot}"
    with_ibs map map_uncorr
    ;;
  corrected)
    : "${PARTICLES:?set PARTICLES from the pilot}"
    sr_only map
    sr_only lattice
    with_ibs map map_corr
    with_ibs lattice lattice
    ;;
  *) echo "unknown study: $STUDY"; exit 1 ;;
esac
