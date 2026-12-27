#!/bin/bash
# ============================================================================
# v22 RF-frequency campaign — submits submit_tmci.sh jobs at 800 / 650 / 600 MHz.
# Fixed RF voltage, matched bunch, RF-cavity wake scaled geometrically (same_gradient).
#
#   bash submit_rf_campaign.sh pilot     # 2 short jobs on flash (600 MHz) — run first
#   bash submit_rf_campaign.sh tmci      # pure TMCI calibration: 3 freq x 6 Np, 15k turns
#   bash submit_rf_campaign.sh mw        # microwave: 3 freq x 6 Np, 10k turns, no moments
#   DRY_RUN=1 bash submit_rf_campaign.sh tmci   # print the submit commands only
#   REPEAT=3 bash submit_rf_campaign.sh tmci     # 3 jobs per point, each with its own recorded seed
#
# Runs on a compute site, in a clone deployed with tools/site.sh (the site is in sites/.site).
#
# Matched sigma_z at 20 GeV, 64.25 MV (rf_scaling.operating_points): 3.943 / 4.374 / 4.553 mm
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"
: "${WAKE_DZ:?WAKE_DZ, the wake and damper slice width [m], is required}"

STUDY=${1:?usage: submit_rf_campaign.sh pilot|tmci|mw}
VARIANT=${VARIANT:-same_gradient}
REPEAT=${REPEAT:-1}   # jobs per point; run_simulation.py draws and records each job's seed
sigmaz() { case $1 in 800e6) echo 3.943e-3;; 650e6) echo 4.374e-3;; 600e6) echo 4.553e-3;; esac; }
wake()   { case $1 in 800e6) echo _inputs/wake_scaled/heb_wake_rf800_ref.csv;;
                      *)     echo _inputs/wake_scaled/heb_wake_rf${1%e6}_${VARIANT}.csv;; esac; }
FREQS=(800e6 650e6 600e6)

submit() {   # $1 = xsh-submit options, $2 = job parameters (comma-separated KEY=VALUE)
    local cmd="../tools/xsh-submit $1 submit_tmci.sh ${2//,/ } WAKE_DZ=$WAKE_DZ"
    if [ "${DRY_RUN:-0}" = "1" ]; then echo "$cmd"; else echo "$cmd"; eval "$cmd"; fi
}

common() {   # $1 = freq
    echo "RF_FREQ=$1,SIGMAZ=$(sigmaz $1),WAKEFILE=$(wake $1),BUNCH=matched,MODE=z"
}

case "$STUDY" in
  pilot)
    # one TMCI-style and one microwave-style job, few turns, small bunch
    submit "--test --time 01:00:00 --mem 32G --name v22_pilot_tmci" \
           "$(common 600e6),INTENSITY=1e11,WAKE=1,IBS=0,DAMPER=0,CHROMA=0,TURNS=200,PARTICLES=20000,MOMENTS=1,COMPUTE_TUNES=1,AUTO_RESUBMIT=0"
    submit "--test --time 01:00:00 --mem 32G --name v22_pilot_mw" \
           "$(common 600e6),INTENSITY=2.5e10,WAKE=1,IBS=0,DAMPER=0,CHROMA=1,TURNS=200,PARTICLES=20000,MOMENTS=0,COMPUTE_TUNES=0,AUTO_RESUBMIT=0"
    ;;
  tmci)
    # pure TMCI: wake only, Q' = 0 (Q'' kept), no damper, no IBS
    for f in "${FREQS[@]}"; do
      for np in 5e10 1e11 1.4e11 1.8e11 2.5e11 3.5e11; do
        for _ in $(seq "$REPEAT"); do submit "--name v22_tmci_${f%e6}" \
               "$(common $f),INTENSITY=$np,WAKE=1,IBS=0,DAMPER=0,CHROMA=0,TURNS=15000,PARTICLES=1000000,MOMENTS=1,COMPUTE_TUNES=1"; done
      done
    done
    ;;
  mw)
    # microwave: watch sigma_delta / sigma_z vs Np; transverse diagnostics off (cheap)
    for f in "${FREQS[@]}"; do
      for np in 2.5e9 5e9 1e10 1.5e10 2.5e10 4e10; do
        for _ in $(seq "$REPEAT"); do submit "--name v22_mw_${f%e6}" \
               "$(common $f),INTENSITY=$np,WAKE=1,IBS=0,DAMPER=0,CHROMA=1,TURNS=10000,PARTICLES=1000000,MOMENTS=0,COMPUTE_TUNES=0"; done
      done
    done
    ;;
  *) echo "unknown study: $STUDY"; exit 1 ;;
esac
