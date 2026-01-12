# Code Robustness Assessment - utilities57.py

**Date:** 2026-01-09
**File:** [code/v17/_classes/utilities57.py](code/v17/_classes/utilities57.py)
**Notebook:** [code/v17/test2.ipynb](code/v17/test2.ipynb)

---

## Executive Summary

This assessment identifies critical robustness issues in the `_collective_` class, particularly around HDF5 file handling, exception management, and parameter validation. The main issue reported by the user - HDF5 files not closing when jobs fail - has been confirmed and multiple related issues have been identified.

---

## Critical Issues

### 1. **HDF5 File Not Closing on Errors** ⚠️ CRITICAL

**Location:** [utilities57.py:416](code/v17/_classes/utilities57.py#L416)

**Problem:**
- HDF5 file is opened in `_set_path()` at line 416: `self.output_data = h5py.File(..., "w", ...)`
- File is only closed in two locations:
  - Line 840: `_write_statistics2()` method
  - Line 912: `copy_bunch_file()` method
- **If any error occurs during initialization or tracking, the file is NEVER closed**
- This leaves the file in an inconsistent state, causing errors on subsequent runs in the same directory

**Impact:**
- Corrupted HDF5 files
- Unable to rerun simulations in the same output directory
- Manual cleanup required (delete .h5 files)
- Data loss if simulation was partially complete

**Affected Methods:**
- `__init__()` - No exception handling
- `_set_params()` - Can fail on beam parameter loading
- `_set_line_param()` - Can fail on lattice operations (27 seconds runtime!)
- `_set_ramp()` - Can fail on pickle file loading
- `_set_bunch()` - Can fail on particle generation
- `_set_wake()` - Can fail on wake file reading
- `_track()` - Can fail during tracking (longest operation)

**Evidence from code:**
```python
# Line 372 - Commented out close() suggests they've struggled with this
# self.output_data.close()

# Line 416 - File opened but no guarantee it will close
self.output_data = h5py.File(self.output_statistics_file, "w", libver="latest", swmr=True)
```

### 2. **No Exception Handling** ⚠️ HIGH PRIORITY

**Location:** Throughout [utilities57.py](code/v17/_classes/utilities57.py)

**Problem:**
- The entire `__init__` method (lines 265-297) has no try-except blocks
- Long-running operations (twiss calculation, tracking) can fail silently or crash
- No graceful degradation or error recovery
- No cleanup of partially created resources

**Example Scenarios:**
1. User runs with `n_turns=60000`, tracking fails at turn 30000 → all data lost
2. Lattice file is corrupted → crashes without closing HDF5
3. Out of memory during tracking → HDF5 file left open
4. Wake file path incorrect → crash before tracking even starts

### 3. **File Opening Mode Issues** ⚠️ MEDIUM PRIORITY

**Location:** [utilities57.py:416](code/v17/_classes/utilities57.py#L416)

**Problem:**
- Uses mode `"w"` (write, truncate) which overwrites existing files
- If a previous run created output files, they're silently overwritten
- No check if files are already open (by another process or failed run)
- No backup of existing results before overwriting

**Better Approach:**
- Check if file exists and is open before writing
- Offer to backup existing results
- Use unique filenames with timestamps or hashes
- Implement file locking mechanism

### 4. **Resource Cleanup Issues** ⚠️ MEDIUM PRIORITY

**Problem Areas:**

**Temporary Files:**
```python
# Line 707-716 in _set_wake()
temp_file = make_unique('temp.txt')
np.savetxt(temp_file, ...)
# ... operations ...
os.remove(temp_file)  # ← If error occurs before this, temp file never cleaned up
```

**Context Managers Not Used:**
- HDF5 file should use `with h5py.File(...) as f:`
- Pickle loading should use `with open(...) as f:`
- Ensures automatic cleanup even on exceptions

### 5. **MPI Synchronization Issues** ⚠️ MEDIUM PRIORITY

**Location:** [utilities57.py:941-1015](code/v17/_classes/utilities57.py#L941-L1015)

**Problem:**
- If one MPI rank fails, others wait indefinitely at `MPI.COMM_WORLD.Barrier()` (line 1015)
- No timeout mechanism
- No error propagation between ranks
- Rank 0 gathers statistics (line 1007) but no error handling if gather fails

**Impact:**
- Hung jobs on HPC clusters
- Wasted computational resources
- Difficult debugging (which rank failed?)

### 6. **Parameter Validation Missing** ⚠️ LOW-MEDIUM PRIORITY

**Problem:**
- No validation of input parameters in `_inputs` dictionary
- Invalid combinations silently proceed (e.g., `origin='map'` with `wake=True` may have issues)
- No checks for:
  - `n_macroparticles > 0`
  - `n_turns > 0`
  - Valid `mode` values
  - Valid `kernel` values
  - Valid file paths before attempting to open
  - Sufficient memory for requested particles × turns

### 7. **Memory Management** ⚠️ MEDIUM PRIORITY

**Location:** [utilities57.py:750-789](code/v17/_classes/utilities57.py#L750-L789)

**Problem in `_compute_statistics()`:**
```python
# Line 755: Hard-coded sample size
self.n_sample = min(1000, n_part)

# Lines 761-767: Loads ALL particle data into memory
x_sample = monitor.x[selected_indices, :]
y_sample = monitor.y[selected_indices, :]
```

**Issues:**
- For long runs (60000 turns × 1000 particles × 6 coordinates), monitor data can exceed memory
- No chunked processing for large datasets
- No memory checks before allocation
- Chunk size calculation exists (lines 147-156) but not consistently used

---

## Moderate Issues

### 8. **Inconsistent File State Management**

**Problem:**
The file is closed and reopened multiple times:
- Line 840: Closed in `_write_statistics2()`
- Line 911-923: Closed and reopened in `copy_bunch_file()`

This pattern suggests unclear ownership and lifecycle management.

### 9. **Hard-coded Paths and Defaults**

**Locations:**
- Line 304: `self.optics_file = self.input_dir + 'heb_ring_z_v24.1_fodo.json'`
- Line 307: `self.wakefile = self.input_dir + 'heb_wake_round_cu_30.0mm.csv'`
- Line 508: `ramp_path = '_inputs/ramp_Z_overshoot_no_wigglers.pickle'`

**Problem:**
- Paths may not exist on all systems
- No validation before attempting to open
- Difficult to test with different configurations

### 10. **Commented-out Code**

**Locations:**
- Line 372: `# self.output_data.close()`
- Line 402: `# os.makedirs(self.data_directory + 'moments', exist_ok=True)`

**Issues:**
- Indicates uncertainty about correct implementation
- Makes code harder to understand
- Should be removed or implemented properly

---

## Test Configuration Issues

### 11. **Insufficient Testing of Parameter Combinations**

**From test2.ipynb cell 5-6:**
```python
# User wants to test all combinations but current approach is incomplete
for wake in [True, False]:
    for ibs in [True, False]:
        for damper in [True, False]:
            for jitter in [True, False]:
                func_run(wake, ibs, damper, jitter)  # 2^4 = 16 combinations
```

**Missing Test Coverage:**
- `origin` variations ('map' vs 'lattice')
- `kernel` variations ('cpu', 'gpu', 'omp')
- `bunch` variations ('matched' vs 'unmatched')
- `detuning`, `dispersion`, `gaussian_noise` variations
- `ramp` variations
- Error scenarios (invalid inputs, missing files, out of memory)

**Issues with Current Test:**
- No error handling if one combination fails → all subsequent tests skipped
- No result comparison between configurations
- No automated validation of outputs
- Runs sequentially (16 combinations × ~74 seconds = 20 minutes)

---

## Recommendations Priority List

### Immediate Actions (Critical)

1. **Implement proper HDF5 file cleanup**
   - Use Python context managers (`with` statement)
   - Add try-finally blocks to ensure file closure
   - Implement `__enter__` and `__exit__` methods for the class

2. **Add exception handling to `__init__`**
   - Wrap each initialization step in try-except
   - Log errors with context (which step failed, why)
   - Clean up resources on failure

3. **Implement file locking/checking**
   - Check if output file exists before opening
   - Use file locks to prevent concurrent access
   - Offer to backup or use unique filenames

### Short-term Actions (High Priority)

4. **Add parameter validation**
   - Create `_validate_inputs()` method
   - Check all required parameters are present
   - Validate parameter types and ranges
   - Check file paths exist before use

5. **Improve MPI error handling**
   - Add timeouts to MPI barriers
   - Implement error broadcasting between ranks
   - Add rank-specific error logging

6. **Add memory checks**
   - Estimate memory requirements before allocation
   - Check available memory vs required memory
   - Warn user if memory may be insufficient

### Medium-term Actions (Medium Priority)

7. **Create comprehensive test suite**
   - Parametrized tests for all input combinations
   - Error scenario tests (missing files, invalid inputs)
   - Memory limit tests
   - MPI tests with intentional failures

8. **Implement checkpointing**
   - Save simulation state periodically
   - Allow resuming from checkpoint on failure
   - Particularly important for long runs (60000 turns)

9. **Improve logging**
   - Add structured logging (use Python `logging` module)
   - Log all parameter values at start
   - Log memory usage, timing for each step
   - Separate log files per MPI rank

### Long-term Actions (Lower Priority)

10. **Refactor file management**
    - Create separate `FileManager` class
    - Handle all HDF5 operations in one place
    - Implement automatic backup/versioning

11. **Configuration management**
    - Move hard-coded defaults to config file
    - Use JSON schema for validation
    - Support multiple config profiles

12. **Performance monitoring**
    - Add memory profiling
    - Track CPU/GPU utilization
    - Identify bottlenecks for optimization

---

## Proposed Code Fixes

See separate file: `ROBUSTNESS_FIXES.md` for detailed code examples.

---

## Testing Strategy

### Phase 1: Unit Tests
- Test each `_set_*` method independently
- Mock external dependencies (files, MPI)
- Test error conditions

### Phase 2: Integration Tests
- Test combinations of parameters
- Test with small datasets (10 particles, 10 turns)
- Verify all outputs are created correctly

### Phase 3: Stress Tests
- Large particle counts (10^6)
- Long runs (60000 turns)
- Memory constraints
- Concurrent runs in same directory

### Phase 4: Error Recovery Tests
- Simulate failures at each step
- Verify cleanup occurs
- Verify error messages are helpful
- Test recovery from checkpoints

---

## Monitoring Recommendations

1. **Add progress tracking:**
   - Current turn / total turns
   - Estimated time remaining
   - Memory usage trends

2. **Add health checks:**
   - Verify HDF5 file integrity periodically
   - Check particle losses
   - Monitor for NaN/Inf values

3. **Add summary reports:**
   - Execution time per major step
   - Resource usage statistics
   - Success/failure status with reasons

---

## Conclusion

The code has significant robustness issues, primarily around resource management and error handling. The HDF5 file not closing on errors is the most critical issue and should be addressed immediately. Implementing the recommended fixes will make the code production-ready and able to handle the full matrix of parameter combinations reliably.

**Estimated effort for critical fixes:** 1-2 days
**Estimated effort for all recommended fixes:** 1-2 weeks

---

## Related Files

- [utilities57.py](code/v17/_classes/utilities57.py) - Main implementation
- [test2.ipynb](code/v17/test2.ipynb) - Test notebook
- [to do.md](code/v17/to do.md) - Known issues tracker
- Output directory: `_results/results_bench/delete_me/`
