#!/bin/bash
# ============================================================================
# Environment Setup Script for FCCee Simulation on CCIN2P3
# ============================================================================
#
# This script creates a fresh conda environment with all required packages
# for running the FCCee collective effects simulation.
#
# Usage:
#   bash setup_environment.sh
#
# ============================================================================

set -e  # Exit on error

ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"

echo "========================================================================"
echo "FCCee Simulation Environment Setup"
echo "========================================================================"
echo ""

# Step 1: Remove old environments
echo "Step 1: Cleaning up old environments..."
if [ -d "/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/ACC" ]; then
    echo "  Removing ACC..."
    rm -rf /pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/ACC
fi

if [ -d "/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/ACC2" ]; then
    echo "  Removing ACC2..."
    rm -rf /pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/ACC2
fi
echo "  Done!"
echo ""

# Step 2: Create parent directory
echo "Step 2: Creating environment directory..."
mkdir -p /pbs/home/a/aghribi/throng_m4cast/environment/env_fccee
echo "  Done!"
echo ""

# Step 3: Create new conda environment
echo "Step 3: Creating new conda environment with Python 3.11..."
conda create -y -p "$ENV_PATH" python=3.11
echo "  Done!"
echo ""

# Step 4: Activate environment
echo "Step 4: Activating environment..."
source $(conda info --base)/etc/profile.d/conda.sh
conda activate "$ENV_PATH"
echo "  Done!"
echo ""

# Step 5: Install base scientific packages with numpy<2
echo "Step 5: Installing base scientific packages..."
pip install --no-cache-dir \
    "numpy<2" \
    scipy \
    matplotlib \
    h5py \
    tqdm \
    psutil \
    pandas
echo "  Done!"
echo ""

# Step 6: Install astropy (with compatible numpy)
echo "Step 6: Installing astropy..."
pip install --no-cache-dir astropy
echo "  Done!"
echo ""

# Step 7: Install xsuite packages
echo "Step 7: Installing xsuite packages..."
pip install --no-cache-dir \
    xobjects \
    xpart \
    xtrack \
    xfields \
    xwakes \
    xcoll \
    xplt
echo "  Done!"
echo ""

# Step 8: Install additional packages
echo "Step 8: Installing additional packages..."
pip install --no-cache-dir \
    nafflib \
    jupyterlab \
    ipython
echo "  Done!"
echo ""

# Step 9: Verify installation
echo "Step 9: Verifying installation..."
python -c "import numpy; print(f'  NumPy version: {numpy.__version__}')"
python -c "import astropy; print(f'  Astropy version: {astropy.__version__}')"
python -c "import xtrack; print(f'  Xtrack version: {xtrack.__version__}')"
python -c "import scipy; print(f'  SciPy version: {scipy.__version__}')"
echo "  Done!"
echo ""

echo "========================================================================"
echo "Environment setup completed successfully!"
echo "========================================================================"
echo ""
echo "Environment location: $ENV_PATH"
echo ""
echo "To activate this environment, run:"
echo "  conda activate $ENV_PATH"
echo ""
echo "Or in your SLURM scripts, use:"
echo "  source \$(conda info --base)/etc/profile.d/conda.sh"
echo "  conda activate $ENV_PATH"
echo ""
