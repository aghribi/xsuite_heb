#!/bin/bash
#SBATCH --job-name=fcc_array
#SBATCH --output=logs/array_%A_%a.out
#SBATCH --error=logs/array_%A_%a.err
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
#SBATCH --nodes=1
#SBATCH --ntasks=4
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G

# ===================== CONFIG MATRIX =====================

CONFIGS=(
    "map      0 0 0 0 m_baseline"
    "map      0 1 0 0 m_ibs"
    "map      1 1 0 0 m_ibs_wake"
    "map      1 1 1 1 m_full"
    "lattice  0 0 0 0 l_baseline"
    "lattice  0 1 0 0 l_ibs"
    "lattice  1 1 0 0 l_ibs_wake"
    "lattice  1 1 1 1 l_full"
)

CONFIG_LINE="${CONFIGS[$SLURM_ARRAY_TASK_ID]}"
read -r ORIGIN WAKE IBS DAMPER JITTER JOB_NAME <<< "$CONFIG_LINE"

# ===================== PARAMETERS =====================

PARTICLES=${PARTICLES:-1000000}
TURNS=${TURNS:-2243}
MODE=${MODE:-z}
KERNEL=${KERNEL:-omp}
COMP=${COMP:-ccin2p3}
RAMP=${RAMP:-1}

OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
export OMP_NUM_THREADS
export PYTHONUNBUFFERED=1

mkdir -p logs

echo "============================================"
echo "Task ID     : $SLURM_ARRAY_TASK_ID"
echo "Job name    : $JOB_NAME"
echo "Origin      : $ORIGIN"
echo "Node list   : $SLURM_NODELIST"
echo "CPUs/task   : $SLURM_CPUS_PER_TASK"
echo "============================================"

# Rename job dynamically (allowed)
scontrol update JobId=$SLURM_JOB_ID Name="$JOB_NAME"

# ===================== ENVIRONMENT =====================

module purge
CONDA_BASE="/pbs/software/redhat-9-x86_64/anaconda/3.11"
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
source "${CONDA_BASE}/etc/profile.d/conda.sh"
conda activate "$ENV_PATH"

# ===================== RUN =====================

srun -n $SLURM_NTASKS python run_simulation.py \
    --wake $WAKE \
    --ibs $IBS \
    --damper $DAMPER \
    --jitter $JITTER \
    --origin $ORIGIN \
    --ramp $RAMP \
    --particles $PARTICLES \
    --turns $TURNS \
    --mode $MODE \
    --kernel $KERNEL \
    --comp $COMP
