#!/bin/bash
#SBATCH --job-name=heb_diag
#SBATCH --ntasks=4
#SBATCH --cpus-per-task=8
#SBATCH --time=00:30:00
#SBATCH --partition=htc
#SBATCH --qos=normal
#SBATCH --nodes=1
#SBATCH --mem=64G
#SBATCH --output=/pbs/throng/m4cast/projects/fcc-ee/experiments/diag/slurm_%j.out
#SBATCH --error=/pbs/throng/m4cast/projects/fcc-ee/experiments/diag/slurm_%j.err

mkdir -p /pbs/throng/m4cast/projects/fcc-ee/experiments/diag

source /pbs/software/redhat-9-x86_64/anaconda/3.11/etc/profile.d/conda.sh
conda activate /pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim

export OMP_NUM_THREADS=8
export XTRACK_VERBOSE_KERNEL_COMPILATION=0

cd /pbs/throng/m4cast/projects/fcc-ee/cloned_repo/xsuite_heb/code

mpirun -n 4 python3 run_simulation.py \
    --scenario ramp \
    --wake 1 \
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
