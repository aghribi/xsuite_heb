#!/bin/bash
#SBATCH --job-name=lattice_track
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --time=10-00:00:00
#SBATCH --output=slurm-%j.out
#SBATCH --mem 0
#SBATCH --ntasks 6
#SBATCH --cpus-per-task=16  ## the number of threads allocated to each task

module load anaconda/3.11-2023.09
#source activate $ANACONDA_DIR
source activate ACC

# USAGE
# srun python track_param.py sr wake ibs damper &
# sr   = can be "mean" or "quantum"
# wake = 1 => one kick transverse + longitudinal / wake = 2 => two kicks, one in transverse, one in longitudinal
# ibs  = can be kinetic, analytic or None
# damper = can be True or False

srun python track_param.py 'mean' False None False &
srun python track_param.py 'quantum' False None False &
srun python track_param.py 'quantum' 1 None False &
srun python track_param.py 'quantum' False 'analytic' False &
srun python track_param.py 'quantum' False 'kinetic' False &
srun python track_param.py 'quantum' 1 'kinetic' False &

wait
