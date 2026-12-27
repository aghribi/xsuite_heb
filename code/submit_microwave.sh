#!/bin/bash
# ============================================================================
# V23 step 10 study 2 (V23_PLAN.md): longitudinal microwave threshold at
# 20 GeV, map, RF 600 / 650 / 800 MHz at Q' 2, and 800 MHz at Q' 0.
# Injected bunch over the 20 GeV plateau of the Z cycles.
# Wake on (all columns), SR with quantum excitation; IBS, damper, space
# charge and jitter off. Submits submit_tmci.sh jobs.
#
#   bash submit_microwave.sh conv   # convergence, 800 MHz, N 3e10 seed 1, and the
#                                   # 800 MHz wake-off runs (seeds 1-3), 20000 turns
#   bash submit_microwave.sh scan   # main grid and Q' arm, without the conv wake-off runs
#   bash submit_microwave.sh fine   # burst points between 4e10 and 7e10, wake on only
#   DRY_RUN=1 ... prints the submit commands only
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"

here="$(cd .. && pwd)"
SEEDS="1 2 3"
FREQS="800e6 650e6 600e6"
GRID="1e9 2e9 5e9 1e10 2e10 3e10 4e10 5e10 7e10 1e11"
FINE="4.5e10 5.5e10 6e10 6.5e10"   # regime 2 (V23_PLAN.md study 2)
# 20 GeV plateau of both hold4s cycles (energy above 20 GeV from turn 9281)
PLATEAU=9281
PARTICLES=${PARTICLES:-1000000}    # scan settings; changed only by the convergence result
# slice width sigma_z / 100: 2000 slices over +-10 sigma_z (500 not converged, V23_PLAN.md
# study 2 checks)
# matched sigma_z at 20 GeV, 64.25 MV (rf_scaling.operating_points)
sigmaz() { case $1 in 800e6) echo 3.943e-3;; 650e6) echo 4.374e-3;; 600e6) echo 4.553e-3;; esac; }
wake()   { case $1 in 800e6) echo _inputs/wake_scaled/heb_wake_rf800_ref.csv;;
                      *)     echo _inputs/wake_scaled/heb_wake_rf${1%e6}_same_gradient.csv;; esac; }
# KERNEL=cpu: omp doubles the memory at the same CPU time (CC 575957-58)
RUN="ORIGIN=map MODE=z BUNCH=matched IBS=0 DAMPER=0 JITTER_T=0 GAUSSIAN_NOISE=1 MOMENTS=0 COMPUTE_TUNES=0 KERNEL=cpu"
# TIME: long enough that no run resumes (a resume refuses a newer clone commit)
# 1e6, 9281 turns, cpu kernel, 2000 slices: 1 h 09, 29 GiB (CC 664661)
JOB="--ntasks 4 --cpus 8 --mem ${MEM:-48G} --time ${TIME:-08:00:00}"

submit() {   # $1 = xsh-submit options, then job parameters
    local cmd="$here/tools/xsh-submit $1 $here/code/submit_tmci.sh ${*:2}"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

rf() { echo "RF_FREQ=$1 SIGMAZ=$(sigmaz $1) WAKEFILE=$(wake $1)"; }
# width of N slices over +-10 sigma_z, the window of the study 2 runs
dz() { awk -v s="$(sigmaz $1)" -v n="$2" 'BEGIN { printf "%.6g", 20 * s / n }'; }

case "${1:?usage: submit_microwave.sh conv|scan}" in
  conv)
    c="$RUN $(rf 800e6) CHROMA=1 WAKE=1 INTENSITY=3e10 SEED=1"
    submit "$JOB --name v23_mw_conv" $c PARTICLES=250000 WAKE_DZ=$(dz 800e6 500) TURNS=10000
    submit "$JOB --name v23_mw_conv" $c PARTICLES=1000000 WAKE_DZ=$(dz 800e6 500) TURNS=20000
    # 150G: the CC normal QOS refuses 160G
    submit "${JOB/--mem ${MEM:-48G}/--mem 150G} --name v23_mw_conv" $c PARTICLES=4000000 WAKE_DZ=$(dz 800e6 500) TURNS=10000
    submit "$JOB --name v23_mw_conv" $c PARTICLES=1000000 WAKE_DZ=$(dz 800e6 250) TURNS=10000
    submit "$JOB --name v23_mw_conv" $c PARTICLES=1000000 WAKE_DZ=$(dz 800e6 1000) TURNS=10000
    for seed in $SEEDS; do   # the 800 MHz N 0 runs of the main grid
      submit "$JOB --name v23_mw_800" $RUN $(rf 800e6) CHROMA=1 WAKE=0 INTENSITY=3e10 \
             PARTICLES=1000000 TURNS=20000 SEED=$seed
    done
    ;;
  scan|fine)
    grid=$GRID; [ $1 = fine ] && grid=$FINE
    for chroma in 1 0; do
      for f in $FREQS; do
        [ $chroma = 0 ] && [ $f != 800e6 ] && continue
        for seed in $SEEDS; do
          [ $1 = scan ] && { [ $chroma = 0 ] || [ $f != 800e6 ]; } && \
            submit "$JOB --name v23_mw_${f%e6}_q$chroma" $RUN $(rf $f) CHROMA=$chroma WAKE=0 \
                   INTENSITY=3e10 PARTICLES=$PARTICLES TURNS=$PLATEAU SEED=$seed
          for np in $grid; do
            submit "$JOB --name v23_mw_${f%e6}_q$chroma" $RUN $(rf $f) CHROMA=$chroma WAKE=1 \
                   INTENSITY=$np PARTICLES=$PARTICLES WAKE_DZ=$(dz $f 2000) TURNS=$PLATEAU SEED=$seed
          done
        done
      done
    done
    ;;
  *) echo "unknown study: $1"; exit 1 ;;
esac
