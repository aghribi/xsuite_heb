#!/bin/bash
# ============================================================================
# V23 step 10 study 1 (V23_PLAN.md): IBS emittance growth through the Z
# cycle, SR and IBS only, wake off, flat top held 4 s, matched bunch.
# Submits submit_ramp.sh jobs.
#
#   bash submit_ibs_ramp.sh pilot       # map, V26.1 cycle, 2.5e10, IBS 0 / 1, seed 1: cost
#   bash submit_ibs_ramp.sh scan        # map, both cycles: IBS at six N, SR only once, seeds 1-3
#   bash submit_ibs_ramp.sh lat_smoke   # lattice and map, 4 turns, test partition
#   bash submit_ibs_ramp.sh lat         # lattice check: 1e11, V26.1 cycle, lattice seeds 1-3, map 1-12
#   bash submit_ibs_ramp.sh lat_sr      # the same, IBS off (SR-only reference of the lattice check)
#   DRY_RUN=1 ... prints the submit commands only
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"

here="$(cd .. && pwd)"
SEEDS="1 2 3"    # the same in every case: IBS on and off are compared seed by seed
UPSTREAM=_inputs/cycle_Z_v261_hold4s.pickle
OVERSHOOT=_inputs/cycle_Z_overshoot_no_wigglers_v261c_hold4s.pickle
# last turn of each file (make_cycle_v261.py prints n_turns)
turns() { case $1 in "$UPSTREAM") echo 25286;; "$OVERSHOOT") echo 25261;; esac; }
RUN="WAKE=0 DAMPER=0 CHROMA=1 BUNCH=matched JITTER_L=0 JITTER_T=0 GAUSSIAN_NOISE=1"
# Pilot 3476048-49: IBS 2 h 12 min, SR only 32 min, 18.3 GB peak, on 4 x 8
# MAP_TIME: longer on a site without a measured pilot, so that no run resumes
MAP="--ntasks 4 --cpus 8 --mem 32G --time ${MAP_TIME:-03:30:00} --name v23_ibsr_map"
# Lattice check, 20000 particles as step 7 rung 5 (35 to 37 h with wake);
# the IBS kick adds to it, AUTO_RESUBMIT resumes past the wall time.
LATTICE="--ntasks 4 --cpus 28 --mem 64G --time 1-21:00:00 --name v23_ibsr_lat"
MAP_LAT="--ntasks 1 --cpus 4 --mem 16G --time 04:00:00 --name v23_ibsr_maplat"

submit() {   # $1 = xsh-submit options, then job parameters
    local cmd="$here/tools/xsh-submit $1 $here/code/submit_ramp.sh ${*:2}"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

common() { echo "$RUN RAMP_FILE=$1 TURNS=$(turns "$1")"; }

case "${1:?usage: submit_ibs_ramp.sh pilot|scan|lat_smoke|lat|lat_sr}" in
  pilot)
    for ibs in 0 1; do
      submit "$MAP" ORIGIN=map $(common $UPSTREAM) PARTICLES=200000 IBS=$ibs \
             INTENSITY=2.5e10 SEED=1 AUTO_RESUBMIT=0
    done
    ;;
  scan)
    for f in $UPSTREAM $OVERSHOOT; do
      for seed in $SEEDS; do
        submit "$MAP" ORIGIN=map $(common $f) PARTICLES=200000 IBS=0 SEED=$seed
        for np in 5e9 1e10 2.5e10 5e10 1e11 2e11; do
          submit "$MAP" ORIGIN=map $(common $f) PARTICLES=200000 IBS=1 \
                 INTENSITY=$np SEED=$seed
        done
      done
    done
    ;;
  lat_smoke)
    submit "--test --ntasks 1 --cpus 28 --mem 32G --time 00:30:00 --name v23_ibsr_lats" \
        ORIGIN=lattice $RUN RAMP_FILE=$UPSTREAM TURNS=4 PARTICLES=20000 IBS=1 \
        INTENSITY=1e11 SEED=1 AUTO_RESUBMIT=0
    submit "--test ${MAP_LAT/04:00:00/00:30:00}" ORIGIN=map $RUN RAMP_FILE=$UPSTREAM \
        TURNS=4 PARTICLES=20000 IBS=1 INTENSITY=1e11 SEED=1 AUTO_RESUBMIT=0
    ;;
  lat|lat_sr)
    ibs=1; [ "$1" = lat_sr ] && ibs=0
    for seed in $(seq 1 12); do
      case " $SEEDS " in *" $seed "*)
        submit "$LATTICE" ORIGIN=lattice $(common $UPSTREAM) PARTICLES=20000 IBS=$ibs \
               INTENSITY=1e11 SEED=$seed ;;
      esac
      submit "$MAP_LAT" ORIGIN=map $(common $UPSTREAM) PARTICLES=20000 IBS=$ibs \
             INTENSITY=1e11 SEED=$seed
    done
    ;;
  *) echo "unknown study: $1"; exit 1 ;;
esac
