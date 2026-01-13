# FCCee Array Job Submission Guide

This guide explains how to submit multiple simulation configurations as a SLURM array job on CCIN2P3.

## Overview

The array job system allows you to run **32 different parameter combinations** in a single submission. Each combination runs as a separate task within the array job.

### Parameter Combinations

The following parameters vary across the 32 simulations:

| Parameter | Values | Count |
|-----------|--------|-------|
| `wake` | 0, 1 | 2 |
| `ibs` | 0, 1 | 2 |
| `damper` | 0, 1 | 2 |
| `jitter` | 1 | 1 (fixed) |
| `origin` | map, lattice | 2 |
| `ramp` | 0, 1 | 2 |
| `particles` | 1,000,000 | 1 (fixed) |
| `turns` | 2443 | 1 (fixed) |
| `mode` | z | 1 (fixed) |
| `kernel` | cpu | 1 (fixed) |
| `comp` | ccin2p3 | 1 (fixed) |

**Total combinations:** 2 × 2 × 2 × 1 × 2 × 2 = **32 simulations**

## Quick Start

### Step 1: Generate Parameter Combinations

```bash
cd /pbs/throng/m4cast/projects/fcc-ee/cloned_repo/xsuite_heb/code/v17
./manage_array_jobs.sh generate
```

This creates `parameter_combinations.csv` with all 32 combinations.

### Step 2: Preview Combinations

```bash
./manage_array_jobs.sh preview
```

This shows the first 10 parameter combinations and the total count.

### Step 3: Submit Array Job

```bash
./manage_array_jobs.sh submit
```

This submits all 32 simulations as an array job. You'll be asked to confirm before submission.

## Management Commands

The `manage_array_jobs.sh` script provides several commands:

```bash
./manage_array_jobs.sh [command]
```

Available commands:

- **`generate`** - Generate parameter combinations CSV file
- **`preview`** - Preview all parameter combinations
- **`submit`** - Submit the array job (with confirmation)
- **`status`** - Check status of running array jobs
- **`cancel`** - Cancel all running array jobs
- **`clean`** - Clean up old log files
- **`help`** - Show help message

### Examples

```bash
# Generate parameters and preview
./manage_array_jobs.sh generate
./manage_array_jobs.sh preview

# Submit jobs
./manage_array_jobs.sh submit

# Check job status
./manage_array_jobs.sh status

# Cancel all jobs (if needed)
./manage_array_jobs.sh cancel

# Clean up old logs
./manage_array_jobs.sh clean
```

## Manual Submission

If you prefer manual control, you can submit directly with `sbatch`:

```bash
# First, generate parameter combinations
python generate_parameter_combinations.py

# Then submit the array job
sbatch submit_array.sh
```

## Monitoring Jobs

### Understanding Array Job Display

**Important:** An array job appears as **ONE entry** in the queue, not 32 separate jobs!

When you run `squeue`, you'll see something like:
```
   JOBID PARTITION     NAME     USER ST       TIME  NODES
21307441_[1-32]  htc fccee_ar  aghribi PD       0:00      1
```

This single entry `21307441_[1-32]` represents **all 32 tasks**. This is the whole point of array jobs - easier management with one job ID!

### Check Job Status

```bash
# Using management script (shows running/pending breakdown)
./manage_array_jobs.sh status

# View the array job (shows as one entry)
squeue -u $USER

# See individual task status
squeue -j JOBID

# More detailed view showing each task
squeue -u $USER -o "%.18i %.9P %.30j %.8u %.8T %.10M %.6D %R"
```

As tasks start running, they appear individually:
```
   JOBID PARTITION     NAME     USER ST       TIME  NODES NODELIST
21307441_1       htc fccee_ar  aghribi  R       0:15      1 node123
21307441_2       htc fccee_ar  aghribi  R       0:15      1 node124
21307441_3       htc fccee_ar  aghribi  R       0:15      1 node125
21307441_[4-32]  htc fccee_ar  aghribi PD       0:00      1 (Resources)
```

This shows:
- Tasks 1-3 are **running** (R)
- Tasks 4-32 are **pending** (PD) - waiting for resources

### View Logs

Each array task creates separate log files:

```bash
# Standard output
logs/fccee_array_JOBID_TASKID.out

# Standard error
logs/fccee_array_JOBID_TASKID.err

# View specific task
cat logs/fccee_array_12345_1.out

# Monitor in real-time
tail -f logs/fccee_array_12345_1.out

# View all outputs
tail logs/fccee_array_12345_*.out

# Check for errors
grep -i error logs/fccee_array_12345_*.err
```

## Understanding the Parameter File

The `parameter_combinations.csv` file contains all parameter combinations:

```csv
wake,ibs,damper,jitter,origin,ramp,particles,turns,mode,kernel,comp
0,0,0,1,map,0,1000000,2443,z,cpu,ccin2p3
0,0,0,1,map,1,1000000,2443,z,cpu,ccin2p3
0,0,0,1,lattice,0,1000000,2443,z,cpu,ccin2p3
...
```

Each row (except the header) corresponds to one array task. The task ID determines which row is used:
- Task 1 → Row 2 (first data row)
- Task 2 → Row 3
- ...
- Task 32 → Row 33

