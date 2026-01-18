#!/bin/bash
#SBATCH --job-name=lri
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
##SBATCH --exclusive

# ============================================================================
# FCCee Collective Effects Simulation - Single Job Example
# ============================================================================
#
# This is a simple example script for submitting a single simulation.
# For submitting multiple configurations, use submit_all.py instead.
#
# Usage:
#   1. Edit the parameters below
#   2. Submit with: sbatch submit_single.sh
#
# Or submit directly with custom parameters:
#   sbatch \
#   --job-name=lr \
#   --export=ALL,WAKE=0,IBS=0,DAMPER=1,JITTER=1,ORIGIN=lattice,RAMP=1 \
#   submit_single.sh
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
echo ""

# Create logs directory if it doesn't exist
mkdir -p logs

# Load environment for CCIN2P3
# Clear any previously loaded modules
module purge

# Load required modules (adjust versions as available on your cluster)
# Uncomment if needed:
# module load gcc/11.2.0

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

# Capture exit code
EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "Job completed with exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo "========================================================================"

exit $EXIT_CODE
