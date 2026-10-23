#!/bin/bash
# XSH name=tmci_v20 time=01-00:00:00 ntasks=4 cpus=8 mem=64G signal=B:USR1@300

# ============================================================================
# FCCee Collective Effects Simulation - v20 (TMCI intensity scan)
# Fixed injection energy (20 GeV, Z mode), variable bunch intensity
# Transverse cross-moments computed every turn for TMCI FFT analysis
# ============================================================================
#
# Usage:
#   # New simulation at Np = 5e10
#   tools/xsh-submit code/submit_single.sh INTENSITY=5e10
#
#   # Multiple intensity scan points (launch separately)
#   for NP in 1e10 2e10 5e10 1e11 2e11; do
#       tools/xsh-submit code/submit_single.sh INTENSITY=$NP WAKE=1 IBS=1
#   done
#
#   # Resume interrupted simulation
#   tools/xsh-submit code/submit_single.sh RESUME=w1_i1_d0_n5_map_z_20260101_120000
#
# ============================================================================

source _job_env.sh || exit 3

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
RESUME=${RESUME:-}
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}
MOMENTS=${MOMENTS:-1}
MAX_MOM_ORDER=${MAX_MOM_ORDER:-10}

if [ -n "${SLURM_JOB_END_TIME:-}" ]; then
    WALL_TIME=$((SLURM_JOB_END_TIME - $(date +%s)))
else
    WALL_TIME=86400   # 24 h default
fi
export WALL_TIME

# Print job information
echo "========================================================================"
echo "Job ID: $XSH_JOB_ID"
echo "Job Name: $XSH_JOB_NAME"
echo "Node: $(hostname)"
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

RSB_SCRIPT="submit_single.sh"
source _resubmit_lib.sh
rsb_install_trap

echo "Python version:"
python --version
echo ""

echo "Parallel Configuration:"
echo "  MPI ranks: $XSH_NTASKS"
echo "  OMP threads per rank: $OMP_NUM_THREADS"
echo "  Total cores: $((XSH_NTASKS * OMP_NUM_THREADS))"
echo ""

echo "========================================================================"
echo "Starting simulation..."
echo "========================================================================"
echo ""

# Build command based on resume mode
if [ -n "$RESUME" ]; then
    echo "Resuming from experiment: $RESUME"
    mpirun -n $XSH_NTASKS python run_simulation.py \
        --resume "$RESUME" \
        --comp $XSH_SITE \
        --wall-time $WALL_TIME &
else
    # Build intensity flag (optional)
    INTENSITY_FLAG=""
    if [ -n "$INTENSITY" ]; then
        INTENSITY_FLAG="--intensity $INTENSITY"
    fi

    mpirun -n $XSH_NTASKS python run_simulation.py \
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
        --comp $XSH_SITE \
        --wall-time $WALL_TIME &
fi

SRUN_PID=$!
rsb_wait "$SRUN_PID"        # sets EXIT_CODE; survives the USR1 trap interrupting wait

echo ""
echo "========================================================================"
echo "Job completed with exit code: $EXIT_CODE"
echo "End Time: $(date)"
echo "========================================================================"

rsb_finalize               # resubmit if Python self-interrupted or crashed after a checkpoint

exit $EXIT_CODE
