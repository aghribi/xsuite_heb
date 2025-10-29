#!/bin/bash
#SBATCH --job-name=xsuite_sim
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=00-48:00
#SBATCH --output=slurm-%j.out
#SBATCH --cpus-per-task=12
#SBATCH --partition=court

module load py_env/anaconda3/2023.03-1
source activate $ANACONDA_DIR
source activate ACC

srun python track2.py
