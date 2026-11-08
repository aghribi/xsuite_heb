#!/bin/bash
# ============================================================================
# IBS emittance growth through the Z cycle: SR and IBS only, wake off, flat top
# held 4 s (design in V22_PLAN.md). Submits submit_ramp.sh jobs.
#
#   bash submit_ibs_ramp.sh pilot     # short jobs on the test queue: code, cost
#   bash submit_ibs_ramp.sh scan      # both cycles x N, and SR-only references
#   DRY_RUN=1 bash submit_ibs_ramp.sh scan   # print the submit commands only
#   REPEAT=3 is the default: 3 jobs per point, each with its own recorded seed
#
# Runs on a compute site, in a clone deployed with tools/site.sh.
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"

STUDY=${1:?usage: submit_ibs_ramp.sh pilot|scan}
REPEAT=${REPEAT:-3}
UPSTREAM=_inputs/cycle_Z_v261_hold4s.pickle
OVERSHOOT=_inputs/cycle_Z_overshoot_no_wigglers_v261c_hold4s.pickle
# last turn of each file (make_cycle_v261.py prints n_turns)
turns() { case $1 in "$UPSTREAM") echo 25286;; "$OVERSHOOT") echo 25261;; esac; }

submit() {   # $1 = xsh-submit options, $2 = job parameters (comma-separated)
    local cmd="../tools/xsh-submit $1 submit_ramp.sh ${2//,/ }"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

common() { echo "RAMP_FILE=$1,WAKE=0,DAMPER=0,JITTER_L=0,JITTER_T=0"; }

case "$STUDY" in
  pilot)
    for ibs in 0 1; do
      submit "--test --time 01:00:00 --mem 32G --name v22_ibs_pilot" \
             "$(common $UPSTREAM),IBS=$ibs,INTENSITY=2.5e10,TURNS=300,PARTICLES=20000,AUTO_RESUBMIT=0"
    done
    ;;
  scan)
    for f in "$UPSTREAM" "$OVERSHOOT"; do
      for _ in $(seq "$REPEAT"); do
        submit "--name v22_ibs_sr" \
               "$(common "$f"),IBS=0,INTENSITY=2.5e10,TURNS=$(turns "$f")"
      done
      for np in 5e9 1e10 2.5e10 5e10 1e11 2e11; do
        for _ in $(seq "$REPEAT"); do
          submit "--name v22_ibs_${np}" \
                 "$(common "$f"),IBS=1,INTENSITY=$np,TURNS=$(turns "$f")"
        done
      done
    done
    ;;
  *) echo "unknown study: $STUDY"; exit 1 ;;
esac
