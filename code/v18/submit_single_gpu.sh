#!/bin/bash
#SBATCH --job-name=fccee_gpu
#SBATCH --output=logs/fccee_single_%j.out
#SBATCH --error=logs/fccee_single_%j.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=03-00:00
#SBATCH --partition=gpu_v100
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=5
#SBATCH --gres=gpu:1
#SBATCH --mem=64G
#SBATCH --signal=B:USR1@600
##SBATCH --exclusive

# ============================================================================
# FCCee Collective Effects Simulation - v18 GPU with Checkpointing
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
#   sbatch submit_single_gpu.sh
#
#   # Resume interrupted simulation
#   sbatch --export=ALL,RESUME=w1_i1_d0_j0_lattice_z_20250118_143052 submit_single_gpu.sh
#
# ============================================================================

# Get parameters from environment or use defaults
WAKE=${WAKE:-0}
IBS=${IBS:-0}
DAMPER=${DAMPER:-0}
JITTER=${JITTER:-0}
ORIGIN=${ORIGIN:-lattice}
RAMP=${RAMP:-1}
PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-2243}
MODE=${MODE:-z}
KERNEL=${KERNEL:-gpu}
COMP=${COMP:-ccin2p3}
RESUME=${RESUME:-}
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}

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
echo "  Kernel: $KERNEL"
echo "  Resume: ${RESUME:-none}"
echo "  Auto-resubmit: $AUTO_RESUBMIT"
echo ""

# Create logs directory if it doesn't exist
mkdir -p logs

# Load environment for CCIN2P3
module purge

# Activate conda environment
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
source $(conda info --base)/etc/profile.d/conda.sh
conda activate "$ENV_PATH"

# Set environment variables
export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1

# Print environment information
echo "Python version:"
python --version
echo ""

# GPU information
echo "GPU information:"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
echo ""

# Run simulation
echo "========================================================================"
echo "Starting simulation..."
echo "========================================================================"
echo ""

# Build command based on resume mode
if [ -n "$RESUME" ]; then
    echo "Resuming from experiment: $RESUME"
    python run_simulation.py \
        --resume "$RESUME" \
        --comp $COMP
else
    python run_simulation.py \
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
        --comp $COMP
fi

# Capture exit code
EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "Job completed with exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo "========================================================================"

# Auto-resubmit if simulation was interrupted
if [ "$EXIT_CODE" -eq 0 ] && [ "$AUTO_RESUBMIT" -eq 1 ]; then
    INTERRUPTED=$(python -c "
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

        sbatch --export=ALL,RESUME=$INTERRUPTED,AUTO_RESUBMIT=1 submit_single_gpu.sh
    fi
fi

exit $EXIT_CODE
