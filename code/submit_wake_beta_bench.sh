#!/bin/bash
# ============================================================================
# V23 step 6 benchmark (V23_PLAN.md) on a compute site: centroid tunes
# against N, map and lattice, dipolar wake at the local beta.
#
#   bash submit_wake_beta_bench.sh fixed
#   CONTROL_CLONE=<checkout of the code before the fix> \
#       bash submit_wake_beta_bench.sh control
#   bash submit_wake_beta_bench.sh blowup
#   bash submit_wake_beta_bench.sh e1 | e2 | e3 | e4 | e5 | e6 | e7 | e9
#   bash submit_wake_beta_bench.sh e10 | e11_smoke | e11 | a1 | b463
#   DRY_RUN=1 ... prints the submit commands only
#
# fixed: N 0 (wake off), 2.5e9, 5e9, 1e10; control: 1e10 from CONTROL_CLONE;
# blowup: map at 1e11 after the fix (step 4 finding, recorded only).
# e1: map, CHROMA=0, N 0 (wake off), 2.5e9, 5e9, 1e10; e2: map, 1e8, 5e8,
# 1e9; e3: map, CHROMA=0, DETUNING=0, N 0, 1e8, 1e9, 2.5e9, 5e9, 1e10
# e4: map and lattice, emittances x 0.01, N 0, 1e9, 5e9, 1e10; e5: the e4
# map runs, read against the e4 lattice runs; e6: the e5 runs at CHROMA=0
# (follow-up to the FAIL, V23_PLAN.md); e7: the e5 runs on a segmented map,
# cuts at ip_1; ip_1 and ip_8; all eight IPs (E7_CUTS= for a subset).
# e9: the e4 runs, map and lattice, at CHROMA=0 (Q' matched to zero).
# e10: the e9 runs plus, at each N, the run with the longitudinal wake
# only (WAKE_COLUMNS=longitudinal), the reference of r' (KNOWN_ISSUES 35).
# e11: the e10 runs at CHROMA=1 (Q' = 2 test, V23_PLAN.md); e11_smoke:
# 4 turns per origin, all columns at 1e10, test partition.
# a1: the map runs of e11 (Q' = 2) and e10 (Q' = 0) again, KNOWN_ISSUES 36
# fix A1, read against the stored lattice runs (V23_PLAN.md).
# b463: the e11 runs at N 1e9, 2.5e9, 5e9, 1e10 with the 0.4 mm table of
# rf_scaling.py, three arms: map with one wake kick, map and lattice with
# 16 kick points and the RF table at the cavities (KNOWN_ISSUES 46, B46.3).
# Read with bench_wake_beta.py FIXED CONTROL (e10, e11: --reference
# longitudinal).
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"
: "${WAKE_DZ:?WAKE_DZ, the wake and damper slice width [m], is required}"

SEEDS="1 2 3"
RUN="IBS=0 DAMPER=0 CHROMA=1 BUNCH=matched MOMENTS=0 COMPUTE_TUNES=0 \
TURNS=1024 CHUNK_SIZE=128 PARTICLES=50000 JITTER_T=1 JITTER_T_AMPLITUDE=0.1 \
AUTO_RESUBMIT=0"
# Map memory: the monitor guard (KNOWN_ISSUES 43) asks 25 GiB at 5e4
MAP="--ntasks 1 --cpus 4 --mem 32G --time 00:30:00 --name v23_wbeta_map"
MAP_E="--ntasks 1 --cpus 4 --mem 32G --time 01:00:00 --name v23_wbeta_E"
# Lattice time: rung 4 (step 7) ran 2 h 32 to 2 h 49 at 1024 turns
LATTICE="--ntasks 4 --cpus 28 --mem 64G --time 04:30:00 --name v23_wbeta_lat"

