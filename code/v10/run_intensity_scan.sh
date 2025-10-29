#!/bin/bash

#SBATCH --job-name=intensity_scan
#SBATCH --output=intensity_scan_%A_%a.out
#SBATCH --error=intensity_scan_%A_%a.err
#SBATCH --array=0-9
#SBATCH --partition=htc
#SBATCH --time=08:00:00
#SBATCH --mem=100G
#SBATCH --cpus-per-task=32

# Load required modules
module load Programming_Languages/python/3.12.2

# Activate conda environment
source /pbs/home/a/aghribi/miniconda3/bin/activate
conda activate /pbs/throng/m4cast/environment/env_fccee/ACC

# Define array of bunch intensities (scientific notation)
intensities=(1.0e10 1.5e10 2.0e10 2.5e10 3.0e10 3.5e10 4.0e10 4.5e10 5.0e10 5.5e10)

# Get the bunch intensity for this array job
intensity=${intensities[$SLURM_ARRAY_TASK_ID]}

# Run the python script with the current bunch intensity
python map_phd.py --bunch_intensity $intensity

# The output files will be automatically named based on the bunch intensity
