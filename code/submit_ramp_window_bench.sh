#!/bin/bash
# ============================================================================
# V23 step 7 benchmark B7b (V23_PLAN.md) on a compute site: bunch through
# the hold4s cycle with the wake, lattice and map, wake window and flat top.
#
#   bash submit_ramp_window_bench.sh n25     # 2.5e10, lattice and map
#   bash submit_ramp_window_bench.sh n100map # 1e11, map only
#   bash submit_ramp_window_bench.sh n100lat # 1e11, lattice (after review)
#   bash submit_ramp_window_bench.sh b7d     # 1e11, map, wider window, 4700 turns
#   bash submit_ramp_window_bench.sh b7e     # SR only (no wake), quantum on and off
#   bash submit_ramp_window_bench.sh r5[_smoke]  # step 7 rung 5: n25, map seeds 1-12
#   bash submit_ramp_window_bench.sh toy_pilot   # toy ring lattice 200 turns, map 1000
#   TOY_TIME=.. TOY_MAP_TIME=.. bash submit_ramp_window_bench.sh toy_r1  # rung 1
#   TOY_TIME=.. TOY_MAP_TIME=.. bash submit_ramp_window_bench.sh toy_r1_q0  # quantum off
#   bash submit_ramp_window_bench.sh toy_r2_smoke  # rung 2 smoke: map, 300 turns
#   R2_TURNS=.. TOY_TIME=.. TOY_MAP_TIME=.. bash submit_ramp_window_bench.sh toy_r2  # rung 2
#   bash submit_ramp_window_bench.sh ext_f   # rung F: booster at 45.6 GeV fixed, wake off
#   bash submit_ramp_window_bench.sh ext_f_q0  # rung F with quantum excitation off
#   bash submit_ramp_window_bench.sh w_r3_smoke  # rung 3 smoke: 4 turns, debug queue
#   bash submit_ramp_window_bench.sh w_r3    # rung 3: booster at W extraction (120 GeV)
#   bash submit_ramp_window_bench.sh w_r3t[_smoke]  # rung 3, lattice tapered
#   DRY_RUN=1 ... prints the submit commands only
#
# Lattice wall time from the pilot (job 3402914): 4.3 s per turn on 4 x 28
# cores, about 30 h for the cycle; requested 1.5 times that. Map: step 6
# map runs (50000 particles, 1024 turns, 12 to 15 min on 1 x 4) scaled to
# 20000 particles and the cycle, about 2.5 h; requested 4 h.
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"

here="$(cd .. && pwd)"
SEEDS="1 2 3"
RUN="RAMP_FILE=_inputs/cycle_Z_v261_hold4s.pickle TURNS=25286 WAKE=1 IBS=0 \
DAMPER=0 CHROMA=1 BUNCH=matched PARTICLES=20000 GAUSSIAN_NOISE=1 WAKE_DZ=157.7e-6"
# WAKE_DZ: 0.04 sigma_z at 3.943 mm, the v23.9.5 default width (1000 slices over +-20 sigma_z)
MAP="--ntasks 1 --cpus 4 --mem 16G --time 04:00:00 --name v23_b7b_map"
LATTICE="--ntasks 4 --cpus 28 --mem 64G --time 1-21:00:00 --name v23_b7b_lat"

TOY="OPTICS_FILE=_inputs/toy_ring.json PARAM_FILE=_inputs/toy_parameter_table.json MODE=toy \
WAKE=0 IBS=0 DAMPER=0 CHROMA=1 MOMENTS=0 COMPUTE_TUNES=0 PARTICLES=20000 CHUNK_SIZE=100 \
AUTO_RESUBMIT=0"
TOY_LAT="--ntasks 4 --cpus 28 --mem 64G --name v23_toy_lat"
TOY_MAP="--ntasks 1 --cpus 4 --mem 16G --time 01:30:00 --name v23_toy_map"   # step 6 map: 50000 x 1024 turns in 8 to 20 min
EXT="ENERGY_POINT=extraction WAKE=0 IBS=0 DAMPER=0 CHROMA=1 MOMENTS=0 COMPUTE_TUNES=0 PARTICLES=20000 \
CHUNK_SIZE=100 TURNS=4000"

