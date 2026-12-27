#!/bin/bash
# XSH name=mpicmp time=08:00:00 ntasks=4 cpus=8 mem=64G

# ============================================================================
# MPI validation: run the SAME deterministic config serially (-n 1) and with
# MPI (-n 4) and compare. Deterministic = no wake / IBS / quantum noise, so
# serial and MPI MUST agree to ~machine precision; any difference is a bug in
# the monitor (particle_id_range / partial-chunk) or the moment-pooling combine.
#
# Two regimes, as requested:
#   CASE A — energy ramp, 350 turns  (3 full chunks + 1 partial of 50 -> also
#            validates the partial-final-chunk monitor fix)
#   CASE B — fixed energy 20 GeV (ramp off), 60000 turns (600 chunks -> long
#            accumulation / many-chunk combine stress test)
# Each run prints its "Experiment ID:"; parse the log by RUN marker to pair them.
# ============================================================================
source _job_env.sh || exit 3
: "${WAKE_DZ:?WAKE_DZ, the wake and damper slice width [m], is required}"

BASE="--origin map --wake 0 --ibs 0 --damper 1 --wake_dz $WAKE_DZ --gaussian_noise 0 \
      --compute_tunes 0 --chunk_size 100 --particles 200000 \
      --mode z --kernel omp --comp $XSH_SITE --no-checkpoint"

RAMP="--scenario ramp --ramp 1 --turns 350 $BASE"
FIXED="--scenario ramp --ramp 0 --turns 60000 $BASE"

echo "######## RUN A1: RAMP serial (-n 1) ########"
mpirun -n 1 python run_simulation.py $RAMP
echo "######## RUN A4: RAMP mpi (-n 4) ########"
mpirun -n $XSH_NTASKS python run_simulation.py $RAMP
echo "######## RUN B1: FIXED20 serial (-n 1) ########"
mpirun -n 1 python run_simulation.py $FIXED
echo "######## RUN B4: FIXED20 mpi (-n 4) ########"
mpirun -n $XSH_NTASKS python run_simulation.py $FIXED
echo "######## MPICMP DONE ########"
