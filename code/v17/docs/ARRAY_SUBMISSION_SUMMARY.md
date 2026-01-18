# Array Job Submission System - Summary

## ✓ Setup Complete!

Your array job submission system has been created and is ready to use.

## What Was Created

### 1. Core Scripts

#### [generate_parameter_combinations.py](generate_parameter_combinations.py)
Generates all 32 parameter combinations based on your specifications:
- wake: [0, 1]
- ibs: [0, 1]
- damper: [0, 1]
- origin: [map, lattice]
- ramp: [0, 1]
- Fixed parameters: jitter=1, particles=1M, turns=2443

#### [submit_array.sh](submit_array.sh)
SLURM array job submission script that:
- Submits 32 tasks (one per parameter combination)
- Each task gets: 16GB RAM, 16 CPUs, 2 hours
- Uses the htc partition
- Reads parameters from CSV file
- Creates individual log files per task

#### [manage_array_jobs.sh](manage_array_jobs.sh)
Helper script for managing array jobs with commands:
- `generate` - Create parameter combinations
- `preview` - View combinations before submission
- `submit` - Submit with confirmation
- `status` - Check running jobs
- `cancel` - Cancel all jobs
- `clean` - Remove old logs

### 2. Generated Files

#### [parameter_combinations.csv](parameter_combinations.csv)
Contains all 32 parameter combinations (already generated)

### 3. Documentation

- **[QUICK_START_ARRAY.md](QUICK_START_ARRAY.md)** - Quick reference (start here!)
- **[ARRAY_JOB_README.md](ARRAY_JOB_README.md)** - Complete documentation
- **[ENVIRONMENT_READY.md](ENVIRONMENT_READY.md)** - Environment setup confirmation

## How to Use

### Option 1: Interactive (Recommended for First Time)

```bash
cd /pbs/throng/m4cast/projects/fcc-ee/cloned_repo/xsuite_heb/code/v17

# 1. Preview what will be run
./manage_array_jobs.sh preview

# 2. Submit jobs (asks for confirmation)
./manage_array_jobs.sh submit

# 3. Monitor progress
./manage_array_jobs.sh status
```

### Option 2: Direct Submission

```bash
cd /pbs/throng/m4cast/projects/fcc-ee/cloned_repo/xsuite_heb/code/v17

# Submit directly (no confirmation)
sbatch submit_array.sh
```

## Parameter Combinations

All 32 combinations of:

| Task | wake | ibs | damper | origin | ramp |
|------|------|-----|--------|--------|------|
| 1 | 0 | 0 | 0 | map | 0 |
| 2 | 0 | 0 | 0 | map | 1 |
| 3 | 0 | 0 | 0 | lattice | 0 |
| 4 | 0 | 0 | 0 | lattice | 1 |
| 5 | 0 | 0 | 1 | map | 0 |
| ... | ... | ... | ... | ... | ... |
| 32 | 1 | 1 | 1 | lattice | 1 |

View full list with: `./manage_array_jobs.sh preview`

## Expected Results

### Timeline
- **Single simulation:** ~30-120 minutes
- **All 32 sequential:** ~16-64 hours
- **With 8 concurrent:** ~2-8 hours
- **With 32 concurrent:** ~30-120 minutes (if cluster allows)

### Outputs
Each simulation creates:
- Output directory: `{origin}_{date}_w{wake}_ibs{ibs}_d{damper}_j{jitter}_ramp/`
- Log files: `logs/fccee_array_JOBID_TASKID.out` and `.err`

### Resource Usage
Per simulation:
- **Memory:** 16GB
- **CPUs:** 16 cores
- **Time:** Up to 2 hours

Total array job:
- **Total memory (if all run at once):** 512GB
- **Total CPUs (if all run at once):** 512 cores

## Monitoring & Management

### Important: Array Jobs Show as ONE Entry in Queue

When you check the queue, you'll see:
```
21307441_[1-32]  htc  fccee_array  aghribi  PD  0:00  1
```

This **single entry** represents all 32 tasks! You don't see 32 separate jobs - that's the advantage of array jobs.

### Monitoring Commands

```bash
# Check what's running (shows breakdown of running/pending)
./manage_array_jobs.sh status

# View queue (one array job entry)
squeue -u $USER

# See individual task status
squeue -j JOBID

# View specific task output
tail -f logs/fccee_array_12345_1.out

# Check for errors across all tasks
grep -i error logs/fccee_array_*.err

# Cancel entire array job with one command
./manage_array_jobs.sh cancel
# or: scancel JOBID
```

## Customization

### Change Resources

Edit [submit_array.sh](submit_array.sh):

```bash
#SBATCH --time=00-04:00          # 4 hours per task
#SBATCH --mem 32G                # 32GB per task
#SBATCH --cpus-per-task 32       # 32 CPUs per task
```

### Limit Concurrent Tasks

Edit [submit_array.sh](submit_array.sh):

```bash
#SBATCH --array=1-32%8           # Max 8 tasks at once
```

### Change Parameters

Edit [generate_parameter_combinations.py](generate_parameter_combinations.py), then:

```bash
./manage_array_jobs.sh generate
./manage_array_jobs.sh preview
```

## Differences from Single Submission

### Single Job ([submit_single.sh](submit_single.sh))
- Submit one simulation at a time
- Manual parameter specification
- Good for testing

### Array Job ([submit_array.sh](submit_array.sh))
- Submit all 32 simulations at once
- Automatic parameter management
- Unified job ID for all tasks
- Efficient for parameter sweeps

## Next Steps

1. **Test first** (recommended):
   ```bash
   # Submit just first 3 tasks as test
   sbatch --array=1-3 submit_array.sh
   ```

2. **Submit all**:
   ```bash
   ./manage_array_jobs.sh submit
   ```

3. **Monitor**:
   ```bash
   watch -n 30 './manage_array_jobs.sh status'
   ```

## Troubleshooting

### Jobs not starting?
- Check cluster queue: `squeue -u $USER`
- Verify resources available: `sinfo -p htc`

### Jobs failing immediately?
- Check first task log: `cat logs/fccee_array_*_1.err`
- Verify environment: Task should show Python version in output

### Out of memory errors?
- Increase `--mem` in [submit_array.sh](submit_array.sh)
- Or reduce `--particles` in parameter file

## Support

- **Array job questions:** See [ARRAY_JOB_README.md](ARRAY_JOB_README.md)
- **Environment issues:** See [ENVIRONMENT_READY.md](ENVIRONMENT_READY.md)
- **CCIN2P3 support:** https://support.cc.in2p3.fr
- **Simulation issues:** adnan.ghribi@ganil.fr

---

**Ready to submit 32 simulations!** 🚀

Start with: `./manage_array_jobs.sh preview` then `./manage_array_jobs.sh submit`
