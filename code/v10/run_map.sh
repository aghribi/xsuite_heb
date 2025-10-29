#!/bin/bash

#SBATCH --job-name=mapdet
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=01-00:00
#SBATCH --output=_log/slurm-%j.out
#SBATCH --partition=htc
#SBATCH --mem=100G
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=64

# Load required modules
module load Programming_Languages/anaconda/3.11

# Activate conda environment
source /pbs/home/a/aghribi/miniconda3/bin/activate
conda activate /pbs/throng/m4cast/environment/env_fccee/ACC

# Create log directory if it doesn't exist
mkdir -p _log

# Run the python script
srun python map_xw.py $1
