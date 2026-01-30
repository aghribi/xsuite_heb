#!/bin/bash
#SBATCH --job-name=test_ckpt
#SBATCH --output=logs/test_ckpt_%j.out
#SBATCH --error=logs/test_ckpt_%j.err
#SBATCH --time=0-00:10:00
#SBATCH --qos=normal
#SBATCH --partition=htc
#SBATCH --nodes=1
#SBATCH --ntasks=2
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
# NO signal directive - rely on Python wall-time detection

# ============================================================================
# TEST: Checkpoint during tracking, resume, and H5 verification
#
# Strategy:
#   - 10 min job with 2 MPI ranks (faster loading than 8)
#   - map origin (no lattice file loading)
#   - 200 turns (won't complete in time)
#   - 60s timeout margin -> triggers at ~9 min
#   - Should reach tracking in ~2-3 min, track for ~6 min, then checkpoint
# ============================================================================

WAKE=${WAKE:-0}
IBS=${IBS:-0}
DAMPER=${DAMPER:-0}
JITTER=${JITTER:-0}
ORIGIN=${ORIGIN:-map}
RAMP=${RAMP:-0}
PARTICLES=${PARTICLES:-10000}
TURNS=${TURNS:-200}
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
COMP=${COMP:-ccin2p3}
RESUME=${RESUME:-}

# Calculate wall time from SLURM (this is critical for timeout detection!)
if [ -n "$SLURM_JOB_END_TIME" ]; then
    JOB_START=$(date +%s)
    WALL_TIME=$((SLURM_JOB_END_TIME - JOB_START))
else
    # Fallback: 10 minutes default
    WALL_TIME=600
fi
export WALL_TIME

echo "========================================================================"
echo "CHECKPOINT TEST: Track -> Timeout -> Checkpoint -> Resume"
echo "========================================================================"
echo "Job ID: $SLURM_JOB_ID"
echo "Start: $(date)"
echo "Wall time: ${WALL_TIME}s ($((WALL_TIME/60)) min)"
echo "Timeout margin: 60s -> checkpoint triggers at ~$((WALL_TIME/60 - 1)) min"
echo ""
echo "Config:"
echo "  MPI ranks: 2 (reduced for faster loading)"
echo "  Particles: $PARTICLES"
echo "  Turns: $TURNS"
echo "  Origin: $ORIGIN"
echo "  Resume: ${RESUME:-none}"
echo "========================================================================"

mkdir -p logs

# Load environment
module purge
CONDA_BASE="/pbs/software/redhat-9-x86_64/anaconda/3.11"
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate "$ENV_PATH"

export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=8

echo ""
echo "Starting simulation at $(date)..."
echo ""

# Run simulation (NOT in background - simpler, no signal issues)
if [ -n "$RESUME" ]; then
    echo "RESUMING from: $RESUME"
    srun --mpi=pmix -n 2 python run_simulation.py \
        --resume "$RESUME" \
        --comp $COMP \
        --wall-time $WALL_TIME \
        --timeout-margin 60
else
    srun --mpi=pmix -n 2 python run_simulation.py \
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
        --timeout-margin 60
fi

EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "TEST COMPLETED"
echo "Exit code: $EXIT_CODE"
echo "End: $(date)"
echo "========================================================================"

# Show experiment status
echo ""
echo "Recent experiments:"
python -c "
import sys
sys.path.insert(0, '.')
from _classes.experiment_manager import list_experiments
for exp in list_experiments(limit=3):
    print(f\"  {exp['exp_id']}: {exp['status']} ({exp['progress']})\")
" 2>/dev/null

# Check for interrupted experiment to auto-resume
INTERRUPTED=$(python -c "
import sys
sys.path.insert(0, '.')
from _classes.experiment_manager import list_experiments
exps = list_experiments(status='interrupted', limit=1)
if exps:
    print(exps[0]['exp_id'])
" 2>/dev/null)

if [ -n "$INTERRUPTED" ]; then
    echo ""
    echo "========================================================================"
    echo "INTERRUPTED EXPERIMENT FOUND: $INTERRUPTED"
    echo "To resume: sbatch --export=ALL,RESUME=$INTERRUPTED submit_test_checkpoint.sh"
    echo "========================================================================"
fi

exit $EXIT_CODE
