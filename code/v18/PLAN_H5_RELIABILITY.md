# Plan: H5 Reliability, Live Monitoring & Experiment Organization

## Current Issues

### Issue 1: H5 files corrupt after timeout
- **Root cause**: SWMR mode (`swmr=True`) leaves files in "open for write" state when job is killed
- **Evidence**: 21 broken files with "file is already open for write" errors
- **Impact**: Cannot analyze interrupted simulations

### Issue 2: Cannot distinguish experiment status visually
- All experiments mixed in same folder (PBS + SPS)
- No way to know if an experiment is running, completed, failed, or interrupted
- Accumulating clutter makes analysis difficult

### Issue 3: Cannot monitor results while simulation runs
- H5 file locked during execution
- Cannot diagnose problems before job ends
- Wastes compute time on failing simulations

---

## Proposed Solution Architecture

### A. Dual-File Strategy for Live Monitoring

```
SPS data directory:
  {exp_id}/data/
    ├── output_live.h5      # Readable anytime (updated on checkpoint)
    └── output_combined.h5  # Final file (written at completion)
```

**How it works:**
1. `output_live.h5`: Opened/closed on each checkpoint write (never kept open)
2. `output_combined.h5`: Only created at successful completion
3. Analysis notebook reads `output_live.h5` for in-progress experiments

### B. Experiment Status Tracking

**Option 1: Status file in SPS directory**
```
{exp_id}/data/
    ├── .status             # Contains: running|completed|failed|interrupted
    ├── output_live.h5
    └── output_combined.h5  # Only exists if completed
```

**Option 2: Metadata-based filtering (use existing PBS metadata)**
- Already have metadata.json with status field
- Add helper functions to filter experiments by status

**Recommendation**: Option 1 + Option 2 combined
- Status file for quick filesystem-level filtering
- Metadata for detailed programmatic filtering

### C. Analysis Notebook Helpers

Add utility functions:
```python
def list_experiments(status=None):
    """List experiments filtered by status (running/completed/failed/interrupted)"""

def get_live_h5(exp_id):
    """Get path to live H5 file for monitoring"""

def is_experiment_running(exp_id):
    """Check if experiment is currently running"""

def cleanup_failed_experiments(dry_run=True):
    """Remove or archive failed experiment data"""
```

---

## Implementation Steps

### Phase 1: Fix H5 Writing (Critical)

1. **Remove SWMR mode** - Not needed since only Rank 0 writes
   - Change `h5py.File(..., swmr=True)` to `h5py.File(...)`

2. **Create `_write_live_statistics()` method**
   - Opens fresh file, writes, closes immediately
   - Called on each checkpoint
   - File path: `output_live.h5`

3. **Keep `_write_statistics2()` for final file**
   - Only called on successful completion
   - File path: `output_combined.h5`

### Phase 2: Status Tracking

1. **Write status file on state changes**
   - `experiment_manager.mark_running()` → write "running"
   - `experiment_manager.mark_completed()` → write "completed"
   - `experiment_manager.mark_failed()` → write "failed"
   - `experiment_manager.mark_interrupted()` → write "interrupted"

2. **Status file location**: `{sps_dir}/data/.status`

### Phase 3: Analysis Notebook Updates

1. **Add experiment discovery functions**
   ```python
   def discover_experiments(status_filter=None):
       """Scan PBS metadata and return filtered list"""
   ```

2. **Smart file loading**
   ```python
   def load_experiment(exp_id, prefer_live=False):
       """Load completed file or live file based on status"""
   ```

3. **Monitoring dashboard cell**
   - Show all running experiments
   - Show progress (turns completed)
   - Estimated time remaining

### Phase 4: Cleanup Utilities

1. **Archive script** for old experiments
2. **Delete corrupt files** script
3. **Validate H5 files** before loading

---

## Code Changes Summary

### Files to modify:

1. **`_classes/utilities59.py`**
   - Remove `swmr=True` from h5py.File()
   - Add `_write_live_statistics()` method
   - Update `_write_statistics_incremental()` to write to live file

2. **`_classes/experiment_manager.py`**
   - Add `write_status_file()` method
   - Call it from `mark_running/completed/failed/interrupted`

3. **`analysis/analysis_01.ipynb`**
   - Add experiment discovery functions
   - Add smart loading with status awareness
   - Add monitoring dashboard

4. **New: `analysis/experiment_utils.py`**
   - Reusable functions for experiment management
   - Can be imported by notebook and CLI scripts

---

## Quick Test Plan

Before full implementation, run a short test:

1. Submit 1-hour job with `origin=map` (fast init)
2. Verify checkpoint writes to `output_live.h5`
3. Read `output_live.h5` from notebook while job runs
4. Let job complete or timeout
5. Verify final file is readable

---

## User Decisions

1. **Status file format**: Filename-based (`.running`, `.completed`, `.failed`, `.interrupted`)
2. **Live file update frequency**: More frequent than 2h (optimize for memory)
3. **Backup files**: Remove - dual file system replaces this
4. **Compute metadata**: Add to metadata.json when experiment ends:
   - Total compute time
   - Partition used
   - Number of nodes/tasks/cpus
   - Memory requested/used
   - Job ID
5. **Validation**: Run light test job first (fewer macroparticles)
6. **Array jobs**: Create submit script for parameter sweeps

---

## Implementation Order

1. Fix H5 writing (remove SWMR, dual file)
2. Add status files (`.running`, `.completed`, etc.)
3. Add compute metadata on completion
4. Run validation test (light job)
5. Create array job submission script
6. Update analysis notebook
