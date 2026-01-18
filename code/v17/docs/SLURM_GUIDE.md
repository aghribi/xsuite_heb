# SLURM Parallel Simulation Guide

This guide explains how to run FCCee collective effects simulations in parallel on a SLURM cluster.

## Overview

The simulation framework consists of:

1. **`run_simulation.py`** - Core simulation script (called by SLURM jobs)
2. **`submit_all.py`** - Python script to generate and submit all parameter combinations
3. **`submit_single.sh`** - SLURM script for single configuration (example)
4. **`slurm_template.sh`** - Template for generating SLURM job scripts

## Quick Start

### 1. Test Locally First

Before submitting to SLURM, test a single configuration locally:

```bash
python run_simulation.py \
    --wake 0 \
    --ibs 0 \
    --damper 0 \
    --jitter 1 \
    --origin lattice \
    --ramp 1 \
    --particles 100 \
    --turns 10
```

### 2. Submit All Configurations

Generate and submit jobs for all parameter combinations:

```bash
# Preview what will be done (dry run)
python submit_all.py --dry-run --submit

# Generate job scripts only (don't submit yet)
python submit_all.py

# Generate and submit all jobs
python submit_all.py --submit
```

### 3. Monitor Jobs

```bash
# Check job status
squeue -u $USER

# Check specific job output
tail -f logs/fccee_w1_ibs0_d0_j1_lattice_<jobid>.out

# Cancel a job
scancel <jobid>

# Cancel all your jobs
scancel -u $USER
```

## Detailed Usage

### Custom Simulation Parameters

Run with custom particle count and turns:

```bash
python submit_all.py --submit \
    --particles 5000 \
    --turns 10000 \
    --walltime 24:00:00 \
    --memory 32GB
```

### Select Specific Configurations

Only run simulations with specific parameter values:

```bash
# Only lattice tracking with wake
python submit_all.py --submit --origin lattice --wake 1

# Only IBS=1 configurations
python submit_all.py --submit --ibs 1

# Specific combination
python submit_all.py --submit --wake 1 --ibs 1 --origin lattice
```

### Submit a Single Configuration

Edit `submit_single.sh` with your desired parameters and submit:

```bash
sbatch submit_single.sh
```

Or pass parameters via environment variables:

```bash
sbatch submit_single.sh --export=WAKE=1,IBS=1,DAMPER=1,JITTER=0,ORIGIN=map,PARTICLES=5000,TURNS=10000
```

Or run directly without SLURM (for testing):

```bash
python run_simulation.py \
    --wake 1 \
    --ibs 1 \
    --damper 0 \
    --jitter 1 \
    --origin lattice \
    --ramp 1 \
    --particles 1000 \
    --turns 2443
```

## Parameter Combinations

By default, `submit_all.py` generates jobs for all combinations of:

- **wake**: [0, 1] - Wake field on/off
- **ibs**: [0, 1] - Intrabeam scattering on/off
- **damper**: [0, 1] - Transverse damper on/off
- **jitter**: [0, 1] - Jitter on/off
- **origin**: ['lattice', 'map'] - Tracking mode
- **ramp**: [1] - Energy ramp (always on)

**Total combinations**: 2×2×2×2×2×1 = **32 jobs**

## Configuration Files

### SLURM Configuration

Edit `submit_all.py` to adjust SLURM parameters for your cluster:

```python
SLURM_CONFIG = {
    'walltime': '12:00:00',       # Wall time per job
    'cpus': 1,                     # CPUs per job
    'memory': '16GB',              # Memory per job
    'partition': 'standard',       # Partition name
    'extra_sbatch_options': '',    # Additional options
}
```

### Environment Setup

Edit the `ENVIRONMENT_SETUP` section in `submit_all.py`:

```python
ENVIRONMENT_SETUP = """
# Load required modules (adjust for your cluster)
module load python/3.9
module load anaconda3

# Activate conda environment
source $(conda info --base)/etc/profile.d/conda.sh
conda activate acc

# Set environment variables
export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1
"""
```

### Simulation Parameters

Edit `submit_all.py` to change default simulation settings:

```python
SIMULATION_PARAMS = {
    'particles': 1000,
    'turns': 2443,
    'mode': 'z',
    'kernel': 'cpu',
    'comp': 'bench',
    'extra_python_options': '',
}
```

## Output Files

### Directory Structure

```
code/v17/
├── slurm_jobs/              # Generated SLURM scripts
│   ├── job_w0_ibs0_d0_j0_lattice_ramp.sh
│   ├── job_w0_ibs0_d0_j0_map_ramp.sh
│   └── ...
├── logs/                    # SLURM output and error logs
│   ├── fccee_w0_ibs0_d0_j0_lattice_ramp_12345.out
│   ├── fccee_w0_ibs0_d0_j0_lattice_ramp_12345.err
│   └── ...
└── _results/results_bench/  # Simulation results
    ├── lattice_20260112_w0_ibs0_d0_j0_ramp/
    │   └── output_0.h5
    └── ...
```

### HDF5 Output Files

Each simulation creates an HDF5 file containing:
- Transverse emittances (emit_x, emit_y, emit_nx, emit_ny)
- Longitudinal emittance (emit_s)
- Beam sizes (sigma_x, sigma_y, sigma_z)
- Energy spread (sigma_e)
- Tunes (qx, qy)