submit() {   # $1 = checkout, $2 = xsh-submit options, then job parameters
    local cmd="$1/tools/xsh-submit $2 $1/code/submit_tmci.sh ${*:3} WAKE_DZ=$WAKE_DZ"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

both() {     # $1 = checkout, then job parameters
    submit "$1" "$MAP" ORIGIN=map "${@:2}"
    submit "$1" "$LATTICE" ORIGIN=lattice "${@:2}"
}

here="$(cd .. && pwd)"
case "${1:?usage: submit_wake_beta_bench.sh fixed|control|blowup|e1|...|e7|e9|e10|e11_smoke|e11|a1|b463}" in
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
  e1)
    for seed in $SEEDS; do
      submit "$here" "$MAP_E" ORIGIN=map ${RUN/CHROMA=1/CHROMA=0} WAKE=0 INTENSITY=1e10 SEED=$seed
      for n in 2.5e9 5e9 1e10; do
        submit "$here" "$MAP_E" ORIGIN=map ${RUN/CHROMA=1/CHROMA=0} WAKE=1 INTENSITY=$n SEED=$seed
      done
    done
    ;;
  e2)
    for seed in $SEEDS; do
      for n in 1e8 5e8 1e9; do
        submit "$here" "$MAP_E" ORIGIN=map $RUN WAKE=1 INTENSITY=$n SEED=$seed
      done
    done
    ;;
  e3)
    for seed in $SEEDS; do
      submit "$here" "$MAP_E" ORIGIN=map ${RUN/CHROMA=1/CHROMA=0} DETUNING=0 WAKE=0 INTENSITY=1e10 SEED=$seed
      for n in 1e8 1e9 2.5e9 5e9 1e10; do
        submit "$here" "$MAP_E" ORIGIN=map ${RUN/CHROMA=1/CHROMA=0} DETUNING=0 WAKE=1 INTENSITY=$n SEED=$seed
      done
    done
    ;;
  e4)
    for seed in $SEEDS; do
      for w in "WAKE=0 INTENSITY=1e10" "WAKE=1 INTENSITY=1e9" "WAKE=1 INTENSITY=5e9" "WAKE=1 INTENSITY=1e10"; do
        submit "$here" "$MAP_E" ORIGIN=map $RUN EMIT_SCALE=0.01 $w SEED=$seed
        submit "$here" "$LATTICE" ORIGIN=lattice $RUN EMIT_SCALE=0.01 $w SEED=$seed
      done
    done
    ;;
  e9)
    for seed in $SEEDS; do
      for w in "WAKE=0 INTENSITY=1e10" "WAKE=1 INTENSITY=1e9" "WAKE=1 INTENSITY=5e9" "WAKE=1 INTENSITY=1e10"; do
        submit "$here" "$MAP_E" ORIGIN=map ${RUN/CHROMA=1/CHROMA=0} EMIT_SCALE=0.01 $w SEED=$seed
        submit "$here" "$LATTICE" ORIGIN=lattice ${RUN/CHROMA=1/CHROMA=0} EMIT_SCALE=0.01 $w SEED=$seed
      done
    done
    ;;
  e10)
    for seed in $SEEDS; do
      for w in "WAKE=0 INTENSITY=1e10" "WAKE=1 INTENSITY=1e9" "WAKE=1 INTENSITY=5e9" "WAKE=1 INTENSITY=1e10" \
               "WAKE=1 WAKE_COLUMNS=longitudinal INTENSITY=1e9" "WAKE=1 WAKE_COLUMNS=longitudinal INTENSITY=5e9" \
               "WAKE=1 WAKE_COLUMNS=longitudinal INTENSITY=1e10"; do
        submit "$here" "$MAP_E" ORIGIN=map ${RUN/CHROMA=1/CHROMA=0} EMIT_SCALE=0.01 $w SEED=$seed
        submit "$here" "$LATTICE" ORIGIN=lattice ${RUN/CHROMA=1/CHROMA=0} EMIT_SCALE=0.01 $w SEED=$seed
      done
    done
    ;;
  e11_smoke)
    smoke="${RUN/TURNS=1024 CHUNK_SIZE=128/TURNS=4 CHUNK_SIZE=4}"
    submit "$here" "--test ${MAP_E/01:00:00/00:30:00}" ORIGIN=map $smoke EMIT_SCALE=0.01 \
        WAKE=1 INTENSITY=1e10 SEED=1
    submit "$here" "--test --ntasks 1 --cpus 28 --mem 32G --time 00:30:00 --name v23_wbeta_lat" \
        ORIGIN=lattice $smoke EMIT_SCALE=0.01 WAKE=1 INTENSITY=1e10 SEED=1
    ;;
  e11)
    for seed in $SEEDS; do
      for w in "WAKE=0 INTENSITY=1e10" "WAKE=1 INTENSITY=1e9" "WAKE=1 INTENSITY=5e9" "WAKE=1 INTENSITY=1e10" \
               "WAKE=1 WAKE_COLUMNS=longitudinal INTENSITY=1e9" "WAKE=1 WAKE_COLUMNS=longitudinal INTENSITY=5e9" \
               "WAKE=1 WAKE_COLUMNS=longitudinal INTENSITY=1e10"; do
        submit "$here" "$MAP_E" ORIGIN=map $RUN EMIT_SCALE=0.01 $w SEED=$seed
        submit "$here" "$LATTICE" ORIGIN=lattice $RUN EMIT_SCALE=0.01 $w SEED=$seed
      done
    done
    ;;
  a1)
    for seed in $SEEDS; do
      for w in "WAKE=0 INTENSITY=1e10" "WAKE=1 INTENSITY=1e9" "WAKE=1 INTENSITY=5e9" "WAKE=1 INTENSITY=1e10" \
               "WAKE=1 WAKE_COLUMNS=longitudinal INTENSITY=1e9" "WAKE=1 WAKE_COLUMNS=longitudinal INTENSITY=5e9" \
               "WAKE=1 WAKE_COLUMNS=longitudinal INTENSITY=1e10"; do
        submit "$here" "$MAP_E" ORIGIN=map $RUN EMIT_SCALE=0.01 $w SEED=$seed
        submit "$here" "$MAP_E" ORIGIN=map ${RUN/CHROMA=1/CHROMA=0} EMIT_SCALE=0.01 $w SEED=$seed
      done
    done
    ;;
  b463)
    table="WAKEFILE=_inputs/wake_scaled/heb_wake_rf800_ref.csv"
    kicks="WAKE_KICKS=16 WAKE_LOCAL=_inputs/wake_scaled/heb_wake_rf800_ref_rfonly.csv"
    for seed in $SEEDS; do
      submit "$here" "$MAP_E" ORIGIN=map $RUN EMIT_SCALE=0.01 WAKE=0 INTENSITY=1e10 SEED=$seed
      submit "$here" "$LATTICE" ORIGIN=lattice $RUN EMIT_SCALE=0.01 WAKE=0 INTENSITY=1e10 SEED=$seed
      for n in 1e9 2.5e9 5e9 1e10; do
        for w in "WAKE=1 INTENSITY=$n" "WAKE=1 WAKE_COLUMNS=longitudinal INTENSITY=$n"; do
          submit "$here" "$MAP_E" ORIGIN=map $RUN EMIT_SCALE=0.01 $table $w SEED=$seed
          submit "$here" "$MAP_E" ORIGIN=map $RUN EMIT_SCALE=0.01 $table $kicks $w SEED=$seed
          submit "$here" "$LATTICE" ORIGIN=lattice $RUN EMIT_SCALE=0.01 $table $kicks $w SEED=$seed
        done
      done
    done
    ;;
  e5)
    for seed in $SEEDS; do
      for w in "WAKE=0 INTENSITY=1e10" "WAKE=1 INTENSITY=1e9" "WAKE=1 INTENSITY=5e9" "WAKE=1 INTENSITY=1e10"; do
        submit "$here" "$MAP_E" ORIGIN=map $RUN EMIT_SCALE=0.01 $w SEED=$seed
      done
    done
    ;;
  e6)
    for seed in $SEEDS; do
      for w in "WAKE=0 INTENSITY=1e10" "WAKE=1 INTENSITY=1e9" "WAKE=1 INTENSITY=5e9" "WAKE=1 INTENSITY=1e10"; do
        submit "$here" "$MAP_E" ORIGIN=map ${RUN/CHROMA=1/CHROMA=0} EMIT_SCALE=0.01 $w SEED=$seed
      done
    done
    ;;
  e7)
    for cuts in ${E7_CUTS:-ip_1 ip_1:ip_8 ip_1:ip_2:ip_3:ip_4:ip_5:ip_6:ip_7:ip_8}; do
      for seed in $SEEDS; do
        for w in "WAKE=0 INTENSITY=1e10" "WAKE=1 INTENSITY=1e9" "WAKE=1 INTENSITY=5e9" "WAKE=1 INTENSITY=1e10"; do
          submit "$here" "$MAP_E" ORIGIN=map $RUN EMIT_SCALE=0.01 MAP_CUTS=$cuts $w SEED=$seed
        done
      done
    done
    ;;
esac
