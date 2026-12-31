#!/bin/bash
# XSH name=tmci_v22 time=01-00:00:00 ntasks=4 cpus=8 mem=96G signal=B:USR1@300
# mem: TMCI: 64G OOMs (4-rank cgroup + chunk-0 einsum); 96G needed incl. resumes

# ============================================================================
# FCCee Collective Effects — TMCI intensity scan (v22)
# Fixed injection energy, Z mode, map origin, 60 000 turns
# Variable bunch population 1e10 → 5e11 particles
# Transverse cross-moments saved every turn for FFT modal analysis
#
# Suggested scan points (in units of 1e10):
#   for NP in 2.5e11 3.5e11 4.5e11; do
#       tools/xsh-submit code/submit_tmci.sh INTENSITY=$NP
#   done
#
# Resume:
#   tools/xsh-submit code/submit_tmci.sh RESUME=<exp_id>
#
# v22 RF-frequency study (fixed RF voltage, scaled-cavity wake, matched bunch):
#   tools/xsh-submit code/submit_tmci.sh INTENSITY=1e11 RF_FREQ=600e6 SIGMAZ=4.553e-3 BUNCH=matched \
#          WAKEFILE=_inputs/wake_scaled/heb_wake_rf600_same_gradient.csv
#   (see submit_rf_campaign.sh)
# ============================================================================

source _job_env.sh || exit 3

WAKE=${WAKE:-1}
IBS=${IBS:-1}
DAMPER=${DAMPER:-0}
CHROMA=${CHROMA:-1}            # 1=natural chromaticity (default), 0=Q' matched to zero (Q'' kept)
INTENSITY=${INTENSITY:-}       # e.g. 5e10; empty = default from param table
PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-60000}
MOMENTS=${MOMENTS:-1}
MAX_MOM_ORDER=${MAX_MOM_ORDER:-10}
CHUNK_SIZE=${CHUNK_SIZE:-100}      # turns/chunk; [100,128]: >=100 for NAFF tune resolution, <=128 to fit monitor in 64G
COMPUTE_TUNES=${COMPUTE_TUNES:-1}  # TMCI: per-particle tunes on (tune footprint / mode coupling)
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
RESUME=${RESUME:-}
RF_FREQ=${RF_FREQ:-}           # v22: RF frequency [Hz]; empty = table (800 MHz)
WAKEFILE=${WAKEFILE:-}         # v22: wake file; empty = _inputs/heb_wake_total.csv
SIGMAZ=${SIGMAZ:-}             # v22: initial sigma_z [m]; empty = table
BUNCH=${BUNCH:-unmatched}      # matched | unmatched | equilibrium (RF and wake, origin map)
ORIGIN=${ORIGIN:-}             # empty = scenario default (map); lattice to override
SEED=${SEED:-}                 # random seed of the run; empty = drawn by run_simulation.py and recorded
GAUSSIAN_NOISE=${GAUSSIAN_NOISE:-1}  # SR quantum noise 1/0 (0: mean radiation only)
JITTER_T=${JITTER_T:-0}        # 1 = coherent x/y offset at injection, JITTER_T_AMPLITUDE sigma
JITTER_T_AMPLITUDE=${JITTER_T_AMPLITUDE:-1.0}
JITTER_L=${JITTER_L:-0}        # 1 = coherent zeta offset at injection, JITTER_L_AMPLITUDE sigma_z
JITTER_L_AMPLITUDE=${JITTER_L_AMPLITUDE:-1.0}
JITTER_D=${JITTER_D:-0}        # 1 = energy error at injection, JITTER_D_AMPLITUDE sigma_delta
JITTER_D_AMPLITUDE=${JITTER_D_AMPLITUDE:-1.0}
DETUNING=${DETUNING:-}         # map amplitude detuning 0/1; empty = scenario default (tmci: 1)
DISPERSION=${DISPERSION:-}     # map dispersion at the cuts 0/1; empty = scenario default (1)
DETUNING_CROSS=${DETUNING_CROSS:-}   # 0 = cross terms det_xy, det_yx off; empty = 1
EMIT_SCALE=${EMIT_SCALE:-}     # factor on the table injection emittances; empty = 1
MAP_CUTS=${MAP_CUTS:-}         # extra map cut elements, colon-separated, e.g. ip_8
WAKE_KICKS=${WAKE_KICKS:-}     # wake kick points per turn, C / n apart; empty = 1
WAKE_LOCAL=${WAKE_LOCAL:-}     # table of the local wake components (RF cavities), kicked once at the cavities; empty = all spread
OPTICS_FILE=${OPTICS_FILE:-}   # lattice JSON; empty = booster v26.1
PARAM_FILE=${PARAM_FILE:-}     # parameter table JSON; empty = booster table
ENERGY_POINT=${ENERGY_POINT:-} # injection | extraction; empty = injection
TAPER=${TAPER:-}               # 0 | 1; empty = TAPER key of the table
WAKE_COLUMNS=${WAKE_COLUMNS:-}   # all | longitudinal | longitudinal+dipole_x | longitudinal+dipole_y; empty = all
WAKE_DZ=${WAKE_DZ:-}               # wake and damper slice width [m]; empty = from the wake table (smoothing / 5.3); required with DAMPER=1 and WAKE=0
WAKE_WINDOW=${WAKE_WINDOW:-}       # window half-width in matched sigma_z; empty = 20
AUTO_RESUBMIT=${AUTO_RESUBMIT:-1}

