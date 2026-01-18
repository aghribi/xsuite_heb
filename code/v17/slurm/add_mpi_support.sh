#!/bin/bash
# ============================================================================
# Add MPI Support to FCCee Simulation Environment
# ============================================================================

set -e  # Exit on error

ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"

echo "========================================================================"
echo "Adding MPI Support to FCCee Environment"
echo "========================================================================"
echo ""

# Activate environment
echo "Activating environment..."
source $(conda info --base)/etc/profile.d/conda.sh
conda activate "$ENV_PATH"
echo "  Done!"
echo ""

# Install OpenMPI via conda (this ensures proper library linking)
echo "Installing OpenMPI..."
conda install -y -c conda-forge openmpi
echo "  Done!"
echo ""

# Install mpi4py
echo "Installing mpi4py..."
pip install --no-cache-dir mpi4py
echo "  Done!"
echo ""

# Verify installation
echo "Verifying MPI installation..."
python -c "from mpi4py import MPI; print(f'  mpi4py version: {MPI.Get_version()}')"
echo "  Done!"
echo ""

echo "========================================================================"
echo "MPI support added successfully!"
echo "========================================================================"
