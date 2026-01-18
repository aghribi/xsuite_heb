#!/bin/bash
#SBATCH --job-name=fccee
#SBATCH --output=logs/fccee_single_%j.out
#SBATCH --error=logs/fccee_single_%j.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=1-00:00:00
#SBATCH --qos=normal
#SBATCH --partition=hpc
#SBATCH --nodes=1
#SBATCH --ntasks=8
#SBATCH --cpus-per-task=8
#SBATCH --mem=120G
#SBATCH --signal=B:USR1@600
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
WAKE=${WAKE:-0}
IBS=${IBS:-1}
DAMPER=${DAMPER:-0}
JITTER=${JITTER:-0}
ORIGIN=${ORIGIN:-lattice}
RAMP=${RAMP:-1}
PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-2243}
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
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
echo "  Resume: ${RESUME:-none}"
echo "  Auto-resubmit: $AUTO_RESUBMIT"
echo ""

# Create logs directory if it doesn't exist
mkdir -p logs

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
echo "  MPI ranks: 8"
echo "  OMP threads per rank: $OMP_NUM_THREADS"
echo "  Total cores: $((8 * 8))"
echo ""

# Run simulation
echo "========================================================================"
echo "Starting simulation..."
echo "========================================================================"
echo ""

# Build command based on resume mode
if [ -n "$RESUME" ]; then
    echo "Resuming from experiment: $RESUME"
    srun --mpi=pmix -n 8 python run_simulation.py \
        --resume "$RESUME" \
        --comp $COMP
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
        --comp $COMP
fi

# Capture exit code
EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "Job completed with exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo "========================================================================"

# Auto-resubmit if simulation was interrupted (exit code 0 but status=interrupted)
if [ "$EXIT_CODE" -eq 0 ] && [ "$AUTO_RESUBMIT" -eq 1 ]; then
    # Check if there's an interrupted experiment to resume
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

        # Resubmit with resume
        sbatch --export=ALL,RESUME=$INTERRUPTED,AUTO_RESUBMIT=1 submit_single.sh
    fi
fi

exit $EXIT_CODE