Access results using the analysis notebook:

```python
from analysis import plot_all_quantities

plot_all_quantities(
    ['_results/results_bench/lattice_20260112_w0_ibs0_d0_j0_ramp/output_0.h5', 'No Wake'],
    ['_results/results_bench/lattice_20260112_w1_ibs0_d0_j0_ramp/output_0.h5', 'With Wake']
)
```

## Advanced Usage

### Custom Parameter Grid

Edit `submit_all.py` to define a custom parameter grid:

```python
PARAMETER_GRID = {
    'wake': [0, 1],
    'ibs': [1],              # Only IBS=1
    'damper': [0],           # Only damper off
    'jitter': [0, 1],
    'origin': ['lattice'],   # Only lattice tracking
    'ramp': [1],
}
```

### Array Jobs

For even more efficient job submission, you can use SLURM array jobs. Create `submit_array.sh`:

```bash
#!/bin/bash
#SBATCH --job-name=fccee_array
#SBATCH --array=0-31          # 32 configurations
#SBATCH --output=logs/fccee_array_%A_%a.out
#SBATCH --error=logs/fccee_array_%A_%a.err
#SBATCH --time=12:00:00
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=16GB

# Define parameter arrays
WAKES=(0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1 1)
IBSS=(0 0 0 0 0 0 0 0 1 1 1 1 1 1 1 1 0 0 0 0 0 0 0 0 1 1 1 1 1 1 1 1)
# ... define all arrays

# Get parameters for this task
WAKE=${WAKES[$SLURM_ARRAY_TASK_ID]}
IBS=${IBSS[$SLURM_ARRAY_TASK_ID]}
# ...

# Run simulation
python run_simulation.py --wake $WAKE --ibs $IBS ...
```

### GPU Acceleration

To use GPU acceleration:

```bash
python submit_all.py --submit --kernel gpu --partition gpu
```

Make sure to update SLURM configuration in `submit_all.py`:

```python
SLURM_CONFIG = {
    'extra_sbatch_options': '#SBATCH --gres=gpu:1',
}
```

## Troubleshooting

### Job Fails Immediately

Check the error log:
```bash
cat logs/fccee_<config>_<jobid>.err
```

Common issues:
- Conda environment not found → Check `ENVIRONMENT_SETUP`
- Module not available → Adjust module load commands
- Permission denied → Check file permissions: `chmod +x run_simulation.py`

### Out of Memory

Increase memory allocation:
```bash
python submit_all.py --submit --memory 32GB
```

Or reduce particle count:
```bash
python submit_all.py --submit --particles 500
```

### Jobs Pending

Check queue status:
```bash
squeue -u $USER
```

Reasons:
- Partition full → Wait or use different partition
- Resource limits → Reduce requested resources
- Priority issues → Contact cluster admin

### HDF5 File Locked

The robustness improvements (Phase 1 & 2) should prevent this. If it still occurs:
1. Check for crashed jobs: `squeue -u $USER`
2. Kill zombie processes: `scancel -u $USER`
3. Remove locked files: `lsof | grep .h5` then kill processes

## Performance Tips

1. **Right-size resources**: Don't request more than needed
   - Test with small run first to estimate needs
   - Use `--particles 100 --turns 10` for quick tests

2. **Use array jobs**: More efficient than individual submissions
   - Single job submission overhead
   - Easier to manage

3. **Monitor efficiency**: Check resource usage
   ```bash
   seff <jobid>
   ```

4. **Optimize I/O**:
   - Use scratch filesystem for temporary files
   - Only write essential data to HDF5

5. **Batch analysis**: Process results after all jobs complete
   ```bash
   python batch_analysis.py --results-dir _results/results_bench/
   ```

## Example Workflows

### Workflow 1: Quick Parameter Scan

```bash
# Fast scan with minimal particles
python submit_all.py --submit \
    --particles 100 \
    --turns 100 \
    --walltime 01:00:00
```

### Workflow 2: Production Run

```bash
# Full production run
python submit_all.py --submit \
    --particles 10000 \
    --turns 10000 \
    --walltime 48:00:00 \
    --memory 64GB
```

### Workflow 3: Wake Field Study

```bash
# Compare wake on/off for lattice tracking
python submit_all.py --submit \
    --origin lattice \
    --ibs 0 \
    --damper 0
```

### Workflow 4: IBS Study

```bash
# Study IBS effects only
python submit_all.py --submit \
    --ibs 1 \
    --wake 0 \
    --damper 0
```

## Support

For issues or questions:
1. Check error logs in `logs/`
2. Verify local execution works: `python run_simulation.py --help`
3. Review Phase 1 & 2 documentation: `PHASE_1_COMPLETE.md`, `PHASE_2_COMPLETE.md`
4. Check HDF5 files: `h5ls _results/results_bench/<dir>/output_0.h5`

## File Reference

- **run_simulation.py** - Core simulation runner
- **submit_all.py** - Batch job generator and submitter
- **submit_single.sh** - Single job example script
- **slurm_template.sh** - Template for job generation
- **analysis.ipynb** - Results analysis notebook
- **SLURM_GUIDE.md** - This guide
