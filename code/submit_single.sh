#!/bin/bash
#SBATCH --job-name=lriwjd
#SBATCH --output=logs/fccee_single_%j.out
#SBATCH --error=logs/fccee_single_%j.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=01-00:00:00
#SBATCH --qos=normal
#SBATCH --partition=htc
#SBATCH --nodes=1
#SBATCH --ntasks=4
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
# NOTE: Removed --signal - SLURM signals don't work with MPI, use Python wall-time detection
##SBATCH --exclusive

# ============================================================================
# FCCee Collective Effects Simulation - v19
# Longitudinal jitter and filamentation at injection energy (20 GeV, Z mode)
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
WAKE=${WAKE:-1}
IBS=${IBS:-1}
DAMPER=${DAMPER:-0}
JITTER=${JITTER:-1}
JITTER_AMPLITUDE=${JITTER_AMPLITUDE:-1.0}
ORIGIN=${ORIGIN:-map}
PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-60000}
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
COMP=${COMP:-ccin2p3}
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
echo "  Jitter: $JITTER  (amplitude=$JITTER_AMPLITUDE sigma_z)"
echo "  Origin: $ORIGIN"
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
export OMP_NUM_THREADS=8

# Print environment information
echo "Python version:"
python --version
echo ""

# Parallel configuration
echo "Parallel Configuration:"
echo "  MPI ranks: 4"
echo "  OMP threads per rank: $OMP_NUM_THREADS"
echo "  Total cores: $((4 * 8))"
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
    mpirun -n 4 python run_simulation.py \
        --resume "$RESUME" \
        --comp $COMP \
        --wall-time $WALL_TIME &
else
    mpirun -n 4 python run_simulation.py \
        --wake $WAKE \
        --ibs $IBS \
        --damper $DAMPER \
        --jitter $JITTER \
        --jitter_amplitude $JITTER_AMPLITUDE \
        --origin $ORIGIN \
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
# Only resubmit if THIS job's experiment was interrupted (not some random old one)
# Read experiment ID from file written by Python
CURRENT_EXP_ID=""
if [ -f ".current_exp_id" ]; then
    CURRENT_EXP_ID=$(cat .current_exp_id)
fi

if [ "$AUTO_RESUBMIT" -eq 1 ] && [ -n "$CURRENT_EXP_ID" ]; then
    # Check if THIS experiment is interrupted (via metadata or exit code)
    EXP_STATUS=$(python -c "
import sys, json, os
sys.path.insert(0, '.')
exp_id = '$CURRENT_EXP_ID'
metadata_file = f'/pbs/throng/m4cast/projects/fcc-ee/experiments/{exp_id}/metadata.json'
if os.path.exists(metadata_file):
    with open(metadata_file) as f:
        print(json.load(f).get('status', 'unknown'))
else:
    print('unknown')
" 2>&1)

    echo "Experiment: $CURRENT_EXP_ID"
    echo "Status: $EXP_STATUS (exit code: $EXIT_CODE)"

    # Resubmit if status is interrupted OR exit code is 2 (timeout)
    if [ "$EXP_STATUS" = "interrupted" ] || [ "$EXIT_CODE" -eq 2 ]; then
        echo ""
        echo "========================================================================"
        echo "AUTO-RESUBMIT: Experiment $CURRENT_EXP_ID interrupted, resubmitting..."
        echo "========================================================================"

        # Resubmit with resume for THIS experiment only
        sbatch --export=ALL,RESUME=$CURRENT_EXP_ID,AUTO_RESUBMIT=1 submit_single.sh
        echo "Submitted resume job for experiment: $CURRENT_EXP_ID"
    else
        if [ "$EXIT_CODE" -eq 0 ]; then
            echo "Simulation completed successfully, no resubmit needed."
        else
            echo "Experiment status: $EXP_STATUS (exit $EXIT_CODE) - not resubmitting."
        fi
    fi
elif [ "$AUTO_RESUBMIT" -eq 1 ]; then
    echo "No experiment ID captured - cannot auto-resubmit."
fi

exit $EXIT_CODE
