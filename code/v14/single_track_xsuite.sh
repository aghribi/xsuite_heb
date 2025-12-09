#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=SRnJ
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=00-08:00
#SBATCH --output=_log/slurm-%j.out
#SBATCH --partition=htc
#SBATCH --mem 100G
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 64
##SBATCH --exclusive

# module load Programming_Languages/anaconda/3.11
conda activate my_env

srun python single_track2.py

