#!/bin/bash
#SBATCH --job-name=fccee_array
#SBATCH --output=logs/fccee_array_%A_%a.out
#SBATCH --error=logs/fccee_array_%A_%a.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=00-06:00
#SBATCH --partition=htc
#SBATCH --mem 16G
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 16
#SBATCH --array=1-32

# ============================================================================
# FCCee Collective Effects Simulation - Array Job Submission
# ============================================================================
#
# This script submits an array of simulations with different parameter
# combinations. Each array task runs one parameter combination.
#
# Usage:
#   1. Generate parameter combinations:
#      python generate_parameter_combinations.py
#
#   2. Submit array job:
#      sbatch submit_array.sh
#
# The array task ID (SLURM_ARRAY_TASK_ID) is used to select which parameter
# combination to run from the parameter_combinations.csv file.
#
# Output files:
#   - logs/fccee_array_JOBID_TASKID.out - Standard output
#   - logs/fccee_array_JOBID_TASKID.err - Standard error
#
# ============================================================================

# Print job information
echo "========================================================================"
echo "Array Job ID: $SLURM_ARRAY_JOB_ID"
echo "Array Task ID: $SLURM_ARRAY_TASK_ID"
echo "Job Name: $SLURM_JOB_NAME"
echo "Node: $SLURM_NODELIST"
echo "Start Time: $(date)"
echo "Working Directory: $(pwd)"
echo "========================================================================"
echo ""

# Create logs directory if it doesn't exist
mkdir -p logs

# Load environment for CCIN2P3
echo "Loading environment..."
module purge

# Activate conda environment
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
CONDA_BASE="/pbs/software/redhat-9-x86_64/anaconda/3.11"
source ${CONDA_BASE}/etc/profile.d/conda.sh
conda activate "$ENV_PATH"

# Set environment variables
export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1

# Print environment information
echo "Python version:"
python --version
echo ""

# Read parameters from CSV file
# Skip header (line 1) and get the line corresponding to SLURM_ARRAY_TASK_ID
PARAM_FILE="parameter_combinations.csv"

if [ ! -f "$PARAM_FILE" ]; then
    echo "ERROR: Parameter file $PARAM_FILE not found!"
    echo "Please run: python generate_parameter_combinations.py"
    exit 1
fi

# Get the parameter line (add 1 to skip header)
LINE_NUM=$((SLURM_ARRAY_TASK_ID + 1))
PARAMS=$(sed -n "${LINE_NUM}p" "$PARAM_FILE")

if [ -z "$PARAMS" ]; then
    echo "ERROR: Could not read parameters for task ID $SLURM_ARRAY_TASK_ID"
    exit 1
fi

# Parse CSV line into individual parameters
IFS=',' read -r WAKE IBS DAMPER JITTER ORIGIN RAMP PARTICLES TURNS MODE KERNEL COMP <<< "$PARAMS"

echo "========================================================================"
echo "Configuration for Task $SLURM_ARRAY_TASK_ID:"
echo "========================================================================"
echo "  Wake:       $WAKE"
echo "  IBS:        $IBS"
echo "  Damper:     $DAMPER"
echo "  Jitter:     $JITTER"
echo "  Origin:     $ORIGIN"
echo "  Ramp:       $RAMP"
echo "  Particles:  $PARTICLES"
echo "  Turns:      $TURNS"
echo "  Mode:       $MODE"
echo "  Kernel:     $KERNEL"
echo "  Comp:       $COMP"
echo "========================================================================"
echo ""

# Run simulation
echo "========================================================================"
echo "Starting simulation..."
echo "========================================================================"
echo ""

srun python run_simulation.py \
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
echo "Task $SLURM_ARRAY_TASK_ID completed with exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo "========================================================================"

exit $EXIT_CODE
