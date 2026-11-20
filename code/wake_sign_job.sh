#!/bin/bash
# XSH name=v23_wsign time=01:00:00 ntasks=1 cpus=1 mem=8G
# ============================================================================
# V23 step 5 part B (V23_PLAN.md): one Haissinski stationarity run of
# bench_wake_sign.py. Job parameters: INPUTS (output_combined.h5 of a
# recorded run, for the map RF), N, SEED, OLD_SIGN (0 or 1), SUBSTEPS.
# Size: 2000 turns, 200000 particles, 10 substeps took 7 min on the laptop.
# ============================================================================
source _job_env.sh || exit 3
out="$XSH_RESULTS/v23_wake_sign"
mkdir -p "$out"
flags=(--substeps "${SUBSTEPS:?}")
[ "${OLD_SIGN:?}" = 1 ] && flags+=(--old-sign)
mpirun -n "$XSH_NTASKS" python bench_wake_sign.py haissinski "${INPUTS:?}" "${N:?}" "${SEED:?}" \
    "$out/n${N}_r${XSH_NTASKS}_s${SEED}_o${OLD_SIGN}_k${SUBSTEPS}_${XSH_JOB_ID}.h5" "${flags[@]}"
