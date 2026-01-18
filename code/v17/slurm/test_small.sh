#!/bin/bash
#SBATCH --job-name=fccee_test
#SBATCH --output=logs/fccee_test_%j.out
#SBATCH --error=logs/fccee_test_%j.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=00-01:00
#SBATCH --partition=htc
#SBATCH --mem 32G
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 16

# ============================================================================
# Test script with fewer particles to verify setup
# ============================================================================

echo "========================================================================"
echo "Test Job - Small Particle Count"
echo "Job ID: $SLURM_JOB_ID"
echo "Start Time: $(date)"
echo "========================================================================"
echo ""

mkdir -p logs

# Load environment
module purge
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
CONDA_BASE="/pbs/software/redhat-9-x86_64/anaconda/3.11"
source ${CONDA_BASE}/etc/profile.d/conda.sh
conda activate "$ENV_PATH"

export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1

echo "Python version:"
python --version
echo ""

# Run with reduced particles for testing
echo "Running test with 10,000 particles (instead of 1M)..."

srun python run_simulation.py \
    --wake 1 \
    --ibs 0 \
    --damper 0 \
    --jitter 1 \
    --origin lattice \
    --ramp 0 \
    --particles 10000 \
    --turns 100 \
    --mode z \
    --kernel cpu \
    --comp ccin2p3

EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "Test completed with exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo "========================================================================"

exit $EXIT_CODE
