#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=SWIJ
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=00-07:00
#SBATCH --output=_log/slurm-%j.out
#SBATCH --partition=hpc
#SBATCH --mem 200G
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 64
##SBATCH --exclusive

# module load Programming_Languages/anaconda/3.11
conda activate my_env

# usage: single_track.py <wake> <ibs> <jitter> <damper>
srun python single_track_xsuite.py 1 1 0 1

