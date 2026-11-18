#!/bin/bash
# ============================================================================
# IBS benchmark at fixed parameters, map against lattice: SR and IBS only,
# 20 GeV, matched bunch (design in V22_PLAN.md). Submits submit_tmci.sh jobs.
#
#   LAYOUTS="4:8 4:16" bash submit_ibs_bench.sh scaling     # lattice cost per ranks:cpus
#   PARTICLES=N bash submit_ibs_bench.sh uncorrected        # code before the map fix
#   PARTICLES=N RES="--ntasks 4 --cpus 2 --mem 32G --time 02:00:00" \
#       bash submit_ibs_bench.sh map                        # code with the map fix
#   PARTICLES=N RES="..." bash submit_ibs_bench.sh lattice
#   DRY_RUN=1 ... prints the submit commands only
#   NAME=v23_ibsb MAP_TURNS=8000 ... job name prefix, map turns (v23 step 3)
#
# A site copy follows the last deploy, so uncorrected jobs must have ended
# before the code with the map fix is deployed.
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"

STUDY=${1:?usage: submit_ibs_bench.sh scaling|uncorrected|map|lattice}
MAP_TURNS=${MAP_TURNS:-20000}
NAME=${NAME:-v22_ibsb}
LATTICE_TURNS=8000   # the map runs contain these turns: the comparison stops here
INTENSITIES="2.5e10 1e11"
SEEDS="1 2 3"    # the same in every case: cases are compared seed by seed

submit() {   # $1 = xsh-submit options, $2 = job parameters (comma-separated)
    local cmd="../tools/xsh-submit $1 submit_tmci.sh ${2//,/ }"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

common() { echo "ORIGIN=$1,WAKE=0,DAMPER=0,CHROMA=1,BUNCH=matched,MOMENTS=0,COMPUTE_TUNES=0"; }

sr_only() {   # $1 = origin, $2 = turns
    for seed in $SEEDS; do
        submit "$RES --name ${NAME}_$1_sr" \
               "$(common "$1"),IBS=0,INTENSITY=2.5e10,TURNS=$2,PARTICLES=$PARTICLES,SEED=$seed"
    done
}

with_ibs() {   # $1 = origin, $2 = label of the case, $3 = turns
    for np in $INTENSITIES; do
        for seed in $SEEDS; do
            submit "$RES --name ${NAME}_$2_$np" \
                   "$(common "$1"),IBS=1,INTENSITY=$np,TURNS=$3,PARTICLES=$PARTICLES,SEED=$seed"
        done
    done
}

case "$STUDY" in
  scaling)
    : "${LAYOUTS:?set LAYOUTS, for example 4:8 4:16}"
    for layout in $LAYOUTS; do
      ranks=${layout%:*} cpus=${layout#*:}
      submit "--ntasks $ranks --cpus $cpus --mem 64G --time 03:00:00 --name ${NAME}_scale_${ranks}x${cpus}" \
             "$(common lattice),IBS=1,INTENSITY=2.5e10,TURNS=300,PARTICLES=20000,SEED=1,AUTO_RESUBMIT=0"
    done
    ;;
  uncorrected)
    : "${PARTICLES:?set PARTICLES}"
    RES=${RES:-}
    with_ibs map map_uncorr "$MAP_TURNS"
    ;;
  map)
    : "${PARTICLES:?set PARTICLES}" "${RES:?set RES}"
    sr_only map "$MAP_TURNS"
    with_ibs map map_corr "$MAP_TURNS"
    ;;
  lattice)
    : "${PARTICLES:?set PARTICLES}" "${RES:?set RES from the scaling jobs}"
    sr_only lattice "$LATTICE_TURNS"
    with_ibs lattice lattice "$LATTICE_TURNS"
    ;;
  *) echo "unknown study: $STUDY"; exit 1 ;;
esac
