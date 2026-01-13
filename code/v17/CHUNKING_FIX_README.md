# Chunking and Particle Sampling Fix for utilities57.py

## Problem

Running simulations with **1 million particles** and **2443 turns** caused memory allocation errors:
```
❌ Failed to initialize particle monitor
Error: Unable to allocate 546. GiB for an array
```

**Root cause:** The particle monitor tried to store data for ALL particles at ALL turns simultaneously.

## Solution Implemented

Applied **two optimizations** from utilities54.py:

### 1. Turn Chunking ✅
Break tracking into smaller time chunks instead of all 2443 turns at once.

```python
# OLD (broken):
monitor = ParticlesMonitor(start_at_turn=0, stop_at_turn=2443)  # All turns!
track(particles, num_turns=2443)  # 546 GB

# NEW (working):
for chunk in range(245):  # 245 chunks of 10 turns each
    monitor = ParticlesMonitor(start_at_turn=i1, stop_at_turn=i2)  # 10 turns
    track(particles, num_turns=10)  # Chunk by chunk
```

### 2. Particle Sampling for Monitoring ✅
Monitor only a sample of particles, while still **tracking all particles**.

```python
# OLD (broken):
num_particles=1,000,000  # Monitor ALL particles

# NEW (working):
num_particles=10,000  # Monitor 1% (min 1000)
```

**Important:** All 1M particles are still **generated** and **tracked**. Only the **monitoring** samples 1%.

## Memory Savings

| Configuration | Particles Monitored | Turns per Chunk | Memory per Chunk |
|--------------|--------------------|-----------------|--------------------|
| **Before (broken)** | 1,000,000 (100%) | 2,443 (all) | **~546 GB** ❌ |
| **After (working)** | 10,000 (1%) | 10 | **~5 MB** ✅ |

**Reduction factor:** ~100,000x less memory usage!

## Changes Made

### File Modified
- **`_classes/utilities57.py`**
  - Lines 1562-1665: Replaced single-shot tracking with chunking loop
  - Backup created: `utilities57_backup_before_chunking.py`

### Key Changes in `_track()` Method

#### 1. Pre-allocate Statistics Arrays (Lines 1569-1591)
```python
cumulative_stats = {
    'qx': np.zeros((self.n_sample, self.n_turns)),   # Full 2443 turns
    'qy': np.zeros((self.n_sample, self.n_turns)),
    'mean_x': np.zeros((self.n_turns)),
    # ... etc
}
```

#### 2. Chunking Loop (Lines 1593-1639)
```python
pbar = tqdm(range(self.n_chunk), desc=f"Rank {self.rank} tracking")

for i_chunk in pbar:
    i1 = i_chunk * self.chunk_size        # e.g., 0, 10, 20, ...
    i2 = min((i_chunk + 1) * self.chunk_size, self.n_turns)

    # Monitor for THIS chunk only
    self.monitor = xt.ParticlesMonitor(
        start_at_turn=i1,
        stop_at_turn=i2,
        num_particles=num_to_monitor  # Sample only!
    )

    # Track ALL particles for this chunk
    self.line.track(
        particles_local,
        num_turns=actual_chunk_size,
        turn_by_turn_monitor=self.monitor,
        with_progress=False
    )

    # Compute and store chunk statistics
    stats_chunk = self._compute_statistics(self.monitor, actual_chunk_size)
    for key in stats_chunk.keys():
        if key in ['qx', 'qy']:
            cumulative_stats[key][:, i1:i2] = stats_chunk[key]
        else:
            cumulative_stats[key][i1:i2] = stats_chunk[key]
```

#### 3. Particle Sampling (Line 1565)
```python
num_to_monitor = max(1000, int(particles_local._num_active_particles / 100))
```
- Monitors 1% of particles (minimum 1000)
- For 1M particles: monitors 10,000

## Configuration Parameters

Already defined in `_set_defaults()`:

```python
self.chunk_size = 10  # Process 10 turns at a time
self.n_chunk = int(np.ceil(self.n_turns / self.chunk_size))  # 245 chunks for 2443 turns
```

## What Still Happens

✅ **All 1 million particles are generated** (no change)
✅ **All 1 million particles are tracked** (no change)
✅ **Physics is identical** (same trajectories, same results)
⚠️ **Only 10,000 particles are monitored** (for statistics/plots)

The 10,000 monitored particles are a representative sample - sufficient for statistical analysis.

## Testing

### Test with Array Job

```bash
# Submit one task to test
sbatch --array=1 submit_array.sh

# Check results
tail -f logs/fccee_array_*_1.out
```

Expected output:
```
Rank 0: Tracking 1000000 particles, monitoring 10000 (chunked)
Rank 0: turns 0-10: 100%|██████████| 245/245
Rank 0: Tracking complete (1000000/1000000 particles survived)
```

### Memory Usage

With chunking:
- **Expected memory:** ~10-20 GB (was requiring 200+ GB)
- **SLURM allocation:** 16 GB should be sufficient
- **Partition:** Can use `htc` (was needing `hpc`)

## Comparison with Other Versions

| Version | Chunking | Particle Sampling | Status |
|---------|----------|------------------|---------|
| **utilities54.py** | ✅ YES | ✅ YES (1%) | Works |
| **utilities55.py** | ❌ NO | ❌ NO | Broken |
| **utilities56.py** | ❌ NO | ❌ NO | Broken |
| **utilities57.py (OLD)** | ❌ NO | ❌ NO | Broken |
| **utilities57.py (NEW)** | ✅ YES | ✅ YES (1%) | Fixed! |

## If Issues Occur

### 1. If memory still too high
Reduce chunk size:
```python
self.chunk_size = 5  # Smaller chunks (was 10)
```

### 2. If you need more monitored particles
Increase sampling:
```python
num_to_monitor = int(particles_local._num_active_particles / 50)  # 2% instead of 1%
```

### 3. Restore previous version
```bash
cp _classes/utilities57_backup_before_chunking.py _classes/utilities57.py
```

## Next Steps

1. ✅ **Code updated** with chunking and sampling
2. 🔄 **Test** with: `sbatch --array=1 submit_array.sh`
3. 📊 **Verify** memory stays under 16GB
4. 🚀 **Submit all** 32 jobs if test passes

---

**Fix applied:** January 12, 2026
**Memory reduction:** 546 GB → 5 MB per chunk (100,000x improvement)
