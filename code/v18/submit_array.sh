#!/bin/bash
#SBATCH --output=logs/array_%A_%a.out
#SBATCH --error=logs/array_%A_%a.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --nodes=1
#SBATCH --ntasks=4
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G

# ============================================================================
# FCCee Array Job Submission Script
# ============================================================================
# Submit multiple parameter combinations as an array job
#
# Usage:
#   # Edit CONFIGS array below, then:
#   sbatch submit_array.sh
#
#   # Or override via command line:
#   sbatch --export=ALL,ORIGIN=map,TIME_LIMIT=3:00:00 submit_array.sh
# ============================================================================

# --------------------------------------------------------------------------
# USER-DEFINABLE PARAMETERS
# --------------------------------------------------------------------------

# Time limits (default by origin type)
MAP_TIME=${MAP_TIME:-"0-03:00:00"}       # 3 hours for map simulations
LATTICE_TIME=${LATTICE_TIME:-"1-00:00:00"}  # 1 day for lattice simulations

# Common parameters
PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-2243}
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
COMP=${COMP:-ccin2p3}
RAMP=${RAMP:-1}
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}

# Partition selection
PARTITION=${PARTITION:-htc}
QOS=${QOS:-normal}

# --------------------------------------------------------------------------
# CONFIGURATION MATRIX
# Define all parameter combinations to run
# Format: "ORIGIN WAKE IBS DAMPER JITTER JOBNAME"
# --------------------------------------------------------------------------

# Default configurations - modify as needed
CONFIGS=(
    # Origin  Wake  IBS  Damper Jitter  JobName
    "map      0     0    0      0       m_baseline"
    "map      0     1    0      0       m_ibs"
    "map      1     1    0      0       m_ibs_wake"
    "map      1     1    1      1       m_full"
    "lattice  0     0    0      0       l_baseline"
    "lattice  0     1    0      0       l_ibs"
    "lattice  1     1    0      0       l_ibs_wake"
    "lattice  1     1    1      1       l_full"
)

# Allow override from environment
if [ -n "$CUSTOM_CONFIGS" ]; then
    IFS=';' read -ra CONFIGS <<< "$CUSTOM_CONFIGS"
fi

# --------------------------------------------------------------------------
# ARRAY JOB SETUP
# --------------------------------------------------------------------------

# Get total number of configurations
NUM_CONFIGS=${#CONFIGS[@]}

# If SLURM_ARRAY_TASK_ID not set, submit as array job
if [ -z "$SLURM_ARRAY_TASK_ID" ]; then
    echo "========================================================================"
    echo "FCCee Array Job Submission"
    echo "========================================================================"
    echo ""
    echo "Configurations to run:"
    for i in "${!CONFIGS[@]}"; do
        echo "  [$i] ${CONFIGS[$i]}"
    done
    echo ""
    echo "Submitting array job with $NUM_CONFIGS tasks..."
    echo ""

    # Resubmit self as array job
    sbatch --array=0-$((NUM_CONFIGS-1)) \
           --partition=$PARTITION \
           --qos=$QOS \
           "$0"

    exit 0
fi

# --------------------------------------------------------------------------
# ARRAY TASK EXECUTION
# --------------------------------------------------------------------------

# Parse configuration for this task
CONFIG_LINE="${CONFIGS[$SLURM_ARRAY_TASK_ID]}"
read -r ORIGIN WAKE IBS DAMPER JITTER JOB_NAME <<< "$CONFIG_LINE"

# Set time limit based on origin
if [ "$ORIGIN" = "map" ]; then
    TIME_LIMIT=$MAP_TIME
else
    TIME_LIMIT=$LATTICE_TIME
fi

# Update SLURM job name
scontrol update JobId=$SLURM_JOB_ID Name="$JOB_NAME"

# Calculate wall time in seconds
# Parse time format (D-HH:MM:SS or HH:MM:SS)
parse_time_to_seconds() {
    local t="$1"
    local days=0 hours=0 mins=0 secs=0

    if [[ "$t" == *-* ]]; then
        days=$(echo "$t" | cut -d'-' -f1)
        t=$(echo "$t" | cut -d'-' -f2)
    fi

    IFS=':' read -r hours mins secs <<< "$t"
    echo $((days*86400 + hours*3600 + mins*60 + secs))
}

if [ -n "$SLURM_JOB_END_TIME" ]; then
    JOB_START=$(date +%s)
    WALL_TIME=$((SLURM_JOB_END_TIME - JOB_START))
else
    WALL_TIME=$(parse_time_to_seconds "$TIME_LIMIT")
fi
export WALL_TIME

echo "========================================================================"
echo "Array Task: $SLURM_ARRAY_TASK_ID / $NUM_CONFIGS"
echo "Job Name: $JOB_NAME"
echo "========================================================================"
echo ""
echo "Configuration:"
echo "  Origin:    $ORIGIN"
echo "  Wake:      $WAKE"
echo "  IBS:       $IBS"
echo "  Damper:    $DAMPER"
echo "  Jitter:    $JITTER"
echo "  Particles: $PARTICLES"
echo "  Turns:     $TURNS"
echo "  Wall time: $WALL_TIME seconds"
echo ""
echo "Start Time: $(date)"
echo "Node: $SLURM_NODELIST"
echo ""

mkdir -p logs

# Load environment
module purge
CONDA_BASE="/pbs/software/redhat-9-x86_64/anaconda/3.11"
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate "$ENV_PATH"

export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=8

echo "Starting simulation..."
echo ""

srun --mpi=pmix -n 4 python run_simulation.py \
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

SRUN_PID=$!
wait $SRUN_PID
EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "Task $SLURM_ARRAY_TASK_ID completed with exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo "========================================================================"

# Auto-resubmit if interrupted
CURRENT_EXP_ID=""
if [ -f ".current_exp_id" ]; then
    CURRENT_EXP_ID=$(cat .current_exp_id)
fi

if [ "$AUTO_RESUBMIT" -eq 1 ] && [ -n "$CURRENT_EXP_ID" ]; then
    EXP_STATUS=$(python -c "
import json, os
exp_id = '$CURRENT_EXP_ID'
metadata_file = f'/pbs/throng/m4cast/projects/fcc-ee/experiments/{exp_id}/metadata.json'
if os.path.exists(metadata_file):
    with open(metadata_file) as f:
        print(json.load(f).get('status', 'unknown'))
" 2>/dev/null)

    if [ "$EXP_STATUS" = "interrupted" ]; then
        echo ""
        echo "AUTO-RESUBMIT: Experiment interrupted, resubmitting..."

        # Set time limit based on origin for resume
        if [ "$ORIGIN" = "map" ]; then
            RESUME_TIME=$MAP_TIME
        else
            RESUME_TIME=$LATTICE_TIME
        fi

        sbatch --time=$RESUME_TIME \
               --partition=$PARTITION \
               --qos=$QOS \
               --job-name="${JOB_NAME}_resume" \
               --export=ALL,RESUME=$CURRENT_EXP_ID,AUTO_RESUBMIT=1 \
               submit_single.sh

        echo "Submitted resume job for: $CURRENT_EXP_ID"
    fi
fi

exit $EXIT_CODE
