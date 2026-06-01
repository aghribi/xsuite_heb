#!/bin/bash
#SBATCH --job-name=v20_test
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
# V20 fast test job (TMCI, moments computation)
#
# Stage 1 (static)  — no xsuite, no MPI; runs immediately on login node too:
#   python test_v20.py --stage static
#
# Stage 2A: short run with wake=1, intensity=5e10, moments=1
# Stage 2B: short run with wake=0, intensity=5e10 (baseline)
# Stage 3:  validate both HDF5 outputs with test_v20.py --stage runtime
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
echo "V20 TEST JOB"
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
python test_v20.py --stage static
STATIC_EXIT=$?

if [ $STATIC_EXIT -ne 0 ]; then
    echo ""
    echo "STAGE 1 FAILED — aborting runtime stage."
    exit $STATIC_EXIT
fi

# ── Stage 2A: short run with wake=1, intensity=5e10 ─────────────────────────
echo ""
echo "--------------------------------------------------------------------"
echo "STAGE 2A — Short run: wake=1, intensity=5e10, $TURNS turns"
echo "--------------------------------------------------------------------"

mpirun -n 4 python run_simulation.py \
    --wake 1 \
    --ibs 0 \
    --damper 0 \
    --intensity 5e10 \
    --moments 1 \
    --max_mom_order 10 \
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

EXP_ID_A=""
if [ -f "_experiments/exp_id_${SLURM_JOB_ID}" ]; then
    EXP_ID_A=$(cat "_experiments/exp_id_${SLURM_JOB_ID}")
elif [ -f ".current_exp_id" ]; then
    EXP_ID_A=$(cat .current_exp_id)
fi
echo "Experiment ID (wake=1): $EXP_ID_A"

H5_WAKE=""
if [ -n "$EXP_ID_A" ]; then
    H5_WAKE="/sps/m4cast/FCCee/_results/_results_ccin2p3/${EXP_ID_A}/data/output_combined.h5"
fi

# ── Stage 2B: short run with wake=0 (baseline) ──────────────────────────────
echo ""
echo "--------------------------------------------------------------------"
echo "STAGE 2B — Short run: wake=0, intensity=5e10, $TURNS turns"
echo "--------------------------------------------------------------------"

mpirun -n 4 python run_simulation.py \
    --wake 0 \
    --ibs 0 \
    --damper 0 \
    --intensity 5e10 \
    --moments 1 \
    --max_mom_order 10 \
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
if [ -f "_experiments/exp_id_${SLURM_JOB_ID}" ]; then
    EXP_ID_B=$(cat "_experiments/exp_id_${SLURM_JOB_ID}")
elif [ -f ".current_exp_id" ]; then
    EXP_ID_B=$(cat .current_exp_id)
fi
echo "Experiment ID (wake=0): $EXP_ID_B"

H5_NOWAKE=""
if [ -n "$EXP_ID_B" ]; then
    H5_NOWAKE="/sps/m4cast/FCCee/_results/_results_ccin2p3/${EXP_ID_B}/data/output_combined.h5"
fi

# ── Stage 3: runtime validation ──────────────────────────────────────────────
echo ""
echo "--------------------------------------------------------------------"
echo "STAGE 3 — Runtime HDF5 validation"
echo "--------------------------------------------------------------------"

python test_v20.py --stage runtime \
    --h5_wake "$H5_WAKE" \
    --h5_nowake "$H5_NOWAKE"
RUNTIME_EXIT=$?

# ── Summary ──────────────────────────────────────────────────────────────────
echo ""
echo "========================================================================"
echo "TEST SUMMARY"
echo "  Stage 1 (static):  exit $STATIC_EXIT"
echo "  Stage 2A (wake=1): exit $RUN_A_EXIT"
echo "  Stage 2B (wake=0): exit $RUN_B_EXIT"
echo "  Stage 3 (runtime): exit $RUNTIME_EXIT"
echo "End Time: $(date)"
echo "========================================================================"

FINAL=0
for CODE in $STATIC_EXIT $RUN_A_EXIT $RUN_B_EXIT $RUNTIME_EXIT; do
    [ "$CODE" -ne 0 ] && FINAL=$CODE
done
exit $FINAL
