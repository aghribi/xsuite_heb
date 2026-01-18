# FCCee Collective Effects Simulation - v17

## Overview

**Date of creation:** January 06, 2025
**Last update:** January 18, 2025
**Author:** Adnan Ghribi

Version 17 introduces major architectural improvements to the collective effects simulation framework, focusing on MPI parallelization, memory efficiency, and robustness.

---

## Key Changes: utilities56 → utilities58

### 1. MPI Parallelization

Full MPI support for distributed computing across multiple nodes/ranks:

- **Particle distribution**: Particles are divided among MPI ranks for parallel tracking
- **Collective operations**: Uses `MPI.gather()`, `MPI.Barrier()`, `MPI.allreduce()` for synchronization
- **Rank 0 I/O**: Only rank 0 handles HDF5 file writing to prevent conflicts
- **MPI-aware physics elements**:
  - Wake fields with collective communication
  - IBS (Intrabeam Scattering) with MPI reductions
  - Transverse damper with centroid synchronization

**Usage:**
```bash
srun --mpi=pmix -n 8 python run_simulation.py --wake 1 --ibs 1 ...
```

### 2. Context Manager Pattern

The `_collective_` class now supports Python's context manager protocol for automatic resource cleanup:

```python
# OLD (utilities56):
func = _collective_(_inputs=_inputs)
func.track()
# HDF5 file must be manually closed

# NEW (utilities58):
with _collective_(_inputs=_inputs) as func:
    func._track()
# HDF5 automatically closed, even on errors
```

**Benefits:**
- Prevents HDF5 file corruption on crashes
- Automatic cleanup of resources
- Proper exception handling

### 3. Chunked Tracking

Memory-efficient tracking that processes turns in chunks:

- **Prevents memory overflow**: Essential for long simulations with many particles
- **Configurable chunk size**: `self.chunk_size = 10` (turns per chunk)
- **Progress tracking**: tqdm progress bar shows chunk completion
- **Statistics merging**: `_merge_chunk_stats()` combines results across chunks

### 4. Enhanced Error Handling

Comprehensive error messages with clear diagnostics:

```python
# JSON file validation
if not os.path.exists(self.filename):
    raise RuntimeError(f"Beam parameter file not found: {self.filename}")

# Parameter validation
except KeyError as e:
    raise RuntimeError(f"Missing required parameter: {e}, Mode: '{mode}'")
```

### 5. HDF5 Improvements

- **SWMR mode**: Single Writer Multiple Reader for concurrent access
- **Atomic writes**: Prevents partial writes on interruption
- **File lock handling**: Graceful handling of locked files with backup

### 6. Energy Ramp Support

Energy ramping during tracking (lattice mode only):

```python
_inputs = {
    'ramp': True,  # Enable energy ramp
    ...
}
```

---

## File Structure

```
v17/
├── _classes/
│   ├── utilities58.py      # Main simulation class (CURRENT)
│   ├── utilities56.py      # Previous version (reference)
│   └── __pycache__/
├── _inputs/
│   └── fccee_params.json   # Beam parameters
├── run_simulation.py       # Entry point
├── submit_single.sh        # SLURM script (MPI/CPU)
├── submit_single_gpu.sh    # SLURM script (GPU)
└── logs/                   # Job output logs
```

---

## SLURM Configuration

### MPI/CPU (HPC partition)
```bash
#SBATCH --partition=hpc
#SBATCH --nodes=1
#SBATCH --ntasks=8           # MPI ranks
#SBATCH --cpus-per-task=8    # OpenMP threads per rank
#SBATCH --mem=120G
#SBATCH --time=1-00:00:00

export OMP_NUM_THREADS=8
srun --mpi=pmix -n 8 python run_simulation.py ...
```

### GPU (V100 partition)
```bash
#SBATCH --partition=gpu_v100
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:1
#SBATCH --mem=64G

python run_simulation.py --kernel gpu ...
```

---

## Usage

### Basic Simulation
```bash
python run_simulation.py \
    --wake 1 \
    --ibs 1 \
    --damper 0 \
    --jitter 0 \
    --origin lattice \
    --particles 1000000 \
    --turns 2243 \
    --mode z \
    --kernel omp
```

### Submit to SLURM
```bash
# MPI job
sbatch submit_single.sh

# GPU job
sbatch submit_single_gpu.sh

# With custom parameters
sbatch --export=ALL,WAKE=1,IBS=1,PARTICLES=500000 submit_single.sh
```

---

## Output

Results are saved to SPS storage:
```
/sps/m4cast/FCCee/_results/_results_ccin2p3/<dir_name>/
├── data/
│   └── output_combined.h5   # Statistics (emittance, beam size, tunes, etc.)
└── figures/
```

---

## Dependencies

- Python 3.11+
- xsuite (xtrack, xfields, xobjects, xpart)
- mpi4py
- h5py
- numpy, scipy
- tqdm

Conda environment: `/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim`

---

## Known Limitations

1. **LineSegmentMap with ramp**: Energy ramp only works with full lattice tracking, not with LineSegmentMap
2. **GPU + collective effects**: Some collective elements require CPU context for MPI communication
3. **Time limit**: Jobs exceeding 1 day may hit maintenance windows; use checkpointing (planned for v18)

---

## Changelog

### v17 (January 2025)
- Added full MPI parallelization
- Implemented context manager pattern
- Added chunked tracking for memory efficiency
- Enhanced error handling and validation
- Added HDF5 SWMR mode
- Added energy ramp support
- Fixed conda activation on compute nodes
- Optimized SLURM configurations for CC-IN2P3

### v16 and earlier
- See previous branch documentation
