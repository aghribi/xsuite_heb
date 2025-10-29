#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=mapdet
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=01-00:00
#SBATCH --output=_log/slurm-%j.out
#SBATCH --partition=htc
#SBATCH --mem 100G
#SBATCH --ntasks 4
#SBATCH --cpus-per-task 64
##SBATCH --exclusive
#SBATCH --array=0-4

module load Programming_Languages/anaconda/3.11
conda activate /pbs/throng/m4cast/environment/env_fccee/ACC

ARGS=(2.5 2.65 2.88 3 3.5)

srun python map_xw.py ${ARGS[$SLURM_ARRAY_TASK_ID]}