CHECKPOINT_INTERVAL=${CHECKPOINT_INTERVAL:-7200}   # seconds between checkpoints

echo "========================================================================"
echo "Job ID: $XSH_JOB_ID  Node: $(hostname)  Start: $(date)"
echo "Scenario: tmci  Wake=$WAKE IBS=$IBS Damper=$DAMPER Chroma=$CHROMA  Intensity=${INTENSITY:-default}"
echo "RF=${RF_FREQ:-table}  Wakefile=${WAKEFILE:-default}  sigma_z=${SIGMAZ:-table}  Bunch=$BUNCH  Turns=$TURNS"
echo "========================================================================"

RSB_SCRIPT="submit_tmci.sh"
source _resubmit_lib.sh
rsb_install_trap

if [ -n "$RESUME" ]; then
    mpirun -n $XSH_NTASKS python run_simulation.py \
        --resume "$RESUME" --comp $XSH_SITE --checkpoint-interval $CHECKPOINT_INTERVAL &
else
    INTENSITY_FLAG=""
    [ -n "$INTENSITY" ] && INTENSITY_FLAG="--intensity $INTENSITY"
    V22_FLAGS="--bunch $BUNCH"
    [ -n "$RF_FREQ" ]  && V22_FLAGS="$V22_FLAGS --rf_freq $RF_FREQ"
    [ -n "$WAKEFILE" ] && V22_FLAGS="$V22_FLAGS --wakefile $WAKEFILE"
    [ -n "$SIGMAZ" ]   && V22_FLAGS="$V22_FLAGS --sigmaz $SIGMAZ"
    [ -n "$SEED" ]     && V22_FLAGS="$V22_FLAGS --seed $SEED"
    [ -n "$ORIGIN" ]   && V22_FLAGS="$V22_FLAGS --origin $ORIGIN"
    [ "$JITTER_T" = 1 ] && V22_FLAGS="$V22_FLAGS --jitter_t 1 --jitter_t_amplitude $JITTER_T_AMPLITUDE"
    [ "$JITTER_L" = 1 ] && V22_FLAGS="$V22_FLAGS --jitter_l 1 --jitter_l_amplitude $JITTER_L_AMPLITUDE"
    [ "$JITTER_D" = 1 ] && V22_FLAGS="$V22_FLAGS --jitter_d 1 --jitter_d_amplitude $JITTER_D_AMPLITUDE"
    [ -n "$DETUNING" ] && V22_FLAGS="$V22_FLAGS --detuning $DETUNING"
    [ -n "$DISPERSION" ] && V22_FLAGS="$V22_FLAGS --dispersion $DISPERSION"
    [ -n "$DETUNING_CROSS" ] && V22_FLAGS="$V22_FLAGS --detuning_cross $DETUNING_CROSS"
    [ -n "$EMIT_SCALE" ] && V22_FLAGS="$V22_FLAGS --emit_scale $EMIT_SCALE"
    [ -n "$MAP_CUTS" ] && V22_FLAGS="$V22_FLAGS --map_cuts $MAP_CUTS"
    [ -n "$WAKE_KICKS" ] && V22_FLAGS="$V22_FLAGS --wake_kicks $WAKE_KICKS"
    [ -n "$WAKE_LOCAL" ] && V22_FLAGS="$V22_FLAGS --wake_local $WAKE_LOCAL"
    [ -n "$OPTICS_FILE" ] && V22_FLAGS="$V22_FLAGS --optics_file $OPTICS_FILE"
    [ -n "$PARAM_FILE" ] && V22_FLAGS="$V22_FLAGS --param_file $PARAM_FILE"
    [ -n "$ENERGY_POINT" ] && V22_FLAGS="$V22_FLAGS --energy_point $ENERGY_POINT"
    [ -n "$TAPER" ] && V22_FLAGS="$V22_FLAGS --taper $TAPER"
    [ -n "$WAKE_COLUMNS" ] && V22_FLAGS="$V22_FLAGS --wake_columns $WAKE_COLUMNS"
    [ -n "$WAKE_WINDOW" ] && V22_FLAGS="$V22_FLAGS --wake_window $WAKE_WINDOW"
    [ -n "$WAKE_DZ" ] && V22_FLAGS="$V22_FLAGS --wake_dz $WAKE_DZ"

    mpirun -n $XSH_NTASKS python run_simulation.py \
        --scenario tmci \
        --wake $WAKE --ibs $IBS --damper $DAMPER \
        --chromaticity $CHROMA \
        --gaussian_noise $GAUSSIAN_NOISE \
        $INTENSITY_FLAG $V22_FLAGS \
        --moments $MOMENTS --max_mom_order $MAX_MOM_ORDER \
        --chunk_size $CHUNK_SIZE --compute_tunes $COMPUTE_TUNES \
        --particles $PARTICLES --turns $TURNS \
        --mode $MODE --kernel $KERNEL --comp $XSH_SITE \
        --checkpoint-interval $CHECKPOINT_INTERVAL &
fi

SRUN_PID=$!
rsb_wait "$SRUN_PID"        # sets EXIT_CODE; survives the USR1 trap interrupting wait

echo "Job ended exit=$EXIT_CODE at $(date)"

rsb_finalize               # resubmit if Python self-interrupted (USR1 path already handled live)

exit $EXIT_CODE
