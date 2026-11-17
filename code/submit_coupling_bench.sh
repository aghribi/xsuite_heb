#!/bin/bash
# ============================================================================
# V23 step 2 benchmark (V23_PLAN.md): vertical equilibrium from the table
# coupling, SR only (wake, damper, IBS, jitter off), seeds 1, 2, 3.
#
#   bash submit_coupling_bench.sh map       # M1 hold4s cycle, M2 cycle, M3 20 GeV flat
#   bash submit_coupling_bench.sh lattice   # L1 hold4s cycle
#   bash submit_coupling_bench.sh noise     # M3 at 2e4 and 5e4 particles
#   DRY_RUN=1 ... prints the submit commands only
#
# Sizes from the step 1 runs on CC (same code path, IBS on): map ramp
# 0.3 s/turn at 2e5 particles on 4x8 CPUs, lattice 2.7 s/turn at 2e4
# particles on 4x28 CPUs (L1 about 19 h). Longer runs resume by resubmit.
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"

SEEDS="1 2 3"
HOLD=_inputs/cycle_Z_v261_hold4s.pickle
CYCLE=_inputs/cycle_Z_v261.pickle
# M3: 15 emittance damping times in y at 20 GeV (4.61 s, Twiss of the V26.1 lattice)
FLAT_TURNS=230000
M="--ntasks 4 --cpus 8 --mem 64G"
L="--ntasks 4 --cpus 28 --mem 64G"
SR_ONLY="WAKE=0 IBS=0 DAMPER=0"

turns() {   # last turn of a cycle file
    python3 -c "import pickle, sys; print(len(pickle.load(open(sys.argv[1], 'rb'))['turn']['turn_ramp']) - 1)" "$1"
}

submit() {   # $1 = xsh-submit options, $2 = job name, $3 = script, then job parameters
    local cmd="../tools/xsh-submit $1 --name $2 $3 ${*:4}"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

case "${1:?usage: submit_coupling_bench.sh map|lattice|noise}" in
  map)
    for seed in $SEEDS; do
      submit "$M --time 06:00:00" v23_cpl_M1 submit_ramp.sh $SR_ONLY ORIGIN=map JITTER_L=0 JITTER_T=0 \
             RAMP_FILE=$HOLD TURNS=$(turns $HOLD) PARTICLES=200000 SEED=$seed
      submit "$M --time 06:00:00" v23_cpl_M2 submit_ramp.sh $SR_ONLY ORIGIN=map JITTER_L=0 JITTER_T=0 \
             RAMP_FILE=$CYCLE TURNS=$(turns $CYCLE) PARTICLES=200000 SEED=$seed
      submit "$M --time 1-00:00:00" v23_cpl_M3 submit_tmci.sh $SR_ONLY ORIGIN=map CHROMA=1 MOMENTS=0 \
             COMPUTE_TUNES=0 TURNS=$FLAT_TURNS PARTICLES=200000 SEED=$seed
    done
    ;;
  noise)
    for seed in $SEEDS; do
      for n in 20000 50000; do
        submit "$M --time 06:00:00" v23_cpl_M3n submit_tmci.sh $SR_ONLY ORIGIN=map CHROMA=1 MOMENTS=0 \
               COMPUTE_TUNES=0 TURNS=$FLAT_TURNS PARTICLES=$n SEED=$seed
      done
    done
    ;;
  lattice)
    for seed in $SEEDS; do
      submit "$L --time 1-00:00:00" v23_cpl_L1 submit_ramp.sh $SR_ONLY ORIGIN=lattice JITTER_L=0 JITTER_T=0 \
             RAMP_FILE=$HOLD TURNS=$(turns $HOLD) PARTICLES=20000 SEED=$seed
    done
    ;;
  *) echo "unknown study: $1"; exit 1 ;;
esac
