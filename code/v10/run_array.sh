#!/bin/bash

#SBATCH --job-name=mapdet
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=01-00:00
#SBATCH --output=_log/slurm-%j_%a.out    # Added %a for array index
#SBATCH --partition=htc
#SBATCH --mem=100G                        # Added = for consistency
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64
#SBATCH --array=0-4

# Create log directory if it doesn't exist
mkdir -p _log

# Load required modules
module load Programming_Languages/anaconda/3.11
source /pbs/home/a/aghribi/miniconda3/bin/activate
conda activate /pbs/throng/m4cast/environment/env_fccee/ACC

# Define array of parameters (bunch intensities in units of 1e10)
ARGS=(2.5 2.65 2.88 3.0 3.5)

# Run python script with current parameter
srun python map_xw.py ${ARGS[$SLURM_ARRAY_TASK_ID]}