submit() {   # $1 = xsh-submit options, then job parameters
    local cmd="$here/tools/xsh-submit $1 $here/code/${JOB:-submit_ramp.sh} ${*:2}"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

case "${1:?usage: submit_ramp_window_bench.sh n25|n100map|n100lat|b7d|b7e|r5_smoke|r5|ext_f|ext_f_q0|toy_pilot|toy_r1|toy_r1_q0|toy_r2_smoke|toy_r2|w_r3_smoke|w_r3|w_r3t_smoke|w_r3t}" in
  ext_f|ext_f_q0)
    q=1; [ "$1" = ext_f_q0 ] && q=0
    for b in matched unmatched; do for seed in $SEEDS; do
      JOB=submit_tmci.sh submit "--ntasks 4 --cpus 28 --mem 64G --time 09:00:00 --name v23_${1/_/}_lat" ORIGIN=lattice $EXT GAUSSIAN_NOISE=$q BUNCH=$b SEED=$seed
      JOB=submit_tmci.sh submit "--ntasks 1 --cpus 4 --mem 16G --time 01:30:00 --name v23_${1/_/}_map" ORIGIN=map $EXT GAUSSIAN_NOISE=$q BUNCH=$b SEED=$seed
    done; done
    ;;
  w_r3_smoke|w_r3|w_r3t_smoke|w_r3t)
    # Rung 3: tau_x 141 turns at 120 GeV; 2000 turns, last 1000 judged.
    # w_r3t: lattice tapered (--taper 1), as the rung 3 design.
    t=${1%_smoke}; t=${t#w_}
    r3="${EXT/TURNS=4000/TURNS=2000} MODE=w GAUSSIAN_NOISE=1 BUNCH=matched"
    [ "$t" = r3t ] && r3="$r3 TAPER=1"
    if [ "$1" != "${1%_smoke}" ]; then
      JOB=submit_tmci.sh submit "--test --ntasks 1 --cpus 28 --mem 32G --time 00:30:00 --name v23_w${t}s_lat" ORIGIN=lattice ${r3/TURNS=2000/TURNS=4} SEED=1
      JOB=submit_tmci.sh submit "--test --ntasks 1 --cpus 4 --mem 16G --time 00:30:00 --name v23_w${t}s_map" ORIGIN=map ${r3/TURNS=2000/TURNS=4} SEED=1
    else
      for seed in 1 2 3 4 5; do
        JOB=submit_tmci.sh submit "--ntasks 4 --cpus 28 --mem 64G --time 04:15:00 --name v23_w${t}_lat" ORIGIN=lattice $r3 SEED=$seed
        JOB=submit_tmci.sh submit "--ntasks 1 --cpus 4 --mem 16G --time 01:00:00 --name v23_w${t}_map" ORIGIN=map $r3 SEED=$seed
      done
    fi
    ;;
  toy_pilot)
    JOB=submit_tmci.sh submit "$TOY_LAT --test --time 00:30:00" ORIGIN=lattice $TOY BUNCH=unmatched TURNS=200 SEED=1
    JOB=submit_tmci.sh submit "${TOY_MAP/01:30:00/00:30:00} --test" ORIGIN=map $TOY BUNCH=unmatched TURNS=1000 SEED=1
    ;;
  toy_r1|toy_r1_q0)
    # 5 tau_x (3171 turns, toy table) for the transverse equilibrium;
    # q0: quantum excitation off, seeds 1 to 3
    q=1; seeds="1 2 3 4 5"; tag=v23_toy
    [ "$1" = toy_r1_q0 ] && q=0 && seeds="1 2 3" && tag=v23_toyq0
    map="${TOY_MAP/v23_toy/$tag}"
    for b in matched unmatched; do for seed in $seeds; do
      JOB=submit_tmci.sh submit "${TOY_LAT/v23_toy/$tag} --time ${TOY_TIME:?set from the pilot}" ORIGIN=lattice $TOY GAUSSIAN_NOISE=$q BUNCH=$b TURNS=15856 SEED=$seed
      JOB=submit_tmci.sh submit "${map/01:30:00/${TOY_MAP_TIME:?set from the pilot}}" ORIGIN=map $TOY GAUSSIAN_NOISE=$q BUNCH=$b TURNS=15856 SEED=$seed
    done; done
    ;;
  toy_r2_smoke|toy_r2)
    # Rung 2: toy cycle 2.19 to 5 GeV (make_ramp_cycle.py), matched
    r2="${TOY/toy_parameter_table/toy_ramp_parameter_table} \
RAMP_FILE=_inputs/cycle_toy_ramp.pickle BUNCH=matched"
    if [ "$1" = toy_r2_smoke ]; then
      submit "${TOY_MAP/01:30:00/00:30:00} --test" ORIGIN=map $r2 TURNS=300 SEED=1
    else
      turns=${R2_TURNS:?cycle turns - 1, from make_ramp_cycle.py}
      for seed in 1 2 3 4 5; do
        submit "${TOY_LAT/v23_toy/v23_toyr2} --time ${TOY_TIME:?set from rung 1}" ORIGIN=lattice $r2 TURNS=$turns SEED=$seed
        map="${TOY_MAP/v23_toy/v23_toyr2}"
        submit "${map/01:30:00/${TOY_MAP_TIME:?set from rung 1}}" ORIGIN=map $r2 TURNS=$turns SEED=$seed
      done
    fi
    ;;
  n25)
    for seed in $SEEDS; do
      submit "$LATTICE" ORIGIN=lattice $RUN INTENSITY=2.5e10 SEED=$seed
      submit "$MAP" ORIGIN=map $RUN INTENSITY=2.5e10 SEED=$seed
    done
    ;;
  r5_smoke)
    submit "--test --ntasks 1 --cpus 28 --mem 32G --time 00:30:00 --name v23_r5s_lat" \
        ORIGIN=lattice ${RUN/TURNS=25286/TURNS=4} INTENSITY=2.5e10 AUTO_RESUBMIT=0 SEED=1
    map="${MAP/04:00:00/00:30:00}"
    submit "--test ${map/v23_b7b/v23_r5s}" ORIGIN=map ${RUN/TURNS=25286/TURNS=4} \
        INTENSITY=2.5e10 AUTO_RESUBMIT=0 SEED=1
    ;;
  r5)
    # Rung 5: n25 with Welch on run means; map seeds are cheap.
    for seed in $(seq 1 12); do
      case " $SEEDS " in *" $seed "*)
        submit "${LATTICE/v23_b7b/v23_r5}" ORIGIN=lattice $RUN INTENSITY=2.5e10 SEED=$seed ;;
      esac
      submit "${MAP/v23_b7b/v23_r5}" ORIGIN=map $RUN INTENSITY=2.5e10 SEED=$seed
    done
    ;;
  n100map)
    for seed in $SEEDS; do
      submit "$MAP" ORIGIN=map $RUN INTENSITY=1e11 SEED=$seed
    done
    ;;
  b7d)
    for seed in $SEEDS; do
      submit "$MAP" ORIGIN=map ${RUN/TURNS=25286/TURNS=4700} INTENSITY=1e11 \
             WAKE_WINDOW=15 SEED=$seed  # was WAKE_MARGIN=1.0 (about 15 sigma_z), 750 slices
    done
    ;;
  b7e)
    # Lattice without wake: 5.1 s per turn on 4 x 28 cores, as with the
    # wake (B7e jobs 3406668-679), so the B7b request.
    sr="${RUN/WAKE=1/WAKE=0}"
    sr="${sr/GAUSSIAN_NOISE=1/}"
    lat="$LATTICE"
    for q in 1 0; do
      for seed in $SEEDS; do
        submit "${lat/v23_b7b_lat/v23_b7e_lat}" ORIGIN=lattice $sr GAUSSIAN_NOISE=$q \
               INTENSITY=2.5e10 SEED=$seed
        submit "${MAP/v23_b7b_map/v23_b7e_map}" ORIGIN=map $sr GAUSSIAN_NOISE=$q \
               INTENSITY=2.5e10 SEED=$seed
      done
    done
    ;;
  n100lat)
    for seed in $SEEDS; do
      submit "$LATTICE" ORIGIN=lattice $RUN INTENSITY=1e11 SEED=$seed
    done
    ;;
esac
