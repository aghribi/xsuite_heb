#!/bin/bash
#SBATCH --job-name=mpicmp
#SBATCH --output=logs/fccee_mpicmp_%j.out
#SBATCH --error=logs/fccee_mpicmp_%j.err
#SBATCH --time=08:00:00
#SBATCH --qos=normal
#SBATCH --partition=htc
#SBATCH --nodes=1
#SBATCH --ntasks=4
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G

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
module purge
CONDA_BASE="/pbs/software/redhat-9-x86_64/anaconda/3.11"
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate "$ENV_PATH"
export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1
export OMP_NUM_THREADS=8
export HDF5_USE_FILE_LOCKING=FALSE

cd /pbs/throng/m4cast/projects/fcc-ee/cloned_repo/xsuite_heb/code
BASE="--origin map --wake 0 --ibs 0 --damper 1 --gaussian_noise 0 \
      --compute_tunes 0 --chunk_size 100 --particles 200000 \
      --mode z --kernel omp --comp ccin2p3 --no-checkpoint"

RAMP="--scenario ramp --ramp 1 --turns 350 $BASE"
FIXED="--scenario ramp --ramp 0 --turns 60000 $BASE"

echo "######## RUN A1: RAMP serial (-n 1) ########"
mpirun -n 1 python run_simulation.py $RAMP
echo "######## RUN A4: RAMP mpi (-n 4) ########"
mpirun -n 4 python run_simulation.py $RAMP
echo "######## RUN B1: FIXED20 serial (-n 1) ########"
mpirun -n 1 python run_simulation.py $FIXED
echo "######## RUN B4: FIXED20 mpi (-n 4) ########"
mpirun -n 4 python run_simulation.py $FIXED
echo "######## MPICMP DONE ########"
