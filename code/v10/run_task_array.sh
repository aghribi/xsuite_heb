#!/bin/bash

#SBATCH --job-name=wake_scan
#SBATCH --output=_log/wake_scan_%A_%a.out
#SBATCH --error=_log/wake_scan_%A_%a.err
#SBATCH --array=0-9
#SBATCH --partition=htc
#SBATCH --time=01-00:00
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

# Define array of parameters (example with bunch intensities)
declare -a intensities=(1.0e10 1.5e10 2.0e10 2.5e10 3.0e10 3.5e10 4.0e10 4.5e10 5.0e10 5.5e10)

# Get the parameter for this array job
intensity=${intensities[$SLURM_ARRAY_TASK_ID]}

# Run python script with parameter
python map_phd.py --bunch_intensity $intensity
