#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=mapdrx10e-5
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=01-00:00
#SBATCH --output=_log/slurm-%j.out
#SBATCH --partition=htc
#SBATCH --mem 100G
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 64
##SBATCH --exclusive

module load Programming_Languages/anaconda/3.11
conda activate /pbs/throng/m4cast/environment/env_fccee/ACC

srun python map_ibs_0_drx.py 10e-5

