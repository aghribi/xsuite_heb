#!/bin/bash
#SBATCH --job-name=v21_test
#SBATCH --output=logs/test_%j.out
#SBATCH --error=logs/test_%j.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=01:00:00
#SBATCH --qos=flash
#SBATCH --partition=flash
#SBATCH --nodes=1
#SBATCH --ntasks=4
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G

# ============================================================================
# V21 test job — flash partition (1-hour limit, fast scheduling)
#
# Validates all three scenarios with minimal turns/particles:
#   Stage 1  — static source checks (test_v21.py --stage static)
#   Stage 2A — TMCI:      map, wake+IBS, 100 turns, 10k particles
#   Stage 2B — Interplay: lattice, wake+IBS+SC, 100 turns, 10k particles
#              (key test: validates SC fix — SC installed before wake/IBS)
#   Stage 2C — Ramp:      lattice, SR only, 200 turns, 10k particles
#   Stage 3  — runtime HDF5 validation (test_v21.py --stage runtime)
#
# Usage:
#   sbatch submit_test.sh
# ============================================================================

PARTICLES=10000
TURNS_TMCI=100
TURNS_INPL=100
TURNS_RAMP=200
MODE=z
KERNEL=omp
COMP=ccin2p3
WALL_TIME=3600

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
echo "V21 TEST JOB (flash partition)"
echo "Job ID : $SLURM_JOB_ID   Node: $SLURM_NODELIST   Start: $(date)"
echo "Env    : $CONDA_PREFIX"
echo "========================================================================"
echo ""

# ── Stage 1: static checks ───────────────────────────────────────────────────
echo "--------------------------------------------------------------------"
echo "STAGE 1 — Static source + input checks (test_v21.py)"
echo "--------------------------------------------------------------------"
python test_v21.py --stage static
STATIC_EXIT=$?

if [ $STATIC_EXIT -ne 0 ]; then
    echo "STAGE 1 FAILED — aborting."
    exit $STATIC_EXIT
fi

# helper: capture exp_id written by run_simulation.py
get_exp_id() {
    local job_id=$1
    local file="_experiments/exp_id_${job_id}"
    [ -f "$file" ] && cat "$file" || echo ""
}

# ── Stage 2A: TMCI (map, no SC) ──────────────────────────────────────────────
echo ""
echo "--------------------------------------------------------------------"
echo "STAGE 2A — TMCI: map, wake+IBS, intensity=5e10, $TURNS_TMCI turns"
echo "--------------------------------------------------------------------"

mpirun -n 4 python run_simulation.py \
    --scenario tmci \
    --intensity 5e10 \
    --particles $PARTICLES \
    --turns $TURNS_TMCI \
    --mode $MODE --kernel $KERNEL --comp $COMP \
    --no-checkpoint --wall-time $WALL_TIME

EXIT_A=$?
EXP_A=$(get_exp_id $SLURM_JOB_ID)
H5_A="/sps/m4cast/FCCee/_results/_results_ccin2p3/${EXP_A}/data/output_combined.h5"
echo "Stage 2A: exit=$EXIT_A  exp_id=$EXP_A"

# ── Stage 2B: Interplay with SC (key test for SC fix) ────────────────────────
echo ""
echo "--------------------------------------------------------------------"
echo "STAGE 2B — Interplay: lattice, wake+IBS+SC, $TURNS_INPL turns"
echo "           (validates SC installed before wake — fix for WakeFromTable.copy())"
echo "--------------------------------------------------------------------"

mpirun -n 4 python run_simulation.py \
    --scenario interplay \
    --wake 1 --ibs 1 --space_charge 1 \
    --particles $PARTICLES \
    --turns $TURNS_INPL \
    --mode $MODE --kernel $KERNEL --comp $COMP \
    --no-checkpoint --wall-time $WALL_TIME

EXIT_B=$?
EXP_B=$(get_exp_id $SLURM_JOB_ID)
H5_B="/sps/m4cast/FCCee/_results/_results_ccin2p3/${EXP_B}/data/output_combined.h5"
echo "Stage 2B: exit=$EXIT_B  exp_id=$EXP_B"

# ── Stage 2C: Ramp (lattice, SR only) ────────────────────────────────────────
echo ""
echo "--------------------------------------------------------------------"
echo "STAGE 2C — Ramp: lattice, SR only, $TURNS_RAMP turns"
echo "--------------------------------------------------------------------"

mpirun -n 4 python run_simulation.py \
    --scenario ramp \
    --wake 0 --ibs 0 \
    --particles $PARTICLES \
    --turns $TURNS_RAMP \
    --mode $MODE --kernel $KERNEL --comp $COMP \
    --no-checkpoint --wall-time $WALL_TIME

EXIT_C=$?
EXP_C=$(get_exp_id $SLURM_JOB_ID)
H5_C="/sps/m4cast/FCCee/_results/_results_ccin2p3/${EXP_C}/data/output_combined.h5"
echo "Stage 2C: exit=$EXIT_C  exp_id=$EXP_C"

# ── Stage 3: runtime HDF5 validation ─────────────────────────────────────────
echo ""
echo "--------------------------------------------------------------------"
echo "STAGE 3 — Runtime HDF5 validation"
echo "--------------------------------------------------------------------"

RUNTIME_EXIT=0

if [ $EXIT_B -eq 0 ] && [ -f "$H5_B" ]; then
    echo "Validating interplay+SC output..."
    python test_v21.py --stage runtime --h5 "$H5_B" --scenario interplay
    R=$?; [ $R -ne 0 ] && RUNTIME_EXIT=$R
else
    echo "Skipping interplay HDF5 validation (run failed or file missing)"
fi

if [ $EXIT_A -eq 0 ] && [ -f "$H5_A" ]; then
    echo "Validating TMCI output..."
    python test_v21.py --stage runtime --h5 "$H5_A" --scenario tmci
    R=$?; [ $R -ne 0 ] && RUNTIME_EXIT=$R
fi

# ── Summary ───────────────────────────────────────────────────────────────────
echo ""
echo "========================================================================"
echo "TEST SUMMARY"
echo "  Stage 1  (static):          exit $STATIC_EXIT"
echo "  Stage 2A (tmci):            exit $EXIT_A  exp=$EXP_A"
echo "  Stage 2B (interplay+SC):    exit $EXIT_B  exp=$EXP_B  ← SC fix test"
echo "  Stage 2C (ramp):            exit $EXIT_C  exp=$EXP_C"
echo "  Stage 3  (runtime valid.):  exit $RUNTIME_EXIT"
echo "End Time: $(date)"
echo "========================================================================"

FINAL=0
for CODE in $STATIC_EXIT $EXIT_A $EXIT_B $EXIT_C $RUNTIME_EXIT; do
    [ "$CODE" -ne 0 ] && FINAL=$CODE
done
exit $FINAL
