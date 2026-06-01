#!/bin/bash
#SBATCH --job-name=v19_test
#SBATCH --output=logs/test_%j.out
#SBATCH --error=logs/test_%j.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=0-00:20:00
#SBATCH --qos=normal
#SBATCH --partition=htc
#SBATCH --nodes=1
#SBATCH --ntasks=4
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G

# ============================================================================
# V19 fast test job
#
# Stage 1 (static)  — no xsuite, no MPI; runs immediately on login node too:
#   python test_v19.py --stage static
#
# Stage 2 (runtime) — two short MPI runs (50 turns, 10k particles):
#   run A: jitter=1, jitter_amplitude=1.0
#   run B: jitter=0
#   Then validate both HDF5 outputs with test_v19.py --stage runtime
#
# Usage:
#   sbatch submit_test.sh
# ============================================================================

PARTICLES=10000
TURNS=50
MODE=z
ORIGIN=map
KERNEL=omp
COMP=ccin2p3
WALL_TIME=1200   # 20 min in seconds

mkdir -p logs

# ── environment ──────────────────────────────────────────────────────────────
module purge
CONDA_BASE="/pbs/software/redhat-9-x86_64/anaconda/3.11"
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate "$ENV_PATH"

export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=8
export HDF5_USE_FILE_LOCKING=FALSE

echo "========================================================================"
echo "V19 TEST JOB"
echo "Job ID    : $SLURM_JOB_ID"
echo "Node      : $SLURM_NODELIST"
echo "Start     : $(date)"
echo "Env       : $CONDA_PREFIX"
echo "Particles : $PARTICLES  |  Turns: $TURNS  |  Origin: $ORIGIN"
echo "========================================================================"
echo ""

# ── Stage 1: static checks (no MPI) ─────────────────────────────────────────
echo "--------------------------------------------------------------------"
echo "STAGE 1 — Static source checks"
echo "--------------------------------------------------------------------"
python test_v19.py --stage static
STATIC_EXIT=$?

if [ $STATIC_EXIT -ne 0 ]; then
    echo ""
    echo "STAGE 1 FAILED — aborting runtime stage."
    exit $STATIC_EXIT
fi

# ── Stage 2A: short simulation with jitter=1 ─────────────────────────────────
echo ""
echo "--------------------------------------------------------------------"
echo "STAGE 2A — Short run: jitter=1, jitter_amplitude=1.0, $TURNS turns"
echo "--------------------------------------------------------------------"

mpirun -n 4 python run_simulation.py \
    --wake 0 \
    --ibs 0 \
    --damper 0 \
    --jitter 1 \
    --jitter_amplitude 1.0 \
    --origin $ORIGIN \
    --particles $PARTICLES \
    --turns $TURNS \
    --mode $MODE \
    --kernel $KERNEL \
    --comp $COMP \
    --no-checkpoint \
    --wall-time $WALL_TIME

RUN_A_EXIT=$?
echo "Stage 2A exit code: $RUN_A_EXIT"

# Capture the experiment ID written by Python
EXP_ID_A=""
if [ -f ".current_exp_id" ]; then
    EXP_ID_A=$(cat .current_exp_id)
fi
echo "Experiment ID (jitter=1): $EXP_ID_A"

# Resolve HDF5 path for run A
H5_JITTER=""
if [ -n "$EXP_ID_A" ]; then
    H5_JITTER="/sps/m4cast/FCCee/_results/_results_ccin2p3/${EXP_ID_A}/data/output_combined.h5"
fi

# ── Stage 2B: short simulation with jitter=0 ─────────────────────────────────
echo ""
echo "--------------------------------------------------------------------"
echo "STAGE 2B — Short run: jitter=0, $TURNS turns"
echo "--------------------------------------------------------------------"

mpirun -n 4 python run_simulation.py \
    --wake 0 \
    --ibs 0 \
    --damper 0 \
    --jitter 0 \
    --jitter_amplitude 0.0 \
    --origin $ORIGIN \
    --particles $PARTICLES \
    --turns $TURNS \
    --mode $MODE \
    --kernel $KERNEL \
    --comp $COMP \
    --no-checkpoint \
    --wall-time $WALL_TIME

RUN_B_EXIT=$?
echo "Stage 2B exit code: $RUN_B_EXIT"

EXP_ID_B=""
if [ -f ".current_exp_id" ]; then
    EXP_ID_B=$(cat .current_exp_id)
fi
echo "Experiment ID (jitter=0): $EXP_ID_B"

H5_NO_JITTER=""
if [ -n "$EXP_ID_B" ]; then
    H5_NO_JITTER="/sps/m4cast/FCCee/_results/_results_ccin2p3/${EXP_ID_B}/data/output_combined.h5"
fi

# ── Stage 2: HDF5 validation ─────────────────────────────────────────────────
echo ""
echo "--------------------------------------------------------------------"
echo "STAGE 2  — Runtime HDF5 validation"
echo "  jitter=1 : $H5_JITTER"
echo "  jitter=0 : $H5_NO_JITTER"
echo "--------------------------------------------------------------------"

if [ $RUN_A_EXIT -ne 0 ] || [ $RUN_B_EXIT -ne 0 ]; then
    echo "One or both simulation runs failed — skipping HDF5 checks."
    python test_v19.py --stage static   # reprint static results for the log
    OVERALL_EXIT=1
else
    python test_v19.py --stage runtime \
        --h5-jitter    "$H5_JITTER" \
        --h5-no-jitter "$H5_NO_JITTER"
    RUNTIME_EXIT=$?
    OVERALL_EXIT=$((STATIC_EXIT + RUN_A_EXIT + RUN_B_EXIT + RUNTIME_EXIT))
fi

# ── Final verdict ─────────────────────────────────────────────────────────────
echo ""
echo "========================================================================"
echo "TEST SUMMARY"
echo "  Stage 1  (static)     : $([ $STATIC_EXIT -eq 0 ] && echo PASS || echo FAIL)"
echo "  Stage 2A (jitter=1)   : $([ $RUN_A_EXIT  -eq 0 ] && echo PASS || echo FAIL)"
echo "  Stage 2B (jitter=0)   : $([ $RUN_B_EXIT  -eq 0 ] && echo PASS || echo FAIL)"
echo "  Stage 2  (HDF5 valid) : $([ ${RUNTIME_EXIT:-1} -eq 0 ] && echo PASS || echo FAIL)"
echo "End: $(date)"
echo "========================================================================"

exit $OVERALL_EXIT
