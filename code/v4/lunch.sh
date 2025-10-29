#!/bin/bash
#SBATCH --job-name=strackz
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=10-00:00:00
#SBATCH --output=slurm-%j.out
#SBATCH --cpus-per-task=2  ## the number of threads allocated to each task

module load anaconda/default
source activate $ANACONDA_DIR
conda activate /feynman/home/ganil/ag271717/work/.conda/envs/XS

srun python track_lattice.py
