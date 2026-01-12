# SLURM Parallel Simulations - Quick Start

## 🚀 Setup (One Time)

1. **Test the setup locally:**
   ```bash
   python test_slurm_setup.py
   ```

2. **Configure for your cluster:**
   - Edit `submit_all.py`:
     - Update `SLURM_CONFIG` (walltime, memory, partition)
     - Update `ENVIRONMENT_SETUP` (module loads, conda environment)

## 📊 Basic Workflow

### 1. Test Locally First
```bash
# Quick test with minimal parameters
python run_simulation.py \
    --wake 0 --ibs 0 --damper 0 --jitter 0 \
    --origin lattice --ramp 1 \
    --particles 50 --turns 2
```

### 2. Submit All Jobs
```bash
# Preview what will be submitted (dry run)
python submit_all.py --dry-run --submit

# Submit all 32 configurations
python submit_all.py --submit
```

### 3. Monitor Jobs
```bash
# Check job status
squeue -u $USER

# Watch a specific job output
tail -f logs/fccee_w0_ibs0_d0_j0_lattice_ramp_<jobid>.out

# Cancel all jobs
scancel -u $USER
```

### 4. Analyze Results
```bash
# Batch analysis of all results
python batch_analysis.py

# Interactive analysis in notebook
jupyter notebook analysis.ipynb
```

## 🎯 Common Use Cases

### Quick Parameter Scan (Fast)
```bash
python submit_all.py --submit \
    --particles 100 \
    --turns 100 \
    --walltime 01:00:00
```

### Production Run (Accurate)
```bash
python submit_all.py --submit \
    --particles 10000 \
    --turns 10000 \
    --walltime 48:00:00 \
    --memory 64GB
```

### Wake Field Study Only
```bash
python submit_all.py --submit \
    --origin lattice \
    --ibs 0 \
    --damper 0
```

### Single Configuration
```bash
# Edit parameters in submit_single.sh, then:
sbatch submit_single.sh

# Or pass parameters:
sbatch submit_single.sh --export=WAKE=1,IBS=1,ORIGIN=lattice
```

## 📁 Output Structure

```
code/v17/
├── slurm_jobs/              # Generated job scripts
│   └── job_w0_ibs0_d0_j0_lattice_ramp.sh
├── logs/                    # Job output logs
│   └── fccee_w0_ibs0_d0_j0_lattice_ramp_12345.out
└── _results/results_bench/  # Simulation results
    └── lattice_20260112_w0_ibs0_d0_j0_ramp/
        └── output_0.h5      # HDF5 results file
```

## 🔧 Parameter Combinations

By default, runs **32 configurations** (all combinations of):
- wake: [0, 1]
- ibs: [0, 1]
- damper: [0, 1]
- jitter: [0, 1]
- origin: ['lattice', 'map']
- ramp: [1] (always on)

## 📈 Analysis Examples

### Load and Plot Single File
```python
from analysis import plot_transverse_emittances

plot_transverse_emittances(
    ['_results/results_bench/lattice_date_w0_ibs0_d0_j0_ramp/output_0.h5', 'Baseline']
)
```

### Compare Two Configurations
```python
from analysis import plot_all_quantities

plot_all_quantities(
    ['_results/.../w0_ibs0.../output_0.h5', 'No Wake'],
    ['_results/.../w1_ibs0.../output_0.h5', 'With Wake']
)
```

### Batch Analysis
```bash
# Automatic comparison plots for all results
python batch_analysis.py --results-dir _results/results_bench/
```

## 🐛 Troubleshooting

| Problem | Solution |
|---------|----------|
| Job fails immediately | Check `logs/*.err` for errors |
| Out of memory | Increase `--memory` or reduce `--particles` |
| Wrong environment | Edit `ENVIRONMENT_SETUP` in `submit_all.py` |
| HDF5 file locked | Phase 1&2 fixes prevent this; kill zombie jobs if needed |
| Jobs pending forever | Check partition status: `sinfo` |

## 📚 Documentation

- **SLURM_GUIDE.md** - Complete documentation
- **PHASE_1_COMPLETE.md** - Context manager & input validation
- **PHASE_2_COMPLETE.md** - Exception handling
- **analysis.ipynb** - Interactive analysis examples

## 🆘 Quick Help

```bash
# Script help
python run_simulation.py --help
python submit_all.py --help
python batch_analysis.py --help

# Test setup
python test_slurm_setup.py

# SLURM commands
squeue -u $USER           # Check job status
scancel <jobid>           # Cancel a job
seff <jobid>              # Check job efficiency
scontrol show job <jobid> # Detailed job info
```

## 🎓 Typical Workflow

1. **Test locally** with minimal parameters
2. **Submit small batch** to verify cluster setup
3. **Check first results** to ensure correctness
4. **Submit full production run** with desired parameters
5. **Monitor progress** with `squeue` and log files
6. **Analyze results** with `batch_analysis.py` or `analysis.ipynb`
7. **Generate plots** for publication/presentation

---

For detailed information, see **SLURM_GUIDE.md**
