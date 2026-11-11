#!/bin/bash
# XSH name=v23_resume time=02:00:00 ntasks=4 cpus=8 mem=64G signal=B:USR1@300
# ============================================================================
# V23 step 1 benchmark job (V23_PLAN.md): SR and IBS through the hold4s cycle,
# wake off, killed or failed on purpose. Submitted by submit_resume_bench.sh.
# A resubmit runs this script again with the environment of the job.
#
#   KILL_AT=t1:t2   SIGKILL to the ranks 60 s after the first checkpoint at or
#                   above t, for the first t above the turn the job starts at
#   FAULT=rank:turn exception on one rank in the chunk ending at turn
#                   (bench_resume_fault.py)
# ============================================================================

source _job_env.sh || exit 3

ORIGIN=${ORIGIN:-map}
PARTICLES=${PARTICLES:-200000}
TURNS=${TURNS:-8000}
INTENSITY=${INTENSITY:-1e11}
SEED=${SEED:-1}
RESUME=${RESUME:-}
CHECKPOINT_INTERVAL=${CHECKPOINT_INTERVAL:-300}
KILL_AT=${KILL_AT:-}
FAULT=${FAULT:-}
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}
RAMP_FILE=_inputs/cycle_Z_v261_hold4s.pickle

echo "Job $XSH_JOB_ID on $(hostname) at $(date): origin=$ORIGIN particles=$PARTICLES turns=$TURNS" \
     "resume=${RESUME:-no} kill_at=${KILL_AT:-no} fault=${FAULT:-no}"

RSB_SCRIPT="bench_resume.sh"
source _resubmit_lib.sh
rsb_install_trap

kill_ranks() {   # SIGKILL the run_simulation.py processes of this job only
    local p
    for p in $(scontrol listpids "$SLURM_JOB_ID" | awk 'NR > 1 {print $1}'); do
        ps -o args= -p "$p" 2>/dev/null | grep -q run_simulation.py && kill -9 "$p"
    done
}

watch_kill() {
    local t target=""
    for t in ${KILL_AT//:/ }; do
        if [ "$t" -gt "$RSB_TURN0" ]; then target=$t; break; fi
    done
    [ -n "$target" ] || return 0
    until [ -n "$(_rsb_exp_id)" ] && [ "$(_rsb_turn "$(_rsb_exp_id)")" -ge "$target" ]; do sleep 10; done
    sleep 60
    echo "[bench] SIGKILL to the ranks at $(date), checkpoint at turn $(_rsb_turn "$(_rsb_exp_id)")"
    kill_ranks
}

if [ -n "$RESUME" ]; then
    ARGS="--resume $RESUME"
else
    ARGS="--scenario ramp --origin $ORIGIN --ramp_file $RAMP_FILE --wake 0 --ibs 1 --damper 0
          --jitter_l 0 --jitter_t 0 --intensity $INTENSITY --particles $PARTICLES --turns $TURNS
          --chunk_size 100 --compute_tunes 0 --mode z --kernel omp --seed $SEED"
fi
ARGS="$ARGS --comp $XSH_SITE --checkpoint-interval $CHECKPOINT_INTERVAL"

if [ -n "$FAULT" ]; then
    mkdir -p logs
    export FAULT_STAMP="$PWD/logs/fault_${XSH_JOB_ID}.txt"
    mpirun -n "$XSH_NTASKS" python bench_resume_fault.py "${FAULT%:*}" "${FAULT#*:}" $ARGS &
else
    mpirun -n "$XSH_NTASKS" python run_simulation.py $ARGS &
fi
SRUN_PID=$!
[ -n "$KILL_AT" ] && watch_kill &

rsb_wait "$SRUN_PID"
echo "Job ended exit=$EXIT_CODE at $(date)"
rsb_finalize
exit $EXIT_CODE
