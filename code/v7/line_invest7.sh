#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=xs_p
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=00-01:00
#SBATCH --output=slurm-%j.out
#SBATCH --partition=2tcourt
#SBATCH --mem 0
##SBATCH --exclusive
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 16

module purge
module load aidl/dask/2023.9.3

srun python line_invest7.py