## SLURM Array Job Settings

The array job is configured in [submit_array.sh](submit_array.sh):

```bash
#SBATCH --job-name=fccee_array
#SBATCH --array=1-32              # 32 tasks
#SBATCH --time=00-02:00           # 2 hours per task
#SBATCH --partition=htc           # High-throughput computing
#SBATCH --mem 16G                 # 16GB memory per task
#SBATCH --cpus-per-task 16        # 16 CPUs per task
```

### Adjusting Resources

To modify resources for all tasks, edit [submit_array.sh](submit_array.sh):

```bash
#SBATCH --time=00-04:00           # 4 hours
#SBATCH --mem 32G                 # 32GB memory
#SBATCH --cpus-per-task 32        # 32 CPUs
#SBATCH --partition=hpc           # Use HPC partition
```

### Limiting Concurrent Tasks

To limit how many tasks run simultaneously:

```bash
#SBATCH --array=1-32%8            # Run max 8 tasks at once
```

This is useful if the cluster is busy or you want to avoid overwhelming resources.

## Output Organization

Each simulation creates its own output directory based on parameters:

```
lattice_20260112_w1_ibs0_d0_j1_ramp/    # wake=1, ibs=0, damper=0, jitter=1, ramp=1
map_20260112_w0_ibs1_d1_j1_ramp/        # wake=0, ibs=1, damper=1, jitter=1, ramp=1
...
```

The directory naming convention:
- `{origin}_{date}_w{wake}_ibs{ibs}_d{damper}_j{jitter}_ramp`

## Customizing Parameters

To change the parameter ranges:

1. Edit [generate_parameter_combinations.py](generate_parameter_combinations.py):

```python
parameters = {
    'wake': [0, 1],           # Modify these
    'ibs': [0, 1],
    'damper': [0, 1],
    'jitter': [1],
    'origin': ['map', 'lattice'],
    'ramp': [0, 1],
    'particles': [int(1e6), int(2e6)],  # Add more values
    'turns': [2443],
    # ...
}
```

2. Regenerate combinations:

```bash
./manage_array_jobs.sh generate
```

3. Update the array size in [submit_array.sh](submit_array.sh):

```bash
#SBATCH --array=1-N              # N = new total combinations
```

## Troubleshooting

### Problem: Parameter file not found

**Error:**
```
ERROR: Parameter file parameter_combinations.csv not found!
```

**Solution:**
```bash
./manage_array_jobs.sh generate
```

### Problem: No jobs found in status

**Solution:** Jobs may have already completed. Check logs in `logs/` directory.

### Problem: Array job fails immediately

**Solution:** Check the first task's error log:
```bash
cat logs/fccee_array_JOBID_1.err
```

Common issues:
- Environment not activated
- Missing dependencies
- Parameter file format error

### Problem: Some tasks fail while others succeed

**Solution:**
1. Identify failed tasks from logs
2. Check specific error messages in `.err` files
3. Resubmit specific tasks if needed:

```bash
sbatch --array=5,12,18 submit_array.sh  # Resubmit tasks 5, 12, and 18
```

## Advanced Usage

### Submit Subset of Combinations

To run only specific parameter combinations:

```bash
# Run only tasks 1-10
sbatch --array=1-10 submit_array.sh

# Run specific tasks
sbatch --array=1,5,10,15,20 submit_array.sh

# Run with step
sbatch --array=1-32:2 submit_array.sh  # Run 1,3,5,7,...,31 (odd numbers)
```

### Email Notifications

The script is configured to send emails on job completion/failure:

```bash
#SBATCH --mail-user=adnan.ghribi@ganil.fr
#SBATCH --mail-type=end,fail
```

To disable:
```bash
#SBATCH --mail-type=NONE
```

### Dependency Chains

To run another job after all array tasks complete:

```bash
# Submit array job
ARRAY_JOB=$(sbatch submit_array.sh | awk '{print $4}')

# Submit dependent job
sbatch --dependency=afterok:$ARRAY_JOB post_process.sh
```

## Comparison: Single vs Array Jobs

### Single Job Submission ([submit_single.sh](submit_single.sh))
- ✓ Good for testing
- ✓ Simple to understand
- ✗ Manual submission for each configuration
- ✗ Harder to track multiple jobs

### Array Job Submission ([submit_array.sh](submit_array.sh))
- ✓ Submit all configurations at once
- ✓ Easy to track (single job ID)
- ✓ Automatic parameter management
- ✓ Efficient resource allocation
- ✗ Slightly more complex setup

## Resource Estimation

For each simulation with 1M particles and 2443 turns:
- **Runtime:** ~30-120 minutes (depends on physics enabled)
- **Memory:** ~16GB
- **CPUs:** 16 cores

**Total for 32 simulations:**
- **Sequential time:** ~16-64 hours
- **With 8 concurrent tasks:** ~2-8 hours
- **With 32 concurrent tasks:** ~30-120 minutes (if resources available)

## Support

For issues:
- **Array job system:** This documentation
- **SLURM questions:** CCIN2P3 support (https://support.cc.in2p3.fr)
- **Simulation issues:** adnan.ghribi@ganil.fr
