# Testing the Chunking Fix

## What Was Fixed

✅ **Turn chunking:** Process 10 turns at a time instead of all 2443
✅ **Particle sampling:** Monitor 1% (10k) of particles instead of all 1M
✅ **Memory reduction:** 546 GB → ~5 MB per chunk

## Quick Test

### Step 1: Submit Test Job

```bash
cd /pbs/throng/m4cast/projects/fcc-ee/cloned_repo/xsuite_heb/code/v17

# Test with first array task only
sbatch --array=1 submit_array.sh
```

### Step 2: Monitor Progress

```bash
# Watch the output
tail -f logs/fccee_array_*_1.out

# Check for errors
tail -f logs/fccee_array_*_1.err
```

### Step 3: Expected Output

You should see:
```
Rank 0: Tracking 1000000 particles, monitoring 10000 (chunked)
Rank 0: turns 0-10:   0%|          | 0/245 [00:00<?, ?it/s]
Rank 0: turns 0-10:   1%|          | 2/245 [00:05<10:30, 2.60s/it]
...
Rank 0: turns 0-10: 100%|██████████| 245/245 [21:05<00:00, 5.16s/it]
Rank 0: Tracking complete (1000000/1000000 particles survived)
Rank 0: All statistics computed and combined
✓ Statistics written to HDF5 file
```

## What to Look For

### ✅ SUCCESS Indicators

1. **No memory errors**
   - No "Unable to allocate" messages
   - Job completes without exit code 2

2. **Chunking working**
   - Progress bar shows: "Rank 0: turns 0-10: X/245"
   - Each chunk processes 10 turns
   - 245 total chunks (2443 turns / 10)

3. **Monitoring sample**
   - Message shows: "monitoring 10000 (chunked)"
   - Not "monitoring 1000000"

4. **Completion**
   - "Tracking complete" message
   - "Statistics written to HDF5 file"
   - Exit code 0

### ❌ FAILURE Indicators

1. **Memory errors**
```
Error: Unable to allocate 546. GiB
```
→ Chunking not working

2. **No chunking message**
```
Monitor initialized for 1000000 particles  # BAD!
```
→ Old code still running

3. **Job fails quickly** (< 5 minutes)
→ Check error log for import/syntax errors

## Memory Check

After job completes, check efficiency:

```bash
# Replace JOBID with your job ID
seff JOBID
```

Expected:
```
Memory Utilized: 12.5 GB
Memory Efficiency: 78% of 16 GB
```

Should be **well under 16GB** now!

## If Test Succeeds

Submit all 32 jobs:

```bash
# Submit full array
sbatch submit_array.sh

# Or use management script
./manage_array_jobs.sh submit
```

## If Test Fails

### Import Error?
```
NameError: name 'tqdm' is not defined
```
→ Should not happen (tqdm already imported), but if it does, check line 30 of utilities57.py

### Wrong chunk_size?
```
Check what self.chunk_size is set to:
grep "self.chunk_size =" _classes/utilities57.py
```
Should show: `self.chunk_size = 10`

### Still out of memory?
Reduce chunk size further in `_classes/utilities57.py` line 506:
```python
self.chunk_size = 5  # Was 10
```

## Rollback if Needed

```bash
# Restore previous version
cp _classes/utilities57_backup_before_chunking.py _classes/utilities57.py

# Resubmit test
sbatch --array=1 submit_array.sh
```

## Performance Expectations

With chunking:
- **Time per chunk:** ~5 seconds
- **Total chunks:** 245
- **Estimated runtime:** ~20-30 minutes per simulation
- **Memory peak:** 12-15 GB (was 200+ GB)

## Summary

| Metric | Before | After |
|--------|--------|-------|
| Memory per monitor | 546 GB | 5 MB |
| Particles monitored | 1,000,000 | 10,000 |
| Turns per step | 2,443 | 10 |
| Can run on htc? | ❌ NO | ✅ YES |

---

**Start testing:** `sbatch --array=1 submit_array.sh`
**Monitor:** `tail -f logs/fccee_array_*_1.out`
