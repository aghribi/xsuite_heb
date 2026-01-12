#!/bin/bash
#SBATCH --job-name=fccee_{CONFIG_NAME}
#SBATCH --output=logs/fccee_{CONFIG_NAME}_%j.out
#SBATCH --error=logs/fccee_{CONFIG_NAME}_%j.err
#SBATCH --time={WALLTIME}
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task={CPUS}
#SBATCH --mem={MEMORY}
#SBATCH --partition={PARTITION}
{EXTRA_SBATCH_OPTIONS}

# ============================================================================
# FCCee Collective Effects Simulation - Single Configuration
# ============================================================================
# Configuration: {CONFIG_NAME}
# Wake: {WAKE}, IBS: {IBS}, Damper: {DAMPER}, Jitter: {JITTER}
# Origin: {ORIGIN}, Ramp: {RAMP}
# ============================================================================

# Print job information
echo "========================================================================"
echo "Job ID: $SLURM_JOB_ID"
echo "Job Name: $SLURM_JOB_NAME"
echo "Node: $SLURM_NODELIST"
echo "Start Time: $(date)"
echo "Working Directory: $(pwd)"
echo "========================================================================"
echo ""

# Load environment
{ENV_SETUP}

# Print environment information
echo "Python version:"
python --version
echo ""

echo "Python path:"
which python
echo ""

echo "Conda environment:"
conda info --envs | grep "*"
echo ""

# Run simulation
echo "========================================================================"
echo "Starting simulation..."
echo "========================================================================"
echo ""

python run_simulation.py \
    --wake {WAKE} \
    --ibs {IBS} \
    --damper {DAMPER} \
    --jitter {JITTER} \
    --origin {ORIGIN} \
    --ramp {RAMP} \
    --particles {PARTICLES} \
    --turns {TURNS} \
    --mode {MODE} \
    --kernel {KERNEL} \
    --comp {COMP} \
    {EXTRA_PYTHON_OPTIONS}

# Capture exit code
EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "Job completed with exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo "========================================================================"

exit $EXIT_CODE
