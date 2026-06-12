#!/bin/bash
#SBATCH --job-name=tmci_v21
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
# FCCee Collective Effects — TMCI intensity scan (v21)
# Fixed injection energy, Z mode, map origin, 60 000 turns
# Variable bunch population 1e10 → 5e11 particles
# Transverse cross-moments saved every turn for FFT modal analysis
#
# Suggested scan points (in units of 1e10):
#   for NP in 2.5e11 3.5e11 4.5e11; do
#       sbatch --export=ALL,INTENSITY=$NP submit_tmci.sh
#   done
#
# Resume:
#   sbatch --export=ALL,RESUME=<exp_id> submit_tmci.sh
# ============================================================================

WAKE=${WAKE:-1}
IBS=${IBS:-1}
DAMPER=${DAMPER:-0}
CHROMA=${CHROMA:-0}            # 1=natural chromaticity (default), 0=zero (pure baseline)
INTENSITY=${INTENSITY:-}       # e.g. 5e10; empty = default from param table
PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-60000}
MOMENTS=${MOMENTS:-1}
MAX_MOM_ORDER=${MAX_MOM_ORDER:-10}
CHUNK_SIZE=${CHUNK_SIZE:-100}      # turns/chunk; [100,128]: >=100 for NAFF tune resolution, <=128 to fit monitor in 64G
COMPUTE_TUNES=${COMPUTE_TUNES:-1}  # TMCI: per-particle tunes on (tune footprint / mode coupling)
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
COMP=${COMP:-ccin2p3}
RESUME=${RESUME:-}
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}

WALL_TIME=86400
export WALL_TIME

echo "========================================================================"
echo "Job ID: $SLURM_JOB_ID  Node: $SLURM_NODELIST  Start: $(date)"
echo "Scenario: tmci  Wake=$WAKE IBS=$IBS Damper=$DAMPER Chroma=$CHROMA  Intensity=${INTENSITY:-default}"
echo "========================================================================"
mkdir -p logs

trap 'echo "SIGUSR1 received"' USR1

module purge
CONDA_BASE="/pbs/software/redhat-9-x86_64/anaconda/3.11"
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate "$ENV_PATH"

export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=8
export HDF5_USE_FILE_LOCKING=FALSE

if [ -n "$RESUME" ]; then
    mpirun -n 4 python run_simulation.py \
        --resume "$RESUME" --comp $COMP --wall-time $WALL_TIME &
else
    INTENSITY_FLAG=""
    [ -n "$INTENSITY" ] && INTENSITY_FLAG="--intensity $INTENSITY"

    mpirun -n 4 python run_simulation.py \
        --scenario tmci \
        --wake $WAKE --ibs $IBS --damper $DAMPER \
        --chromaticity $CHROMA \
        $INTENSITY_FLAG \
        --moments $MOMENTS --max_mom_order $MAX_MOM_ORDER \
        --chunk_size $CHUNK_SIZE --compute_tunes $COMPUTE_TUNES \
        --particles $PARTICLES --turns $TURNS \
        --mode $MODE --kernel $KERNEL --comp $COMP \
        --wall-time $WALL_TIME &
fi

SRUN_PID=$!
wait $SRUN_PID
EXIT_CODE=$?

echo "Job ended exit=$EXIT_CODE at $(date)"

CURRENT_EXP_ID=""
EXP_ID_FILE="_experiments/exp_id_${SLURM_JOB_ID}"
[ -f "$EXP_ID_FILE" ] && CURRENT_EXP_ID=$(cat "$EXP_ID_FILE")

if [ "$AUTO_RESUBMIT" -eq 1 ] && [ -n "$CURRENT_EXP_ID" ]; then
    EXP_STATUS=$(python -c "
import json, os
mf = '/pbs/throng/m4cast/projects/fcc-ee/experiments/$CURRENT_EXP_ID/metadata.json'
print(json.load(open(mf)).get('status','unknown') if os.path.exists(mf) else 'unknown')
" 2>/dev/null)
    if [ "$EXP_STATUS" = "interrupted" ] || [ "$EXIT_CODE" -eq 2 ]; then
        echo "Auto-resubmitting $CURRENT_EXP_ID..."
        sbatch --export=ALL,RESUME=$CURRENT_EXP_ID,AUTO_RESUBMIT=1 submit_tmci.sh
    fi
fi

exit $EXIT_CODE
