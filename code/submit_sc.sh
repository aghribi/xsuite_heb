#!/bin/bash
# XSH name=sc_v21 time=01-00:00:00 ntasks=4 cpus=8 mem=64G signal=B:USR1@300

# ============================================================================
# FCCee Collective Effects — Space charge + interplay (v21)
# Fixed injection energy, Z mode, 60 000 turns, lattice origin
# SC requires origin=lattice (incompatible with map)
# Focus: SC-induced tune spread, tune footprint, Montague detuning
#
# Physics matrix:
#   SR+SC                : WAKE=0 IBS=0 SC=1
#   SR+Wake+SC           : WAKE=1 IBS=0 SC=1
#   SR+IBS+SC            : WAKE=0 IBS=1 SC=1
#   SR+Wake+IBS+SC       : WAKE=1 IBS=1 SC=1  (full interplay)
#   SR only (reference)  : WAKE=0 IBS=0 SC=0
#
# Launch matrix:
#   for W in 0 1; do for I in 0 1; do
#     tools/xsh-submit code/submit_sc.sh WAKE=$W IBS=$I SC=1
#   done; done
#   tools/xsh-submit code/submit_sc.sh WAKE=0 IBS=0 SC=0  # SC-off reference
#
# Resume:
#   tools/xsh-submit code/submit_sc.sh RESUME=<exp_id>
# ============================================================================

source _job_env.sh || exit 3

WAKE=${WAKE:-1}
IBS=${IBS:-1}
DAMPER=${DAMPER:-0}
SC=${SC:-1}
PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-60000}
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
RESUME=${RESUME:-}
SEED=${SEED:-}                 # random seed of the run; empty = drawn by run_simulation.py and recorded
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}

CHECKPOINT_INTERVAL=${CHECKPOINT_INTERVAL:-7200}   # seconds between checkpoints

echo "========================================================================"
echo "Job ID: $XSH_JOB_ID  Node: $(hostname)  Start: $(date)"
echo "Scenario: interplay+SC  Wake=$WAKE IBS=$IBS SC=$SC"
echo "========================================================================"

RSB_SCRIPT="submit_sc.sh"
source _resubmit_lib.sh
rsb_install_trap

if [ -n "$RESUME" ]; then
    mpirun -n $XSH_NTASKS python run_simulation.py \
        --resume "$RESUME" --comp $XSH_SITE --checkpoint-interval $CHECKPOINT_INTERVAL &
else
    mpirun -n $XSH_NTASKS python run_simulation.py \
        --scenario interplay \
        --wake $WAKE --ibs $IBS --damper $DAMPER ${WAKE_DZ:+--wake_dz $WAKE_DZ} \
        --space_charge $SC \
        --particles $PARTICLES --turns $TURNS \
        --mode $MODE --kernel $KERNEL --comp $XSH_SITE ${SEED:+--seed $SEED} \
        --checkpoint-interval $CHECKPOINT_INTERVAL &
fi

SRUN_PID=$!
rsb_wait "$SRUN_PID"        # sets EXIT_CODE; survives the USR1 trap interrupting wait

echo "Job ended exit=$EXIT_CODE at $(date)"

rsb_finalize               # resubmit if Python self-interrupted (USR1 path already handled live)

exit $EXIT_CODE
