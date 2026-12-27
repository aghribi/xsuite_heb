#!/bin/bash
# XSH name=inpl_v21 time=01-00:00:00 ntasks=4 cpus=8 mem=64G signal=B:USR1@300

# ============================================================================
# FCCee Collective Effects — Interplay study (v21)
# Fixed injection energy, Z mode, 60 000 turns, lattice origin
# Vary: SR / +wake / +IBS / +long.jitter / +trans.jitter / combinations
#
# Physics matrix (suggested parameter sweep):
#   SR only              : WAKE=0 IBS=0 JITTER_L=0 JITTER_T=0
#   SR+Wake              : WAKE=1 IBS=0 JITTER_L=0 JITTER_T=0
#   SR+IBS               : WAKE=0 IBS=1 JITTER_L=0 JITTER_T=0
#   SR+Wake+IBS          : WAKE=1 IBS=1 JITTER_L=0 JITTER_T=0
#   SR+LongJitter        : WAKE=0 IBS=0 JITTER_L=1 JITTER_T=0
#   SR+TransJitter       : WAKE=0 IBS=0 JITTER_L=0 JITTER_T=1
#   SR+Wake+IBS+LongJitt : WAKE=1 IBS=1 JITTER_L=1 JITTER_T=0
#   SR+Wake+IBS+TransJitt: WAKE=1 IBS=1 JITTER_L=0 JITTER_T=1
#   SR+Wake+IBS+Both     : WAKE=1 IBS=1 JITTER_L=1 JITTER_T=1
#
# Launch full matrix:
#   for W in 0 1; do for I in 0 1; do for JL in 0 1; do for JT in 0 1; do
#     tools/xsh-submit code/submit_interplay.sh WAKE=$W IBS=$I JITTER_L=$JL JITTER_T=$JT
#   done; done; done; done
#
# Resume:
#   tools/xsh-submit code/submit_interplay.sh RESUME=<exp_id>
# ============================================================================

source _job_env.sh || exit 3

WAKE=${WAKE:-1}
IBS=${IBS:-1}
DAMPER=${DAMPER:-0}
JITTER_L=${JITTER_L:-0}
JITTER_L_AMP=${JITTER_L_AMP:-1.0}
JITTER_T=${JITTER_T:-0}
JITTER_T_AMP=${JITTER_T_AMP:-1.0}
ORIGIN=${ORIGIN:-}
SPACE_CHARGE=${SPACE_CHARGE:-}
PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-60000}
COMPUTE_TUNES=${COMPUTE_TUNES:-1}  # per-particle NAFF tunes; =0 avoids the numba
                                   # segfault path AND the >2GB stats gathers
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
RESUME=${RESUME:-}
SEED=${SEED:-}                 # random seed of the run; empty = drawn by run_simulation.py and recorded
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}

CHECKPOINT_INTERVAL=${CHECKPOINT_INTERVAL:-7200}   # seconds between checkpoints

echo "========================================================================"
echo "Job ID: $XSH_JOB_ID  Node: $(hostname)  Start: $(date)"
echo "Scenario: interplay  Wake=$WAKE IBS=$IBS JL=$JITTER_L JT=$JITTER_T"
echo "========================================================================"

RSB_SCRIPT="submit_interplay.sh"
source _resubmit_lib.sh
rsb_install_trap

if [ -n "$RESUME" ]; then
    mpirun -n $XSH_NTASKS python run_simulation.py \
        --resume "$RESUME" --comp $XSH_SITE --checkpoint-interval $CHECKPOINT_INTERVAL &
else
    ORIGIN_FLAG=""
    [ -n "$ORIGIN" ] && ORIGIN_FLAG="--origin $ORIGIN"
    SC_FLAG=""
    [ -n "$SPACE_CHARGE" ] && SC_FLAG="--space_charge $SPACE_CHARGE"

    mpirun -n $XSH_NTASKS python run_simulation.py \
        --scenario interplay \
        --wake $WAKE --ibs $IBS --damper $DAMPER ${WAKE_DZ:+--wake_dz $WAKE_DZ} \
        --jitter_l $JITTER_L --jitter_l_amplitude $JITTER_L_AMP \
        --jitter_t $JITTER_T --jitter_t_amplitude $JITTER_T_AMP \
        $ORIGIN_FLAG $SC_FLAG \
        --particles $PARTICLES --turns $TURNS \
        --compute_tunes $COMPUTE_TUNES \
        --mode $MODE --kernel $KERNEL --comp $XSH_SITE ${SEED:+--seed $SEED} \
        --checkpoint-interval $CHECKPOINT_INTERVAL &
fi

SRUN_PID=$!
rsb_wait "$SRUN_PID"        # sets EXIT_CODE; survives the USR1 trap interrupting wait

echo "Job ended exit=$EXIT_CODE at $(date)"

rsb_finalize               # resubmit if Python self-interrupted (USR1 path already handled live)

exit $EXIT_CODE
