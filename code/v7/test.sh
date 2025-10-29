#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=test
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=00-12:00
#SBATCH --output=slurm-%j.out
#SBATCH --partition=2tcourt
#SBATCH --mem 0
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 190
#SBATCH --exclusive

module purge
module load aidl/dask/2023.9.3

srun python test.py