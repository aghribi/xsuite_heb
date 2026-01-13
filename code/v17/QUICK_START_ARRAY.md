# Quick Start: Array Job Submission

## What You Get

An automated system to run **32 simulations** with different parameter combinations:
- wake: [0, 1]
- ibs: [0, 1]
- damper: [0, 1]
- origin: [map, lattice]
- ramp: [0, 1]
- Fixed: jitter=1, particles=1M, turns=2443

## Three Simple Steps

### 1. Generate Parameter Combinations

```bash
cd /pbs/throng/m4cast/projects/fcc-ee/cloned_repo/xsuite_heb/code/v17
./manage_array_jobs.sh generate
```

### 2. Preview Combinations (Optional)

```bash
./manage_array_jobs.sh preview
```

Output:
```
ID   wake  ibs  damper  jitter  origin    ramp   particles    turns  mode  kernel  comp
---------------------------------------------------------------------------------------------------------
  1  0     0    0       1       map       0      1000000      2443   z     cpu     ccin2p3
  2  0     0    0       1       map       1      1000000      2443   z     cpu     ccin2p3
  3  0     0    0       1       lattice   0      1000000      2443   z     cpu     ccin2p3
  ...
Total: 32 combinations
```

### 3. Submit Jobs

```bash
./manage_array_jobs.sh submit
```

Confirms before submission:
```
Do you want to submit 32 simulation jobs? (y/n)
```

## Monitor Progress

**Note:** You'll see **ONE job** in the queue (e.g., `21307441_[1-32]`), not 32 separate entries. This single entry represents all 32 tasks - that's how array jobs work!

```bash
# Check status (shows running/pending breakdown)
./manage_array_jobs.sh status

# View queue (shows as one array job)
squeue -u $USER

# See individual tasks
squeue -j JOBID

# View logs
tail -f logs/fccee_array_*_1.out

# Check all results
ls -lh logs/fccee_array_*.out
```

## Files Created

| File | Purpose |
|------|---------|
| [parameter_combinations.csv](parameter_combinations.csv) | All 32 parameter sets |
| [submit_array.sh](submit_array.sh) | SLURM array job script |
| [generate_parameter_combinations.py](generate_parameter_combinations.py) | Parameter generator |
| [manage_array_jobs.sh](manage_array_jobs.sh) | Job management helper |
| [ARRAY_JOB_README.md](ARRAY_JOB_README.md) | Detailed documentation |

## Common Commands

```bash
# Generate parameters
./manage_array_jobs.sh generate

# Preview combinations
./manage_array_jobs.sh preview

# Submit all jobs
./manage_array_jobs.sh submit

# Check job status
./manage_array_jobs.sh status

# Cancel all jobs
./manage_array_jobs.sh cancel

# Clean logs
./manage_array_jobs.sh clean
```

## Job Configuration

Each simulation gets:
- **Time:** 2 hours
- **Memory:** 16GB
- **CPUs:** 16 cores
- **Partition:** htc

To change these, edit [submit_array.sh](submit_array.sh).

## Output Logs

Each task creates separate logs:
```
logs/fccee_array_JOBID_1.out     # Task 1 output
logs/fccee_array_JOBID_1.err     # Task 1 errors
logs/fccee_array_JOBID_2.out     # Task 2 output
...
```

## Simulation Outputs

Each simulation creates a directory:
```
lattice_20260112_w1_ibs0_d0_j1_ramp/
map_20260112_w0_ibs1_d1_j1_ramp/
...
```

## Need Help?

- **Full documentation:** See [ARRAY_JOB_README.md](ARRAY_JOB_README.md)
- **Environment setup:** See [ENVIRONMENT_READY.md](ENVIRONMENT_READY.md)
- **Single jobs:** Use [submit_single.sh](submit_single.sh)
