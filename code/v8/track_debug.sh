#!/bin/bash
## parametric tracking with SR / IBS / Wake / Damper options
#SBATCH --job-name=xs_p
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
##SBATCH --time=00-100:00
#SBATCH --time=00-00:30
#SBATCH --output=slurm-%j.out
##SBATCH --partition=long
#SBATCH --partition=debug
#SBATCH --mem 0
##SBATCH --mem-per-cpu 10000
#SBATCH --exclusive
#SBATCH --ntasks 6
#SBATCH --cpus-per-task 4
##SBATCH --ntasks-per-node 96

module purge
module load aidl/dask/2023.9.3

# USAGE 
# srun python track_param.py sr wake ibs damper &
# sr   = can be "mean" or "quantum"
# wake = 1 => one kick transverse + longitudinal / wake = 2 => two kicks, one in transverse, one in longitudinal
# ibs  = can be kinetic, analytic or None
# damper = can be True or False

srun python track_debug.py 'mean' False None False &
srun python track_debug.py 'quantum' False None False &
srun python track_debug.py 'quantum' 1 None False &
srun python track_debug.py 'quantum' False 'analytic' False &
srun python track_debug.py 'quantum' False 'kinetic' False &
srun python track_debug.py 'quantum' 1 'kinetic' False &

wait