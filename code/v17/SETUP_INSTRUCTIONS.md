# FCCee Simulation Environment Setup - CCIN2P3

This guide explains how to set up a fresh conda environment for running the FCCee collective effects simulations on the CCIN2P3 cluster.

## Quick Setup

Run the automated setup scripts:

```bash
cd /pbs/throng/m4cast/projects/fcc-ee/cloned_repo/xsuite_heb/code/v17

# Step 1: Create base environment
bash setup_environment.sh

# Step 2: Add MPI support
bash add_mpi_support.sh
```

These scripts will:
1. Remove old ACC and ACC2 environments
2. Create a new conda environment at `/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim`
3. Install Python 3.11
4. Install all required packages with NumPy < 2 for compatibility
5. Install OpenMPI and mpi4py for parallel processing
6. Verify the installation

**Note:** The setup may take 10-15 minutes depending on network speed.

## Installed Packages

The environment includes:

### Core Scientific Stack
- `numpy<2` (for compatibility with compiled modules)
- `scipy`
- `matplotlib`
- `h5py`
- `pandas`
- `astropy`

### Xsuite Packages
- `xobjects` - Object management
- `xpart` - Particle handling
- `xtrack` - Beam tracking
- `xfields` - Field calculations
- `xwakes` - Wake field effects
- `xcoll` - Collimation
- `xplt` - Plotting utilities

### Parallel Computing
- `openmpi` - MPI implementation for parallel processing
- `mpi4py` - Python bindings for MPI

### Additional Utilities
- `tqdm` - Progress bars
- `psutil` - System monitoring
- `nafflib` - Frequency analysis
- `jupyterlab` - Interactive notebooks
- `ipython` - Enhanced Python shell

## Manual Environment Activation

To activate the environment for interactive use:

```bash
source $(conda info --base)/etc/profile.d/conda.sh
conda activate /pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim
```

## Testing the Environment

After setup, test that everything works:

```bash
# Activate the environment
conda activate /pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim

# Test imports
python -c "import numpy; print(f'NumPy: {numpy.__version__}')"
python -c "import astropy; print(f'Astropy: {astropy.__version__}')"
python -c "import xtrack; print(f'Xtrack: {xtrack.__version__}')"

# Run a simulation test
python run_simulation.py --wake 1 --ibs 0 --damper 0 --jitter 1 --origin lattice --particles 100 --turns 10
```

## Submitting Jobs to SLURM

The `submit_single.sh` script has been updated to use the new environment. Submit jobs with:

```bash
sbatch submit_single.sh
```

Or with custom parameters:

```bash
sbatch submit_single.sh --export=WAKE=1,IBS=0,DAMPER=0,JITTER=1,ORIGIN=lattice
```

## CCIN2P3 Cluster Configuration

The setup is optimized for the CCIN2P3 cluster with the following SLURM settings:

- **Partition:** `htc` (high-throughput computing)
- **Memory:** 16G
- **CPUs:** 16 cores
- **Time limit:** 1 hour

For longer simulations or more resources, modify the SBATCH directives in `submit_single.sh`:

```bash
#SBATCH --partition=hpc      # High-performance partition
#SBATCH --mem 64G            # More memory
#SBATCH --cpus-per-task 32   # More CPUs
#SBATCH --time=00-12:00      # 12 hour time limit
```

Available partitions on CCIN2P3:
- `htc` - High-throughput computing (default)
- `hpc` - High-performance computing (more resources)
- `gpu_v100` - GPU nodes with V100 cards
- `gpu_a100` - GPU nodes with A100 cards

## Module Loading on CCIN2P3

The `submit_single.sh` script starts with `module purge` to clear any conflicting modules. If you need specific modules:

```bash
module purge
module load gcc/11.2.0  # If needed for compilation
```

Check available modules:
```bash
module avail
```

## Troubleshooting

### NumPy Version Issues

If you see `numpy.core.multiarray failed to import`, the NumPy version is incompatible. The setup script ensures NumPy < 2, but if issues persist:

```bash
conda activate /pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim
pip install "numpy<2" --force-reinstall
```

### Conda Activation Errors

If conda activation fails in SLURM jobs, ensure the conda initialization is in your `~/.bashrc`:

```bash
# >>> conda initialize >>>
__conda_setup="$('/pbs/software/redhat-9-x86_64/anaconda/3.11/bin/conda' 'shell.bash' 'hook' 2> /dev/null)"
if [ $? -eq 0 ]; then
    eval "$__conda_setup"
else
    if [ -f "/pbs/software/redhat-9-x86_64/anaconda/3.11/etc/profile.d/conda.sh" ]; then
        . "/pbs/software/redhat-9-x86_64/anaconda/3.11/etc/profile.d/conda.sh"
    fi
fi
unset __conda_setup
# <<< conda initialize <<<
```

### Package Installation Failures

If specific packages fail to install, try:

```bash
conda activate /pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim
pip install --no-cache-dir --upgrade <package-name>
```

## Updating the Environment

To add new packages:

```bash
conda activate /pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim
pip install <new-package>
```

To update existing packages:

```bash
conda activate /pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim
pip install --upgrade <package-name>
```

## Support

For CCIN2P3-specific issues:
- Documentation: https://doc.cc.in2p3.fr
- Support: https://support.cc.in2p3.fr

For simulation issues:
- Contact: adnan.ghribi@ganil.fr
