#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=SR
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=00-07:00
#SBATCH --output=_log/slurm-%j.out
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --mem 200G
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 5
##SBATCH --exclusive

# module load Programming_Languages/anaconda/3.11
conda activate my_env

# usage: single_track.py <wake> <ibs> <jitter> <damper>
srun python single_track_xsuite_gpu.py 0 0 0 0

