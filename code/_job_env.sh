# Sourced by every job script, from code/: site settings, Python environment, job identity.
# tools/xsh-submit exports XSH_SITE; the site file gives the paths and the environment.
: "${XSH_SITE:?XSH_SITE is not set: submit with tools/xsh-submit}"
XSH_ROOT="$(cd .. && pwd)"
source "$XSH_ROOT/sites/$XSH_SITE.env"
[ -f "$XSH_ROOT/sites/$XSH_SITE.local.env" ] && source "$XSH_ROOT/sites/$XSH_SITE.local.env"
eval "$ENV_SETUP"
conda activate "$ENV_PREFIX"
export PATH="$ENV_PREFIX/bin:$PATH"   # some site modules (CRIANN) keep their own bin ahead of the env
export XSH_SITE XSH_RUN_STATE XSH_RESULTS
# Scheduler-neutral job id: Slurm job id, or HTCondor cluster.proc (set by tools/xsh-submit).
export XSH_JOB_ID="${SLURM_JOB_ID:-${XSH_CONDOR_ID:-local}}"
export XSH_JOB_NAME="${SLURM_JOB_NAME:-${XSH_JOB_NAME:-local}}"
export XSH_NTASKS="${SLURM_NTASKS:-${XSH_NTASKS:-1}}"
export OMP_NUM_THREADS="${SLURM_CPUS_PER_TASK:-${XSH_CPUS:-1}}"
export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1
export HDF5_USE_FILE_LOCKING=FALSE
mkdir -p logs _experiments
echo "site=$XSH_SITE job=$XSH_JOB_ID host=$(hostname) env=$CONDA_PREFIX code=$(git -C "$XSH_ROOT" describe --tags --always --dirty)"
