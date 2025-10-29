#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=latibs
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=04-00:00
#SBATCH --output=_log/slurm-%j.out
#SBATCH --partition=gpu
#SBATCH --mem 80G
#SBATCH --gres=gpu:v100:4
#SBATCH --ntasks 1
##SBATCH --cpus-per-task 1
##SBATCH --exclusive

module load Programming_Languages/anaconda/3.11
conda activate /pbs/throng/m4cast/environment/env_fccee/ACC

srun python lattice_ibs_1_bis_1.py

