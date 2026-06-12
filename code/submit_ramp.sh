#!/bin/bash
#SBATCH --job-name=ramp_v21
#SBATCH --output=logs/fccee_ramp_%j.out
#SBATCH --error=logs/fccee_ramp_%j.err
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
# FCCee Collective Effects — Energy ramp study (v21)
# 20 → 45.6 GeV, Z mode, lattice origin
# Uses cycle_Z_overshoot_no_wigglers.pickle (12 032 turns: plateau+ramp+flat-top)
#
# Physics matrix:
#   SR only              : WAKE=0 IBS=0 JITTER_L=0 JITTER_T=0
#   SR+Wake              : WAKE=1 IBS=0 JITTER_L=0 JITTER_T=0
#   SR+Wake+IBS          : WAKE=1 IBS=1 JITTER_L=0 JITTER_T=0
#   SR+Wake+IBS+LongJitt : WAKE=1 IBS=1 JITTER_L=1 JITTER_T=0
#   SR+Wake+IBS+TransJitt: WAKE=1 IBS=1 JITTER_L=0 JITTER_T=1
#   SR+Wake+IBS+Both     : WAKE=1 IBS=1 JITTER_L=1 JITTER_T=1
#
# Launch matrix:
#   sbatch --export=ALL,WAKE=0,IBS=0 submit_ramp.sh
#   sbatch --export=ALL,WAKE=1,IBS=0 submit_ramp.sh
#   sbatch --export=ALL,WAKE=1,IBS=1 submit_ramp.sh
#   sbatch --export=ALL,WAKE=1,IBS=1,JITTER_L=1 submit_ramp.sh
#   sbatch --export=ALL,WAKE=1,IBS=1,JITTER_T=1 submit_ramp.sh
#   sbatch --export=ALL,WAKE=1,IBS=1,JITTER_L=1,JITTER_T=1 submit_ramp.sh
#
# Resume:
#   sbatch --export=ALL,RESUME=<exp_id> submit_ramp.sh
# ============================================================================

WAKE=${WAKE:-0}
IBS=${IBS:-0}
DAMPER=${DAMPER:-0}
JITTER_L=${JITTER_L:-0}
JITTER_L_AMP=${JITTER_L_AMP:-1.0}
JITTER_T=${JITTER_T:-0}
JITTER_T_AMP=${JITTER_T_AMP:-1.0}
ORIGIN=${ORIGIN:-}           # empty = use scenario default (lattice); set to 'map' to override
RAMP_FILE=${RAMP_FILE:-}     # empty = use default pickle; set to override (e.g. _inputs/cycle_Z_overshoot_no_wigglers_v261.pickle)
PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-12032}        # full cycle: plateau + ramp + flat-top
MODE=${MODE:-z}
CHUNK_SIZE=${CHUNK_SIZE:-100}      # turns/chunk; window [100,128]: >=100 for tune resolution, <=128 to fit monitor in 64G
COMPUTE_TUNES=${COMPUTE_TUNES:-0}  # ramp: per-particle NAFF tunes off by default (expensive)
KERNEL=${KERNEL:-omp}
COMP=${COMP:-ccin2p3}
RESUME=${RESUME:-}
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}

WALL_TIME=86400
export WALL_TIME

echo "========================================================================"
echo "Job ID: $SLURM_JOB_ID  Node: $SLURM_NODELIST  Start: $(date)"
echo "Scenario: ramp  Wake=$WAKE IBS=$IBS JL=$JITTER_L JT=$JITTER_T  Turns=$TURNS  Origin=${ORIGIN:-default(lattice)}  Chunk=$CHUNK_SIZE  Tunes=$COMPUTE_TUNES"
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
    [ -n "$ORIGIN" ]    && ORIGIN_FLAG="--origin $ORIGIN"
    RAMP_FILE_FLAG=""
    [ -n "$RAMP_FILE" ] && RAMP_FILE_FLAG="--ramp_file $RAMP_FILE"

    mpirun -n 4 python run_simulation.py \
        --scenario ramp \
        --wake $WAKE --ibs $IBS --damper $DAMPER \
        --jitter_l $JITTER_L --jitter_l_amplitude $JITTER_L_AMP \
        --jitter_t $JITTER_T --jitter_t_amplitude $JITTER_T_AMP \
        $ORIGIN_FLAG $RAMP_FILE_FLAG \
        --particles $PARTICLES --turns $TURNS \
        --chunk_size $CHUNK_SIZE --compute_tunes $COMPUTE_TUNES \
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
        sbatch --export=ALL,RESUME=$CURRENT_EXP_ID,AUTO_RESUBMIT=1 submit_ramp.sh
    fi
fi

exit $EXIT_CODE
