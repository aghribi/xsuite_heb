#!/bin/bash
#SBATCH --job-name=test_live
#SBATCH --output=logs/test_live_%j.out
#SBATCH --error=logs/test_live_%j.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=0-00:30:00
#SBATCH --qos=normal
#SBATCH --partition=htc
#SBATCH --nodes=1
#SBATCH --ntasks=4
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G

# ============================================================================
# Light Validation Test for H5 Live File System
# ============================================================================
# Tests:
#   1. Dual file system (output_live.h5 + output_combined.h5)
#   2. Status files (.running, .completed, etc.)
#   3. Compute metadata recording
#   4. Checkpoint writing to live file
# ============================================================================

# Light parameters for quick validation
WAKE=0
IBS=0
DAMPER=0
JITTER=0
ORIGIN=map
RAMP=1
PARTICLES=10000      # Very light - just 10k particles
TURNS=500            # Short run - 500 turns
MODE=z
KERNEL=omp
COMP=ccin2p3
AUTO_RESUBMIT=0      # Don't auto-resubmit for test

# Calculate wall time
SLURM_TIMELIMIT=${SLURM_JOB_END_TIME:-}
if [ -n "$SLURM_TIMELIMIT" ]; then
    JOB_START=$(date +%s)
    JOB_END=$SLURM_TIMELIMIT
    WALL_TIME=$((JOB_END - JOB_START))
else
    WALL_TIME=1800  # 30 min fallback
fi
export WALL_TIME

echo "========================================================================"
echo "VALIDATION TEST: Live H5 File System"
echo "========================================================================"
echo "Job ID: $SLURM_JOB_ID"
echo "Start Time: $(date)"
echo ""
echo "Light Configuration:"
echo "  Particles: $PARTICLES (light for quick test)"
echo "  Turns: $TURNS"
echo "  Origin: $ORIGIN"
echo "  Wall time: $WALL_TIME seconds"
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
export OMP_NUM_THREADS=4

echo "Starting light validation test..."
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
    --wall-time $WALL_TIME \
    --checkpoint-interval 300 &  # Checkpoint every 5 min for testing

SRUN_PID=$!
wait $SRUN_PID
EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "VALIDATION TEST COMPLETE"
echo "Exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo ""

# Check results
if [ -f ".current_exp_id" ]; then
    EXP_ID=$(cat .current_exp_id)
    DATA_DIR="/sps/m4cast/FCCee/_results/_results_ccin2p3/$EXP_ID/data"

    echo "Checking results for: $EXP_ID"
    echo ""

    # Check status file
    if [ -f "$DATA_DIR/.completed" ]; then
        echo "  Status file: .completed EXISTS"
    elif [ -f "$DATA_DIR/.running" ]; then
        echo "  Status file: .running EXISTS"
    elif [ -f "$DATA_DIR/.interrupted" ]; then
        echo "  Status file: .interrupted EXISTS"
    elif [ -f "$DATA_DIR/.failed" ]; then
        echo "  Status file: .failed EXISTS"
    else
        echo "  Status file: MISSING"
    fi

    # Check live file
    if [ -f "$DATA_DIR/output_live.h5" ]; then
        LIVE_SIZE=$(stat -c%s "$DATA_DIR/output_live.h5" 2>/dev/null || echo "0")
        echo "  Live file: EXISTS ($LIVE_SIZE bytes)"
    else
        echo "  Live file: MISSING"
    fi

    # Check combined file
    if [ -f "$DATA_DIR/output_combined.h5" ]; then
        COMBINED_SIZE=$(stat -c%s "$DATA_DIR/output_combined.h5" 2>/dev/null || echo "0")
        echo "  Combined file: EXISTS ($COMBINED_SIZE bytes)"
    else
        echo "  Combined file: MISSING (expected if job completed normally)"
    fi

    echo ""
    echo "Try reading live file:"
    python -c "
import h5py
import os
data_dir = '$DATA_DIR'
live_file = os.path.join(data_dir, 'output_live.h5')
if os.path.exists(live_file):
    try:
        with h5py.File(live_file, 'r') as f:
            print(f'  Groups: {list(f.keys())}')
            if 'bunch' in f:
                print(f'  Bunch datasets: {list(f[\"bunch\"].keys())[:5]}...')
            if 'metadata' in f:
                turn = f['metadata/current_turn'][()]
                total = f['metadata/total_turns'][()]
                print(f'  Progress: {turn}/{total} turns')
        print('  LIVE FILE READABLE')
    except Exception as e:
        print(f'  Error reading: {e}')
else:
    print('  Live file not found')
" 2>&1 || echo "  Python check failed"
fi

echo "========================================================================"
exit $EXIT_CODE
