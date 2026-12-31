# Sourced by every job script, from code/: site settings, container image, job identity.
# tools/xsh-submit exports XSH_SITE; sites/<site>.env gives the paths and the container runtime.
: "${XSH_SITE:?XSH_SITE is not set: submit with tools/xsh-submit}"
XSH_ROOT="$(cd .. && pwd)"
source "$XSH_ROOT/sites/$XSH_SITE.env"
[ -f "$XSH_ROOT/sites/$XSH_SITE.local.env" ] && source "$XSH_ROOT/sites/$XSH_SITE.local.env"
eval "${CONTAINER_SETUP:-}"
# Home quota (CRIANN 50 GB): results and logs move to CC /sps after each run.
_used=$(df --output=pcent "$HOME" 2>/dev/null | tail -1 | tr -dc '0-9' || true)
if [ "${_used:-0}" -ge 85 ]; then echo "WARNING: home at ${_used} % of its quota" >&2; fi

# The image must be the one built from this commit's lock files (environment/).
export XSH_ENV_HASH="$(sh "$XSH_ROOT/tools/env-hash")"
export XSH_IMAGE="$IMAGE_DIR/fccee_sim-$XSH_ENV_HASH.sif"
[ -f "$XSH_IMAGE" ] || { echo "no image $XSH_IMAGE: run tools/site.sh $XSH_SITE setup" >&2; exit 3; }
_img_hash="$("$CONTAINER" exec "$XSH_IMAGE" cat /opt/lock/HASH)"
[ "$_img_hash" = "$XSH_ENV_HASH" ] || { echo "image $XSH_IMAGE has lock $_img_hash, code expects $XSH_ENV_HASH" >&2; exit 3; }

# python and mpirun run inside the image; MPI stays inside it (single-node jobs).
mkdir -p "$XSH_RUN_STATE" "$XSH_RESULTS"   # bind sources must exist
_binds="$XSH_ROOT,$CLONE,$XSH_RUN_STATE,$XSH_RESULTS${TMPDIR:+,$TMPDIR}"   # CLONE: git data of worktrees; TMPDIR: MPI session files
# Kerberos ticket cache: EOS (lxbatch) refuses writes from the image without it.
case "${KRB5CCNAME:-}" in FILE:*|/*) _binds="$_binds,$(dirname "${KRB5CCNAME#FILE:}")" ;; esac
python() { "$CONTAINER" exec --bind "$_binds" "$XSH_IMAGE" python "$@"; }
# No binding: OpenMPI otherwise pins each rank, and its OMP_NUM_THREADS threads, to one or two cores.
# Slots from hardware threads: the scheduler counts CPUs as threads (cc: 4 tasks x 1 CPU = 2 cores, 4 slots needed).
mpirun() { "$CONTAINER" exec --bind "$_binds" "$XSH_IMAGE" mpirun --bind-to none --use-hwthread-cpus "$@"; }

export XSH_SITE XSH_RUN_STATE XSH_RESULTS
# Scheduler-neutral job id: Slurm job id, or HTCondor cluster.proc (set by tools/xsh-submit).
export XSH_JOB_ID="${SLURM_JOB_ID:-${XSH_CONDOR_ID:-local}}"
export XSH_JOB_START="$(date +%s)"   # with XSH_TIME_S (tools/xsh-submit): the job deadline
export XSH_JOB_NAME="${SLURM_JOB_NAME:-${XSH_JOB_NAME:-local}}"
export XSH_NTASKS="${SLURM_NTASKS:-${XSH_NTASKS:-1}}"
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-${XSH_CPUS:-1}}"
# One numerical code path on every x86 processor (KNOWN_ISSUES 49): numpy
# and its OpenBLAS otherwise take AVX-512 kernels where the node has them,
# and results differ in the last bits between nodes.
if [ "$(uname -m)" = x86_64 ]; then
    export NPY_DISABLE_CPU_FEATURES="AVX512F AVX512CD AVX512_KNL AVX512_KNM AVX512_SKX AVX512_CLX AVX512_CNL AVX512_ICL AVX512_SPR"
    export OPENBLAS_CORETYPE=Haswell
fi
export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1
export HDF5_USE_FILE_LOCKING=FALSE
export MPLCONFIGDIR="${TMPDIR:-/tmp}"   # home may be read-only inside the image
export OMPI_MCA_btl=self,sm   # single-node jobs: shared memory only, no TCP interface probing
export PRTE_MCA_plm=^slurm PRTE_MCA_ras=^slurm   # mpirun in the image must not launch through the host srun
mkdir -p logs _experiments
echo "site=$XSH_SITE job=$XSH_JOB_ID host=$(hostname) image=$XSH_IMAGE code=$(git -C "$XSH_ROOT" describe --tags --always --dirty)"
