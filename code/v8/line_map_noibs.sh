#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=lmnoibs
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=10-00:00
#SBATCH --output=slurm-%j.out
##SBATCH --partition=tlong
#SBATCH --mem 0
##SBATCH --ntasks 9
##SBATCH --cpus-per-task 16
##SBATCH --exclusive

module load anaconda/default
source activate $ANACONDA_DIR
source activate ACC

srun python line_map_noibs.py

