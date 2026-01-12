#!/bin/bash
#SBATCH --job-name=fccee_single
#SBATCH --output=logs/fccee_single_%j.out
#SBATCH --error=logs/fccee_single_%j.err
#SBATCH --time=12:00:00
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=16GB
#SBATCH --partition=standard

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
#   sbatch submit_single.sh --export=WAKE=1,IBS=0,DAMPER=0,JITTER=1,ORIGIN=lattice
# ============================================================================

# Get parameters from environment or use defaults
WAKE=${WAKE:-1}
IBS=${IBS:-0}
DAMPER=${DAMPER:-0}
JITTER=${JITTER:-1}
ORIGIN=${ORIGIN:-lattice}
RAMP=${RAMP:-1}
PARTICLES=${PARTICLES:-1000}
TURNS=${TURNS:-2443}
MODE=${MODE:-z}
KERNEL=${KERNEL:-cpu}
COMP=${COMP:-bench}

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

# Load environment
# Adjust this section for your cluster environment
source $(conda info --base)/etc/profile.d/conda.sh
conda activate acc

# Set environment variables
export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1

# Print environment information
echo "Python version:"
python --version
echo ""

# Run simulation
echo "========================================================================"
echo "Starting simulation..."
echo "========================================================================"
echo ""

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

# Capture exit code
EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "Job completed with exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo "========================================================================"

exit $EXIT_CODE
