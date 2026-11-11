#!/bin/bash
# ============================================================================
# V23 step 1 benchmark (V23_PLAN.md): resume and run integrity, 4 ranks,
# seed 1, SR and IBS through the hold4s cycle. Submits bench_resume.sh jobs.
#
#   bash submit_resume_bench.sh runs          # (a) to (d), map (M) and lattice (L); (g) and (h)/(i), map
#   RESUME=<exp_id of M (a)> bash submit_resume_bench.sh completed   # (e), once M (a) has completed
#   RESUME=<exp_id of (g)> bash submit_resume_bench.sh truncated     # (g), checkpoint.npz cut by hand
#   DRY_RUN=1 ... prints the submit commands only
#
# Sizes from the v22.37 runs on CC: map ramp 0.24 s/turn at 2e5 particles on
# 4x8 CPUs, lattice 2.7 s/turn at 2e4 particles on 4x28 CPUs: about 30 min each.
# ============================================================================
set -euo pipefail
cd "$(dirname "$0")"

M="--ntasks 4 --cpus 8 --mem 64G"
M_RUN="ORIGIN=map PARTICLES=200000 TURNS=8000"
L="--ntasks 4 --cpus 28 --mem 64G"
L_RUN="ORIGIN=lattice PARTICLES=20000 TURNS=600"

submit() {   # $1 = xsh-submit options, $2 = job name, then job parameters
    local cmd="../tools/xsh-submit $1 --name $2 bench_resume.sh ${*:3}"
    echo "$cmd"
    if [ "${DRY_RUN:-0}" != "1" ]; then eval "$cmd"; fi
}

case "${1:?usage: submit_resume_bench.sh runs|completed|truncated}" in
  runs)
    submit "$M --time 02:00:00" v23_rb_M_a "$M_RUN"
    submit "$M --time 02:00:00" v23_rb_M_b "$M_RUN" KILL_AT=2000
    submit "$M --time 00:40:00" v23_rb_M_c "$M_RUN"
    submit "$M --time 02:00:00" v23_rb_M_d "$M_RUN" KILL_AT=2000,5000
    submit "$L --time 04:00:00" v23_rb_L_a "$L_RUN"
    submit "$L --time 04:00:00" v23_rb_L_b "$L_RUN" KILL_AT=200
    submit "$L --time 00:50:00" v23_rb_L_c "$L_RUN"
    submit "$L --time 04:00:00" v23_rb_L_d "$L_RUN" KILL_AT=200,400
    submit "$M --time 02:00:00" v23_rb_M_g "$M_RUN" KILL_AT=2000 AUTO_RESUBMIT=0
    submit "$M --time 02:00:00" v23_rb_M_h "$M_RUN" FAULT=2:100   # before the first checkpoint: (h) and (i)
    ;;
  completed)
    submit "$M --time 02:00:00" v23_rb_M_e "RESUME=${RESUME:?set RESUME}"
    ;;
  truncated)
    submit "$M --time 02:00:00" v23_rb_M_g2 "RESUME=${RESUME:?set RESUME}" AUTO_RESUBMIT=0
    ;;
  *) echo "unknown study: $1"; exit 1 ;;
esac
