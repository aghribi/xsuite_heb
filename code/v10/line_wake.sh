#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=mapwake
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=07-00:00
#SBATCH --output=_log/slurm-%j.out
#SBATCH --partition=hpc
#SBATCH --mem 100G
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 32
##SBATCH --exclusive

module load Programming_Languages/anaconda/3.11
conda activate /pbs/throng/m4cast/environment/env_fccee/ACC

srun python line_wake.py 0 1
