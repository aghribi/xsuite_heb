#!/bin/bash
#SBATCH --job-name=xsuite_sim
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=00-10:00
#SBATCH --output=slurm-%j.out
#SBATCH --partition=2tcourt
#SBATCH --mem=120000

module load py_env/anaconda3/2023.03-1
source activate $ANACONDA_DIR
source activate ACC

srun python track2.py
