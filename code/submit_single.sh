#!/bin/bash
#SBATCH --job-name=tmci_v20
#SBATCH --output=logs/fccee_tmci_%j.out
#SBATCH --error=logs/fccee_tmci_%j.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=01-00:00:00
#SBATCH --qos=normal
#SBATCH --partition=htc
#SBATCH --nodes=1
#SBATCH --ntasks=4
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G

# ============================================================================
# FCCee Collective Effects Simulation - v20 (TMCI intensity scan)
# Fixed injection energy (20 GeV, Z mode), variable bunch intensity
# Transverse cross-moments computed every turn for TMCI FFT analysis
# ============================================================================
#
# Usage:
#   # New simulation at Np = 5e10
#   sbatch --export=ALL,INTENSITY=5e10 submit_single.sh
#
#   # Multiple intensity scan points (launch separately)
#   for NP in 1e10 2e10 5e10 1e11 2e11; do
#       sbatch --export=ALL,INTENSITY=$NP,WAKE=1,IBS=1 submit_single.sh
#   done
#
#   # Resume interrupted simulation
#   sbatch --export=ALL,RESUME=w1_i1_d0_n5_map_z_20260101_120000 submit_single.sh
#
# ============================================================================

# Get parameters from environment or use defaults
WAKE=${WAKE:-1}
IBS=${IBS:-1}
DAMPER=${DAMPER:-0}
INTENSITY=${INTENSITY:-}        # physical bunch population (e.g. 5e10); empty = use default from param table
ORIGIN=${ORIGIN:-map}
PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-60000}
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
COMP=${COMP:-ccin2p3}
RESUME=${RESUME:-}
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}
MOMENTS=${MOMENTS:-1}
MAX_MOM_ORDER=${MAX_MOM_ORDER:-10}

# Calculate wall time in seconds from SLURM
SLURM_TIMELIMIT=${SLURM_JOB_END_TIME:-}
if [ -n "$SLURM_TIMELIMIT" ]; then
    JOB_START=$(date +%s)
    WALL_TIME=$((SLURM_TIMELIMIT - JOB_START))
else
    WALL_TIME=86400   # 24 h default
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
echo "  Intensity (Np): ${INTENSITY:-default from param table}"
echo "  Compute moments: $MOMENTS (order 0..$MAX_MOM_ORDER)"
echo "  Origin: $ORIGIN"
echo "  Macroparticles: $PARTICLES"
echo "  Turns: $TURNS"
echo "  Resume: ${RESUME:-none}"
echo "  Auto-resubmit: $AUTO_RESUBMIT"
echo ""

mkdir -p logs

# Trap SIGUSR1 from SLURM — not forwarded; Python uses wall-time detection
trap_handler() {
    echo ""
    echo "========================================================================"
    echo "SLURM TIMEOUT WARNING: Received SIGUSR1 (10 min before job end)"
    echo "NOT forwarding to Python - it uses wall-time detection for graceful shutdown"
    echo "========================================================================"
}
trap 'trap_handler' USR1

# Load environment
module purge
CONDA_BASE="/pbs/software/redhat-9-x86_64/anaconda/3.11"
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate "$ENV_PATH"

echo "Conda environment: $CONDA_PREFIX"
which python

export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=8
export HDF5_USE_FILE_LOCKING=FALSE

echo "Python version:"
python --version
echo ""

echo "Parallel Configuration:"
echo "  MPI ranks: 4"
echo "  OMP threads per rank: $OMP_NUM_THREADS"
echo "  Total cores: $((4 * 8))"
echo ""

echo "========================================================================"
echo "Starting simulation..."
echo "========================================================================"
echo ""

# Build command based on resume mode
if [ -n "$RESUME" ]; then
    echo "Resuming from experiment: $RESUME"
    mpirun -n 4 python run_simulation.py \
        --resume "$RESUME" \
        --comp $COMP \
        --wall-time $WALL_TIME &
else
    # Build intensity flag (optional)
    INTENSITY_FLAG=""
    if [ -n "$INTENSITY" ]; then
        INTENSITY_FLAG="--intensity $INTENSITY"
    fi

    mpirun -n 4 python run_simulation.py \
        --wake $WAKE \
        --ibs $IBS \
        --damper $DAMPER \
        $INTENSITY_FLAG \
        --moments $MOMENTS \
        --max_mom_order $MAX_MOM_ORDER \
        --origin $ORIGIN \
        --particles $PARTICLES \
        --turns $TURNS \
        --mode $MODE \
        --kernel $KERNEL \
        --comp $COMP \
        --wall-time $WALL_TIME &
fi

SRUN_PID=$!
wait $SRUN_PID
EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "Job completed with exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo "========================================================================"

# Auto-resubmit if simulation was interrupted.
# New location: _experiments/exp_id_$SLURM_JOB_ID (kept permanently for tracking).
# Legacy location: .current_exp_id_$SLURM_JOB_ID in cwd (backward compat).
CURRENT_EXP_ID=""
EXP_ID_FILE_NEW="_experiments/exp_id_${SLURM_JOB_ID}"
EXP_ID_FILE_OLD=".current_exp_id_${SLURM_JOB_ID}"
if [ -f "$EXP_ID_FILE_NEW" ]; then
    CURRENT_EXP_ID=$(cat "$EXP_ID_FILE_NEW")
elif [ -f "$EXP_ID_FILE_OLD" ]; then
    CURRENT_EXP_ID=$(cat "$EXP_ID_FILE_OLD")
fi
rm -f "$EXP_ID_FILE_OLD"

if [ "$AUTO_RESUBMIT" -eq 1 ] && [ -n "$CURRENT_EXP_ID" ]; then
    EXP_STATUS=$(python -c "
import sys, json, os
exp_id = '$CURRENT_EXP_ID'
metadata_file = '/pbs/throng/m4cast/projects/fcc-ee/experiments/' + exp_id + '/metadata.json'
if os.path.exists(metadata_file):
    with open(metadata_file) as f:
        print(json.load(f).get('status', 'unknown'))
else:
    print('unknown')
" 2>&1)

    echo "Experiment: $CURRENT_EXP_ID"
    echo "Status: $EXP_STATUS (exit code: $EXIT_CODE)"

    if [ "$EXP_STATUS" = "interrupted" ] || [ "$EXIT_CODE" -eq 2 ]; then
        echo ""
        echo "========================================================================"
        echo "AUTO-RESUBMIT: Experiment $CURRENT_EXP_ID interrupted, resubmitting..."
        echo "========================================================================"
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
