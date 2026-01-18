# FCCee Collective Effects Simulation - v18

## Overview

**Date of creation:** January 18, 2025
**Author:** Adnan Ghribi

Version 18 builds on v17's MPI parallelization to add:
- **Experiment-centric architecture**: Each simulation is a unique experiment with config, metadata, and checkpoint
- **Checkpointing system**: Time-based checkpointing for long-running simulations
- **Auto-resume capability**: Automatic job resubmission when time limits are reached

---

## Planned Features

### 1. Experiment Manager

Each simulation creates a unique experiment folder with:

**PBS (lightweight files):**
```
/pbs/throng/m4cast/projects/fcc-ee/experiments/
└── w0_i1_d0_j0_lattice_z_20250118_143052/
    ├── config.json        # All simulation parameters
    ├── metadata.json      # Status, progress, job info
    └── checkpoint.npz     # Particle state + current turn
```

**SPS (heavy data - existing):**
```
/sps/m4cast/FCCee/_results/_results_ccin2p3/
└── w0_i1_d0_j0_lattice_z_20250118_143052/
    ├── data/output_combined.h5
    └── figures/
```

### 2. Checkpointing

- **Time-based**: Save checkpoint every ~2 hours
- **Pre-timeout signal**: SLURM sends USR1 10 min before timeout
- **Graceful shutdown**: Save final checkpoint before job termination

### 3. Auto-Resume

```bash
# New simulation
python run_simulation.py --wake 1 --ibs 1 ...

# Resume from checkpoint
python run_simulation.py --resume w0_i1_d0_j0_lattice_z_20250118_143052
```

### 4. Job Chaining

Jobs automatically resubmit when:
- Time limit approaching (via SLURM signal)
- Simulation incomplete after job ends

---

## File Structure

```
v18/
├── _classes/
│   ├── utilities58.py          # Core simulation (from v17)
│   └── experiment_manager.py   # NEW: Experiment lifecycle management
├── _inputs/
│   └── fccee_params.json
├── legacy/
│   └── run_simulation.py       # v17 reference
├── logs/
├── run_simulation.py           # NEW: Updated with experiment manager
├── submit_single.sh            # MPI submit script
└── submit_single_gpu.sh        # GPU submit script
```

---

## Implementation Status

- [ ] ExperimentManager class
- [ ] Time-based checkpointing
- [ ] SLURM signal handling (USR1)
- [ ] Auto-resubmit on timeout
- [ ] Resume from checkpoint
- [ ] Experiment summary on completion

---

## Dependencies

Same as v17:
- Python 3.11+
- xsuite (xtrack, xfields, xobjects, xpart)
- mpi4py
- h5py
- numpy, scipy
- tqdm

---

## Changelog

### v18 (January 2025)
- Experiment-centric architecture (planned)
- Checkpointing system (planned)
- Auto-resume capability (planned)

### v17
- MPI parallelization
- Context manager pattern
- Chunked tracking
- Enhanced error handling
