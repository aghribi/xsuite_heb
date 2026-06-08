#!/bin/bash
#SBATCH --job-name=inpl_v21
#SBATCH --output=logs/fccee_inpl_%j.out
#SBATCH --error=logs/fccee_inpl_%j.err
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
# FCCee Collective Effects — Interplay study (v21)
# Fixed injection energy, Z mode, 60 000 turns, lattice origin
# Vary: SR / +wake / +IBS / +long.jitter / +trans.jitter / combinations
#
# Physics matrix (suggested parameter sweep):
#   SR only              : WAKE=0 IBS=0 JITTER_L=0 JITTER_T=0
#   SR+Wake              : WAKE=1 IBS=0 JITTER_L=0 JITTER_T=0
#   SR+IBS               : WAKE=0 IBS=1 JITTER_L=0 JITTER_T=0
#   SR+Wake+IBS          : WAKE=1 IBS=1 JITTER_L=0 JITTER_T=0
#   SR+LongJitter        : WAKE=0 IBS=0 JITTER_L=1 JITTER_T=0
#   SR+TransJitter       : WAKE=0 IBS=0 JITTER_L=0 JITTER_T=1
#   SR+Wake+IBS+LongJitt : WAKE=1 IBS=1 JITTER_L=1 JITTER_T=0
#   SR+Wake+IBS+TransJitt: WAKE=1 IBS=1 JITTER_L=0 JITTER_T=1
#   SR+Wake+IBS+Both     : WAKE=1 IBS=1 JITTER_L=1 JITTER_T=1
#
# Launch full matrix:
#   for W in 0 1; do for I in 0 1; do for JL in 0 1; do for JT in 0 1; do
#     sbatch --export=ALL,WAKE=$W,IBS=$I,JITTER_L=$JL,JITTER_T=$JT submit_interplay.sh
#   done; done; done; done
#
# Resume:
#   sbatch --export=ALL,RESUME=<exp_id> submit_interplay.sh
# ============================================================================

WAKE=${WAKE:-1}
IBS=${IBS:-1}
DAMPER=${DAMPER:-0}
JITTER_L=${JITTER_L:-0}
JITTER_L_AMP=${JITTER_L_AMP:-1.0}
JITTER_T=${JITTER_T:-0}
JITTER_T_AMP=${JITTER_T_AMP:-1.0}
ORIGIN=${ORIGIN:-}
SPACE_CHARGE=${SPACE_CHARGE:-}
PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-60000}
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
COMP=${COMP:-ccin2p3}
RESUME=${RESUME:-}
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}

WALL_TIME=86400
export WALL_TIME

echo "========================================================================"
echo "Job ID: $SLURM_JOB_ID  Node: $SLURM_NODELIST  Start: $(date)"
echo "Scenario: interplay  Wake=$WAKE IBS=$IBS JL=$JITTER_L JT=$JITTER_T"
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
    ORIGIN_FLAG=""
    [ -n "$ORIGIN" ] && ORIGIN_FLAG="--origin $ORIGIN"
    SC_FLAG=""
    [ -n "$SPACE_CHARGE" ] && SC_FLAG="--space_charge $SPACE_CHARGE"

    mpirun -n 4 python run_simulation.py \
        --scenario interplay \
        --wake $WAKE --ibs $IBS --damper $DAMPER \
        --jitter_l $JITTER_L --jitter_l_amplitude $JITTER_L_AMP \
        --jitter_t $JITTER_T --jitter_t_amplitude $JITTER_T_AMP \
        $ORIGIN_FLAG $SC_FLAG \
        --particles $PARTICLES --turns $TURNS \
        --mode $MODE --kernel $KERNEL --comp $COMP \
        --wall-time $WALL_TIME &
fi

SRUN_PID=$!
wait $SRUN_PID
EXIT_CODE=$?

echo "Job ended exit=$EXIT_CODE at $(date)"

# Auto-resubmit on timeout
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
        sbatch --export=ALL,RESUME=$CURRENT_EXP_ID,AUTO_RESUBMIT=1 submit_interplay.sh
    fi
fi

exit $EXIT_CODE
