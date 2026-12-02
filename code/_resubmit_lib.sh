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
# current job, and only fires if this job advanced the run's checkpoint, which stops
# loops on jobs that make no progress (KNOWN_ISSUES 15: 80 resubmits failing at start-up).
# The resubmit asks the same time, memory and job name as this job.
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

_rsb_turn() {   # checkpoint turn of run $1 (metadata.json completed_turns), 0 if none
    [ -n "$1" ] || { echo 0; return; }
    python -c "
import json, sys
try:
    print(int(json.load(open(sys.argv[1])).get('completed_turns', 0)))
except (OSError, ValueError):
    print(0)
" "$EXP_BASE/$1/metadata.json"
}

# Queue a RESUME job. Guarded so it fires at most once per job, only when this job
# advanced the checkpoint, and never past RSB_MAX generations.
rsb_resubmit() {
    [ "${AUTO_RESUBMIT:-1}" -eq 1 ] || return 0
    [ "$RSB_DONE" -eq 0 ] || return 0
    local eid; eid=$(_rsb_exp_id)
    if [ -z "$eid" ]; then
        echo "[resubmit] ($1) no exp_id file yet — cannot resubmit"
        return 0
    fi
    local turn; turn=$(_rsb_turn "$eid")
    if [ "$turn" -le "$RSB_TURN0" ]; then
        echo "[resubmit] ($1) $eid checkpoint at turn $turn, $RSB_TURN0 at job start: no progress, NOT resubmitting"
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
    local mem=()
    [ -n "${XSH_MEM:-}" ] && mem=(--mem "$XSH_MEM")
    "$XSH_ROOT/tools/xsh-submit" "${after[@]}" --ntasks "$XSH_NTASKS" --cpus "$OMP_NUM_THREADS" \
        --time "$XSH_TIME" "${mem[@]}" --name "$XSH_JOB_NAME" "$RSB_SCRIPT" RESUME="$eid" AUTO_RESUBMIT=1 RSB_COUNT="$next"
}

_rsb_on_usr1() {
    echo "[resubmit] SIGUSR1 from SLURM (wall time approaching) at $(date)"
    rsb_resubmit "USR1"
    # Do NOT kill the running job: it keeps checkpointing until the wall, and the
    # dependency-held RESUME job picks up from the latest checkpoint.
}

# Stall check: a job whose tracking has started and has done no chunk
# within W = 5 min + 30 % of the time limit cancels itself. The run
# writes _experiments/progress_<job>: the start turn when tracking
# starts, the turn after each chunk. Look 1 at W after the job start;
# look 2, once, W after the tracking start (file time), or W after look
# 1 if tracking has not started. Setup is not judged. The log is no
# measure: rank 0 output stopped while the run tracked (job 3415218).
_rsb_tracked() {   # a chunk done since the start turn
    [ -s "$1" ] && [ "$(cat "$1")" -gt "${RSB_TURN0:-0}" ]
}

_rsb_stall_check() {
    [ "$SCHED" = slurm ] && [ -n "${XSH_TIME_S:-}" ] || return 0
    local w=$(( 300 + 3 * XSH_TIME_S / 10 ))
    local f="_experiments/progress_${XSH_JOB_ID}"
    (
        sleep "$w"
        _rsb_tracked "$f" && exit 0
        if [ -e "$f" ]; then
            local left=$(( $(stat -c %Y "$f") + w - $(date +%s) ))
            [ "$left" -gt 0 ] && sleep "$left"
        else
            sleep "$w"
        fi
        if [ -e "$f" ] && ! _rsb_tracked "$f"; then
            echo "[stall] no chunk ${w} s after the tracking start:" \
                 "cancelling at $(date)"
            scancel "$XSH_JOB_ID"
        fi
    ) &
}

# Before launching mpirun: the checkpoint turn at job start, for the progress
# check, the USR1 trap and the stall check.
rsb_install_trap() {
    RSB_TURN0=$(_rsb_turn "${RESUME:-}")
    trap _rsb_on_usr1 USR1
    _rsb_stall_check
}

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
# rsb_resubmit (progress required: a job that crashes before its first checkpoint
# is not resubmitted; RSB_MAX caps generations).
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
