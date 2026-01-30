#!/bin/bash
#SBATCH --job-name=test
#SBATCH --output=logs/test_%j.out
#SBATCH --error=logs/test_%j.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=0-00:10:00
#SBATCH --qos=flash
#SBATCH --partition=flash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=24G
##SBATCH --signal=B:USR1@600
##SBATCH --exclusive

# ============================================================================
# FCCee Collective Effects Simulation - v18 with Checkpointing
# ============================================================================
#
# Features:
#   - Automatic checkpointing every 2 hours
#   - Graceful shutdown 10 minutes before timeout (SIGUSR1)
#   - Auto-resubmit if simulation incomplete
#   - Resume from checkpoint with --resume
#
# Usage:
#   # New simulation
#   sbatch submit_single.sh
#
#   # With custom parameters
#   sbatch --export=ALL,WAKE=1,IBS=1,PARTICLES=500000 submit_single.sh
#
#   # Resume interrupted simulation
#   sbatch --export=ALL,RESUME=w1_i1_d0_j0_lattice_z_20250118_143052 submit_single.sh
#
# ============================================================================

# Get parameters from environment or use defaults
# NOTE: For quick 5-min tests, disable heavy features (IBS/wake/damper add ~3min init time)
WAKE=${WAKE:-0}
IBS=${IBS:-0}
DAMPER=${DAMPER:-0}
JITTER=${JITTER:-0}
ORIGIN=${ORIGIN:-map}
RAMP=${RAMP:-0}
PARTICLES=${PARTICLES:-1000}
TURNS=${TURNS:-10000}
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
COMP=${COMP:-bench}
RESUME=${RESUME:-}
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}

# Calculate wall time in seconds from SLURM (format: D-HH:MM:SS or HH:MM:SS)
# This is passed to Python for time-based graceful shutdown
SLURM_TIMELIMIT=${SLURM_JOB_END_TIME:-}
if [ -n "$SLURM_TIMELIMIT" ]; then
    JOB_START=$(date +%s)
    JOB_END=$SLURM_TIMELIMIT
    WALL_TIME=$((JOB_END - JOB_START))
else
    # Fallback: parse from sbatch time limit (1-00:00:00 = 86400 seconds)
    WALL_TIME=86400
fi
export WALL_TIME

# Print job information
echo "========================================================================"
echo "Job ID: $SLURM_JOB_ID"
echo "Job Name: $SLURM_JOB_NAME"
echo "Node: $SLURM_NODELIST"
echo "Start Time: $(date)"
echo "Working Directory: $(pwd)"
echo "========================================================================"
echo ""

echo "Configuration:"
echo "  Wake: $WAKE"
echo "  IBS: $IBS"
echo "  Damper: $DAMPER"
echo "  Jitter: $JITTER"
echo "  Origin: $ORIGIN"
echo "  Ramp: $RAMP"
echo "  Particles: $PARTICLES"
echo "  Turns: $TURNS"
echo "  Resume: ${RESUME:-none}"
echo "  Auto-resubmit: $AUTO_RESUBMIT"
echo ""

# Create logs directory if it doesn't exist
mkdir -p logs

# Trap SIGUSR1 from SLURM timeout warning
# DON'T forward to child - Python has its own wall-time detection that triggers earlier
# Forwarding can kill the process during HDF5 finalization
trap_handler() {
    echo ""
    echo "========================================================================"
    echo "SLURM TIMEOUT WARNING: Received SIGUSR1 (10 min before job end)"
    echo "NOT forwarding to Python - it uses wall-time detection for graceful shutdown"
    echo "========================================================================"
}
trap 'trap_handler' USR1

# Load environment for CCIN2P3
module purge

# Activate conda environment
CONDA_BASE="/pbs/software/redhat-9-x86_64/anaconda/3.11"
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate "$ENV_PATH"

# Verify correct environment
echo "Conda environment: $CONDA_PREFIX"
which python

# Set environment variables
export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=1

# Print environment information
echo "Python version:"
python --version
echo ""

# Parallel configuration
echo "Parallel Configuration:"
echo "  MPI ranks: 1"
echo "  OMP threads per rank: $OMP_NUM_THREADS"
echo "  Total cores: $((1 * 1))"
echo ""

# Run simulation
echo "========================================================================"
echo "Starting simulation..."
echo "========================================================================"
echo ""

# Build command based on resume mode
# Run srun in background with wait to allow trap handler to execute
if [ -n "$RESUME" ]; then
    echo "Resuming from experiment: $RESUME"
    srun --mpi=pmix -n 1 python run_simulation.py \
        --resume "$RESUME" \
        --comp $COMP \
        --wall-time $WALL_TIME &
else
    srun --mpi=pmix -n 1 python run_simulation.py \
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
        --wall-time $WALL_TIME &
fi

# Store PID and wait - this allows trap handler to execute when signal arrives
SRUN_PID=$!
wait $SRUN_PID

# Capture exit code
EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "Job completed with exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo "========================================================================"

# Auto-resubmit if simulation was interrupted
# This runs for exit code 0 (graceful shutdown) or any exit code with AUTO_RESUBMIT=1
if [ "$AUTO_RESUBMIT" -eq 1 ]; then
    # Check if there's an interrupted experiment to resume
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
        echo "AUTO-RESUBMIT: Simulation incomplete, resubmitting..."
        echo "Experiment: $INTERRUPTED"
        echo "========================================================================"

        # Resubmit with resume
        sbatch --export=ALL,RESUME=$INTERRUPTED,AUTO_RESUBMIT=1 submit_single.sh
        echo "Submitted resume job for experiment: $INTERRUPTED"
    else
        if [ "$EXIT_CODE" -eq 0 ]; then
            echo "Simulation completed successfully, no resubmit needed."
        else
            echo "No interrupted experiments found for auto-resubmit."
        fi
    fi
fi

exit $EXIT_CODE
