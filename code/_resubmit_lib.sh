# _resubmit_lib.sh — robust SLURM timeout → checkpoint-resume for FCCee v21 jobs
# ----------------------------------------------------------------------------
# WHY THIS EXISTS
# The old design put the auto-resubmit logic *after* `wait $SRUN_PID`, so it only
# ran if Python exited gracefully (status=interrupted / exit 2). Python only
# checks the wall clock at *chunk boundaries* (see utilities62.py `_track`), so a
# single long `active_line.track()` chunk — routine at high intensity, where one
# 100-turn chunk can exceed the whole remaining wall time — leaves Python blocked
# in C when SLURM hard-kills the job at the wall (state TIMEOUT). The post-`wait`
# block is then never reached → no checkpoint marked, no resubmit. On 2026-06-30
# this lost all 47 timed-out jobs (0 resubmitted).
#
# THE FIX
# Each submit script has `signal=B:USR1@300` in its `# XSH` header, so SLURM sends SIGUSR1
# to the *batch shell* 300 s before the wall. The shell is sitting in `wait`, can
# always handle the signal, and resubmits the RESUME job itself — independent of
# whether Python can exit gracefully. The new job is held with
# `--dependency=afterany:<this job>` so it cannot overlap/corrupt the still-running
# current job, and only fires if a checkpoint exists (real progress was made),
# which stops runaway loops on jobs that never complete a single chunk.
#
# USAGE (in a submit script):
#   RSB_SCRIPT="submit_tmci.sh"                       # this script's filename
#   source _job_env.sh                                # first: site, env, XSH_JOB_ID
#   source _resubmit_lib.sh
#   rsb_install_trap                                  # before launching mpirun
#   ... mpirun ... &
#   SRUN_PID=$!
#   rsb_wait "$SRUN_PID"                              # sets EXIT_CODE, survives USR1
#   rsb_finalize                                      # graceful-exit resubmit path
# ----------------------------------------------------------------------------

EXP_BASE="$XSH_RUN_STATE"   # from sites/<site>.env, via _job_env.sh
RSB_DONE=0
RSB_COUNT=${RSB_COUNT:-0}      # resubmit generation, threaded via --export
RSB_MAX=${RSB_MAX:-40}         # hard backstop against runaway loops (~40 days)

_rsb_exp_id() {
    local f="_experiments/exp_id_${XSH_JOB_ID}"
    [ -f "$f" ] && cat "$f"
}

# Queue a RESUME job. Guarded so it fires at most once per job, only when real
# progress (a checkpoint) exists, and never past RSB_MAX generations.
rsb_resubmit() {
    [ "${AUTO_RESUBMIT:-1}" -eq 1 ] || return 0
    [ "$RSB_DONE" -eq 0 ] || return 0
    local eid; eid=$(_rsb_exp_id)
    if [ -z "$eid" ]; then
        echo "[resubmit] ($1) no exp_id file yet — cannot resubmit"
        return 0
    fi
    if [ ! -f "$EXP_BASE/$eid/checkpoint.npz" ]; then
        echo "[resubmit] ($1) $eid has NO checkpoint — no progress made; NOT resubmitting (investigate performance/memory)"
        RSB_DONE=1
        return 0
    fi
    if [ "$RSB_COUNT" -ge "$RSB_MAX" ]; then
        echo "[resubmit] ($1) $eid hit RSB_MAX=$RSB_MAX generations — NOT resubmitting"
        RSB_DONE=1
        return 0
    fi
    RSB_DONE=1
    local next=$((RSB_COUNT + 1))
    echo "[resubmit] ($1) resuming $eid (generation $next) at $(date)"
    # Slurm: --after holds the new job until this one fully ends, so no overlap on the exp dir.
    # HTCondor has no dependency: the resubmit only happens from rsb_finalize, as this job exits.
    local after=()
    [ "$SCHED" = slurm ] && after=(--after "$XSH_JOB_ID")
    "$XSH_ROOT/tools/xsh-submit" "${after[@]}" --ntasks "$XSH_NTASKS" --cpus "$OMP_NUM_THREADS" \
        "$RSB_SCRIPT" RESUME="$eid" AUTO_RESUBMIT=1 RSB_COUNT="$next"
}

_rsb_on_usr1() {
    echo "[resubmit] SIGUSR1 from SLURM (wall time approaching) at $(date)"
    rsb_resubmit "USR1"
    # Do NOT kill the running job: it keeps checkpointing until the wall, and the
    # dependency-held RESUME job picks up from the latest checkpoint.
}

rsb_install_trap() { trap _rsb_on_usr1 USR1; }

# `wait` that survives the USR1 trap interrupting it. Sets global EXIT_CODE.
rsb_wait() {
    local pid="$1"
    wait "$pid"; EXIT_CODE=$?
    # wait returns >128 when interrupted by our trap; keep waiting for real exit
    while [ "$EXIT_CODE" -gt 128 ] && kill -0 "$pid" 2>/dev/null; do
        wait "$pid"; EXIT_CODE=$?
    done
}

# Graceful path: Python self-interrupted at a chunk boundary (status=interrupted
# / exit 2) → resume. CRASH path: any other nonzero exit (e.g. 139 = the
# intermittent segfault in the collective tracking stack, 2026-07-03) → resume
# from the last checkpoint instead of losing the run. Both are guarded by
# rsb_resubmit (checkpoint required — an init-crash loop has no checkpoint and
# stops immediately; RSB_MAX caps generations).
rsb_finalize() {
    local eid; eid=$(_rsb_exp_id)
    [ -n "$eid" ] || return 0
    local status
    status=$(python -c "
import json, os
mf = '$EXP_BASE/$eid/metadata.json'
print(json.load(open(mf)).get('status','unknown') if os.path.exists(mf) else 'unknown')
" 2>/dev/null)
    if [ "$status" = "interrupted" ] || [ "${EXIT_CODE:-0}" -eq 2 ]; then
        rsb_resubmit "graceful"
    elif [ "${EXIT_CODE:-0}" -ne 0 ] && [ "$status" != "completed" ]; then
        rsb_resubmit "crash exit=${EXIT_CODE}"
    fi
}
