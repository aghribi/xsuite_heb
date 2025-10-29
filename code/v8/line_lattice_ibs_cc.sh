#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=latibs
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=01-00:00
#SBATCH --output=slurm-%j.out
#SBATCH --partition=hpc
#SBATCH --mem 100G
#SBATCH --ntasks 1
#SBATCH --cpus-per-task 32
##SBATCH --exclusive

module load Programming_Languages/anaconda/3.11
conda activate /pbs/throng/m4cast/environment/env_fccee/ACC

## usage srun python line_map_ibs.py kernel ibs origin
## kernel can be 'cpu', 'omp', 'gpu'
## ibs can be 0 or 1
## origin can be 'map' or 'lattice'
# srun python line_map_ibs.py 'omp' 1 'lattice'
srun python line_map_track.py 'cpu' 1

