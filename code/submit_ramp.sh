#!/bin/bash
# XSH name=ramp_v21 time=01-00:00:00 ntasks=4 cpus=8 mem=64G signal=B:USR1@300

# ============================================================================
# FCCee Collective Effects — Energy ramp study (v21)
# 20 → 45.6 GeV, Z mode, lattice origin
# RAMP_FILE (required): cycle pickle, e.g. _inputs/cycle_Z_v261_hold4s.pickle;
# TURNS defaults to the whole cycle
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
#   tools/xsh-submit code/submit_ramp.sh RAMP_FILE=<cycle> WAKE=0 IBS=0
#   tools/xsh-submit code/submit_ramp.sh RAMP_FILE=<cycle> WAKE=1 IBS=0
#   tools/xsh-submit code/submit_ramp.sh RAMP_FILE=<cycle> WAKE=1 IBS=1
#   tools/xsh-submit code/submit_ramp.sh RAMP_FILE=<cycle> WAKE=1 IBS=1 JITTER_L=1
#   tools/xsh-submit code/submit_ramp.sh RAMP_FILE=<cycle> WAKE=1 IBS=1 JITTER_T=1
#   tools/xsh-submit code/submit_ramp.sh RAMP_FILE=<cycle> WAKE=1 IBS=1 JITTER_L=1 JITTER_T=1
#
# Resume:
#   tools/xsh-submit code/submit_ramp.sh RESUME=<exp_id>
# ============================================================================

source _job_env.sh || exit 3

WAKE=${WAKE:-0}
IBS=${IBS:-0}
DAMPER=${DAMPER:-0}
CHROMA=${CHROMA:-1}            # 1=natural chromaticity (default), 0=Q' matched to zero (Q'' kept)
BUNCH=${BUNCH:-unmatched}      # matched | unmatched | equilibrium (RF and wake, origin map)
WAKE_DZ=${WAKE_DZ:-}               # wake and damper slice width [m]; empty = from the wake table (smoothing / 5.3); required with DAMPER=1 and WAKE=0
WAKE_WINDOW=${WAKE_WINDOW:-20}    # wake window half-width in matched sigma_z
WAKE_KICKS=${WAKE_KICKS:-}     # wake kick points per turn, C / n apart; empty = 1
WAKE_LOCAL=${WAKE_LOCAL:-}     # table of the local wake components (RF cavities), kicked once at the cavities; empty = all spread
JITTER_L=${JITTER_L:-0}
JITTER_L_AMP=${JITTER_L_AMP:-1.0}
JITTER_T=${JITTER_T:-0}
JITTER_T_AMP=${JITTER_T_AMP:-1.0}
JITTER_D=${JITTER_D:-0}
JITTER_D_AMP=${JITTER_D_AMP:-1.0}
ORIGIN=${ORIGIN:-}           # empty = use scenario default (lattice); set to 'map' to override
RAMP_FILE=${RAMP_FILE:-}     # cycle pickle; required unless RESUME
PARTICLES=${PARTICLES:-1000000}
INTENSITY=${INTENSITY:-}     # particles per bunch; empty = table value
if [ -z "$RESUME" ] && [ -z "$RAMP_FILE" ]; then echo "RAMP_FILE is required"; exit 2; fi
# whole cycle: last turn of the file
[ -n "$RAMP_FILE" ] && TURNS=${TURNS:-$(python3 -c "import pickle, sys; print(len(pickle.load(open(sys.argv[1], 'rb'))['turn']['turn_ramp']) - 1)" "$RAMP_FILE")}
MODE=${MODE:-z}
OPTICS_FILE=${OPTICS_FILE:-}   # lattice JSON; empty = booster v26.1
PARAM_FILE=${PARAM_FILE:-}     # parameter table JSON; empty = booster table
CHUNK_SIZE=${CHUNK_SIZE:-100}      # turns/chunk; window [100,128]: >=100 for tune resolution, <=128 to fit monitor in 64G
COMPUTE_TUNES=${COMPUTE_TUNES:-0}  # ramp: per-particle NAFF tunes off by default (expensive)
KERNEL=${KERNEL:-omp}
RESUME=${RESUME:-}
GAUSSIAN_NOISE=${GAUSSIAN_NOISE:-1}  # SR quantum noise 1/0 (0: mean radiation only)
SEED=${SEED:-}                 # random seed of the run; empty = drawn by run_simulation.py and recorded
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}

CHECKPOINT_INTERVAL=${CHECKPOINT_INTERVAL:-7200}   # seconds between checkpoints

echo "========================================================================"
echo "Job ID: $XSH_JOB_ID  Node: $(hostname)  Start: $(date)"
echo "Scenario: ramp  Wake=$WAKE IBS=$IBS JL=$JITTER_L JT=$JITTER_T  Turns=$TURNS  Origin=${ORIGIN:-default(lattice)}  Chunk=$CHUNK_SIZE  Tunes=$COMPUTE_TUNES"
echo "========================================================================"

RSB_SCRIPT="submit_ramp.sh"
source _resubmit_lib.sh
rsb_install_trap

if [ -n "$RESUME" ]; then
    mpirun -n $XSH_NTASKS python run_simulation.py \
        --resume "$RESUME" --comp $XSH_SITE --checkpoint-interval $CHECKPOINT_INTERVAL &
else
    ORIGIN_FLAG=""
    [ -n "$ORIGIN" ]    && ORIGIN_FLAG="--origin $ORIGIN"
    INTENSITY_FLAG=""
    [ -n "$INTENSITY" ] && INTENSITY_FLAG="--intensity $INTENSITY"
    FILE_FLAGS=""
    [ -n "$OPTICS_FILE" ] && FILE_FLAGS="--optics_file $OPTICS_FILE"
    [ -n "$PARAM_FILE" ] && FILE_FLAGS="$FILE_FLAGS --param_file $PARAM_FILE"

    mpirun -n $XSH_NTASKS python run_simulation.py \
        --scenario ramp \
        --wake $WAKE --ibs $IBS --damper $DAMPER \
        --chromaticity $CHROMA --bunch $BUNCH \
        ${WAKE_DZ:+--wake_dz $WAKE_DZ} --wake_window $WAKE_WINDOW \
        ${WAKE_KICKS:+--wake_kicks $WAKE_KICKS} ${WAKE_LOCAL:+--wake_local $WAKE_LOCAL} \
        --jitter_l $JITTER_L --jitter_l_amplitude $JITTER_L_AMP \
        --jitter_t $JITTER_T --jitter_t_amplitude $JITTER_T_AMP \
        --jitter_d $JITTER_D --jitter_d_amplitude $JITTER_D_AMP \
        $ORIGIN_FLAG --ramp_file $RAMP_FILE $INTENSITY_FLAG $FILE_FLAGS \
        --particles $PARTICLES --turns $TURNS \
        --chunk_size $CHUNK_SIZE --compute_tunes $COMPUTE_TUNES \
        --gaussian_noise $GAUSSIAN_NOISE \
        --mode $MODE --kernel $KERNEL --comp $XSH_SITE ${SEED:+--seed $SEED} \
        --checkpoint-interval $CHECKPOINT_INTERVAL &
fi

SRUN_PID=$!
rsb_wait "$SRUN_PID"        # sets EXIT_CODE; survives the USR1 trap interrupting wait

echo "Job ended exit=$EXIT_CODE at $(date)"

rsb_finalize               # resubmit if Python self-interrupted (USR1 path already handled live)

exit $EXIT_CODE
