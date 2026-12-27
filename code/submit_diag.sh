#!/bin/bash
# XSH name=heb_diag time=00:30:00 ntasks=4 cpus=8 mem=64G

source _job_env.sh || exit 3
: "${WAKE_DZ:?WAKE_DZ, the wake and damper slice width [m], is required}"

export XTRACK_VERBOSE_KERNEL_COMPILATION=0

mpirun -n $XSH_NTASKS python3 run_simulation.py \
    --scenario ramp \
    --wake 1 --wake_dz $WAKE_DZ \
    --ibs 1 \
    --damper 1 \
    --jitter_l 0 \
    --jitter_t 0 \
    --intensity 5e10 \
    --origin map \
    --mode z \
    --bunch unmatched \
    --turns 10 \
    --no-checkpoint
