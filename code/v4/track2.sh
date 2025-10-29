#!/bin/bash
#SBATCH --job-name=xsuite_sim
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=00-10:00
#SBATCH --output=slurm-%j.out
#SBATCH --partition=hpda_mig
#SBATCH --gres=gpu:a100_1g.10gb
#SBATCH --cpus-per-task=8

module load py_env/anaconda3/2023.03-1
source activate $ANACONDA_DIR
source activate ACC

srun python track2.py
