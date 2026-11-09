#!/bin/bash
# ============================================================================
# IBS emittance growth through the Z cycle: SR and IBS only, wake off, flat top
# held 4 s, origin map (design in V22_PLAN.md). Submits submit_ramp.sh jobs.
#
#   PARTICLES=N RES="--ntasks 4 --cpus 2 --mem 32G --time 02:00:00" \
#       bash submit_ibs_ramp.sh pilot   # one full cycle, N = 2.5e10, with and without IBS: code, cost
#   PARTICLES=N RES="..." bash submit_ibs_ramp.sh scan   # both cycles x N x IBS x seeds
#   DRY_RUN=1 ... prints the submit commands only
#
# Runs on a compute site, in a clone deployed with tools/site.sh.
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"

STUDY=${1:?usage: submit_ibs_ramp.sh pilot|scan}
: "${PARTICLES:?set PARTICLES}" "${RES:?set RES}"
SEEDS="1 2 3"    # the same in every case: IBS on and off are compared seed by seed
UPSTREAM=_inputs/cycle_Z_v261_hold4s.pickle
OVERSHOOT=_inputs/cycle_Z_overshoot_no_wigglers_v261c_hold4s.pickle
# last turn of each file (make_cycle_v261.py prints n_turns)
turns() { case $1 in "$UPSTREAM") echo 25286;; "$OVERSHOOT") echo 25261;; esac; }

submit() {   # $1 = job name, $2 = job parameters (comma-separated)
    local cmd="../tools/xsh-submit $RES --name $1 submit_ramp.sh ${2//,/ }"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

common() { echo "ORIGIN=map,RAMP_FILE=$1,WAKE=0,DAMPER=0,JITTER_L=0,JITTER_T=0,PARTICLES=$PARTICLES,TURNS=$(turns "$1")"; }

case "$STUDY" in
  pilot)
    for ibs in 0 1; do
      submit "v22_ibs_pilot_ibs$ibs" \
             "$(common "$UPSTREAM"),IBS=$ibs,INTENSITY=2.5e10,SEED=1,AUTO_RESUBMIT=0"
    done
    ;;
  scan)
    for f in "$UPSTREAM" "$OVERSHOOT"; do
      for np in 5e9 1e10 2.5e10 5e10 1e11 2e11; do
        for ibs in 0 1; do
          for seed in $SEEDS; do
            submit "v22_ibs_${np}_ibs$ibs" \
                   "$(common "$f"),IBS=$ibs,INTENSITY=$np,SEED=$seed"
          done
        done
      done
    done
    ;;
  *) echo "unknown study: $STUDY"; exit 1 ;;
esac
