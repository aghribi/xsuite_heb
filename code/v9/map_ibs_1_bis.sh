#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=mapibs21
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=04-00:00
#SBATCH --output=_log/slurm-%j.out
#SBATCH --partition=gpu
#SBATCH --mem 80G
#SBATCH --gres=gpu:v100:1
#SBATCH --ntasks 1
##SBATCH --cpus-per-task 64
##SBATCH --exclusive

module load Programming_Languages/anaconda/3.11
conda activate /pbs/throng/m4cast/environment/env_fccee/ACC

srun python map_ibs_1_bis45.py

