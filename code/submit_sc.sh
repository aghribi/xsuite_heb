#!/bin/bash
#SBATCH --job-name=sc_v21
#SBATCH --output=logs/fccee_sc_%j.out
#SBATCH --error=logs/fccee_sc_%j.err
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
# FCCee Collective Effects — Space charge + interplay (v21)
# Fixed injection energy, Z mode, 60 000 turns, lattice origin
# SC requires origin=lattice (incompatible with map)
# Focus: SC-induced tune spread, tune footprint, Montague detuning
#
# Physics matrix:
#   SR+SC                : WAKE=0 IBS=0 SC=1
#   SR+Wake+SC           : WAKE=1 IBS=0 SC=1
#   SR+IBS+SC            : WAKE=0 IBS=1 SC=1
#   SR+Wake+IBS+SC       : WAKE=1 IBS=1 SC=1  (full interplay)
#   SR only (reference)  : WAKE=0 IBS=0 SC=0
#
# Launch matrix:
#   for W in 0 1; do for I in 0 1; do
#     sbatch --export=ALL,WAKE=$W,IBS=$I,SC=1 submit_sc.sh
#   done; done
#   sbatch --export=ALL,WAKE=0,IBS=0,SC=0 submit_sc.sh  # SC-off reference
#
# Resume:
#   sbatch --export=ALL,RESUME=<exp_id> submit_sc.sh
# ============================================================================

WAKE=${WAKE:-1}
IBS=${IBS:-1}
DAMPER=${DAMPER:-0}
SC=${SC:-1}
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
echo "Scenario: interplay+SC  Wake=$WAKE IBS=$IBS SC=$SC"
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
    mpirun -n 4 python run_simulation.py \
        --scenario interplay \
        --wake $WAKE --ibs $IBS --damper $DAMPER \
        --space_charge $SC \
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
        sbatch --export=ALL,RESUME=$CURRENT_EXP_ID,AUTO_RESUBMIT=1 submit_sc.sh
    fi
fi

exit $EXIT_CODE
