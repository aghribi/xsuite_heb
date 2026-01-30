#!/bin/bash
#SBATCH --job-name=test_ckpt
#SBATCH --output=logs/test_ckpt_%j.out
#SBATCH --error=logs/test_ckpt_%j.err
#SBATCH --time=0-00:05:00
#SBATCH --qos=normal
#SBATCH --partition=hpc
#SBATCH --nodes=1
#SBATCH --ntasks=8
#SBATCH --cpus-per-task=8
#SBATCH --mem=120G
# NOTE: Removed --signal directive - relying on Python wall-time detection instead
# SLURM signals don't work well with MPI/srun (they kill the job)

# ============================================================================
# TEST JOB: Verify checkpoint and wall-time detection
# Short 5-minute job - Python detects timeout via wall-clock time
# ============================================================================

WAKE=${WAKE:-0}
IBS=${IBS:-0}
DAMPER=${DAMPER:-0}
JITTER=${JITTER:-0}
ORIGIN=${ORIGIN:-map}
RAMP=${RAMP:-1}
PARTICLES=${PARTICLES:-10000}
TURNS=${TURNS:-50}
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
COMP=${COMP:-ccin2p3}
RESUME=${RESUME:-}

# Wall time: 5 minutes = 300 seconds
WALL_TIME=300
export WALL_TIME

echo "========================================================================"
echo "TEST JOB: Checkpoint and Signal Handling"
echo "========================================================================"
echo "Job ID: $SLURM_JOB_ID"
echo "Start: $(date)"
echo "Wall time: ${WALL_TIME}s (5 min)"
echo "Signal at: 2 min before end"
echo "Timeout margin: 60s (1 min) - should trigger before signal"
echo ""
echo "Config: particles=$PARTICLES, turns=$TURNS, origin=$ORIGIN"
echo "========================================================================"

mkdir -p logs

# Trap handler - just log, don't forward
trap_handler() {
    echo ""
    echo "========================================================================"
    echo "RECEIVED SIGUSR1 - NOT forwarding (Python handles timeout)"
    echo "========================================================================"
}
trap 'trap_handler' USR1

# Load environment
module purge
CONDA_BASE="/pbs/software/redhat-9-x86_64/anaconda/3.11"
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate "$ENV_PATH"

export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=8

# Run with short timeout margin (3 min = 180s)
if [ -n "$RESUME" ]; then
    srun --mpi=pmix -n 8 python run_simulation.py \
        --resume "$RESUME" \
        --comp $COMP \
        --wall-time $WALL_TIME \
        --timeout-margin 60 &
else
    srun --mpi=pmix -n 8 python run_simulation.py \
        --wake $WAKE \
        --ibs $IBS \
        --damper $DAMPER \
        --jitter $JITTER \
        --origin $ORIGIN \
        --ramp $RAMP \
        --particles $PARTICLES \
        --turns $TURNS \
        --mode $MODE \
        --kernel $KERNEL \
        --comp $COMP \
        --wall-time $WALL_TIME \
        --timeout-margin 60 &
fi

SRUN_PID=$!
wait $SRUN_PID
EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "TEST COMPLETED"
echo "Exit code: $EXIT_CODE"
echo "End: $(date)"
echo "========================================================================"

# Check if experiment was marked completed
python -c "
import sys
sys.path.insert(0, '.')
from _classes.experiment_manager import list_experiments
print('\\nRecent experiments:')
for exp in list_experiments(limit=3):
    print(f\"  {exp['exp_id']}: {exp['status']} ({exp['progress']})\")
" 2>/dev/null

exit $EXIT_CODE
