# Robustness Analysis and Testing Guide

**Date:** 2026-01-09
**Author:** Claude Code
**Project:** FCC-ee High Energy Booster - Single Bunch Instabilities

---

## Overview

This directory contains a comprehensive robustness analysis of the `_collective_` class ([utilities57.py](code/v17/_classes/utilities57.py)) and proposed fixes for identified issues.

### Quick Start

1. **Read the assessment**: [ROBUSTNESS_ASSESSMENT.md](ROBUSTNESS_ASSESSMENT.md)
2. **Run diagnostics**: `python test_robustness.py --diagnose`
3. **Run quick tests**: `python test_robustness.py --quick`
4. **Review proposed fixes**: [ROBUSTNESS_FIXES.md](ROBUSTNESS_FIXES.md)

---

## Documents Created

### 1. [ROBUSTNESS_ASSESSMENT.md](ROBUSTNESS_ASSESSMENT.md) 📋
**Comprehensive analysis of code robustness issues**

Key findings:
- **Critical Issue**: HDF5 files not closing on errors (confirmed)
- **11 distinct robustness issues** identified and categorized
- **Priority ranking** from Critical to Low
- **Impact analysis** for each issue
- **Recommendations** with implementation timeline

**Read this first** to understand what's wrong and why.

### 2. [ROBUSTNESS_FIXES.md](ROBUSTNESS_FIXES.md) 🔧
**Concrete code fixes with examples**

Provides:
- **8 detailed code fixes** with before/after examples
- **Implementation using Python context managers** (`with` statement)
- **Input validation** function
- **Safe file handling** with backups
- **Exception handling** patterns
- **Comprehensive test framework**
- **Implementation priority** (Phase 1-3)

**Use this** to implement the fixes in your code.

### 3. [test_robustness.py](test_robustness.py) 🧪
**Executable test script for immediate use**

Features:
- Tests current code (no modifications required)
- Diagnoses HDF5 file issues
- Tests error scenarios
- Quick test mode (5 tests, ~5 minutes)
- Full sweep mode (32 combinations)
- Generates CSV reports with detailed results

**Run this** to assess current code behavior.

---

## Critical Issue: HDF5 Files Not Closing

### The Problem

When your simulation fails (for any reason), the HDF5 output file remains open and locked. This causes:

```
OSError: errno = 11, error message = 'Resource temporarily unavailable'
```

On the next run in the same directory, you get:
```
OSError: Unable to open file (unable to lock file, errno = 11, error message = 'Resource temporarily unavailable')
```

### Root Cause

```python
# In utilities57.py, line 416:
self.output_data = h5py.File(self.output_statistics_file, "w", libver="latest", swmr=True)

# File is only closed in two places:
# - Line 840: _write_statistics2() - only if tracking succeeds
# - Line 912: copy_bunch_file() - only if this method is called

# If ANY error occurs in between, the file is NEVER closed!
```

### Immediate Workaround

```bash
# Find and remove locked HDF5 files
cd _results/results_bench/delete_me/data/
rm -f *.h5

# Or backup first
mv *.h5 backup/
```

### Permanent Fix

Implement the context manager pattern from [ROBUSTNESS_FIXES.md](ROBUSTNESS_FIXES.md#fix-1-hdf5-file-cleanup-with-context-manager).

---

## Using the Test Script

### 1. Diagnose Current Issues

```bash
cd code/v17/
python test_robustness.py --diagnose
```

This will:
- Scan all HDF5 files in `_results/results_bench/`
- Identify locked/corrupted files
- Suggest cleanup commands

### 2. Quick Robustness Test

```bash
python test_robustness.py --quick
```

Runs 5 test cases:
- Baseline (no collective effects)
- With IBS only
- With wake only
- With map origin
- With wake + IBS

**Duration**: ~5 minutes with default settings

### 3. Full Parameter Sweep

```bash
python test_robustness.py --full --turns 100 --particles 1000
```

Tests all 32 combinations:
- wake: True/False
- ibs: True/False
- damper: True/False
- jitter: True/False
- origin: lattice/map

**Duration**: ~30-60 minutes depending on parameters

### 4. Error Scenario Testing

```bash
python test_robustness.py --errors
```

Tests:
- Invalid input parameters
- Missing files
- File cleanup after errors

### 5. Custom Test

```python
from test_robustness import RobustnessTest

tester = RobustnessTest(n_turns=10, n_macroparticles=100)

# Test specific combination
result = tester.test_single_combination(
    wake=True,
    ibs=True,
    damper=False,
    jitter=False,
    origin='lattice',
    ramp=True
)

print(result['success'])
print(result['error_message'] if not result['success'] else 'OK')
```

---

## Implementation Roadmap

### Phase 1: Critical Fixes (1-2 days)

**Priority**: Immediate
**Effort**: Low-Medium

Implement from [ROBUSTNESS_FIXES.md](ROBUSTNESS_FIXES.md):
1. Context manager (`__enter__`, `__exit__`, `_cleanup`)
2. Input validation (`_validate_inputs`)
3. Safe file handling in `_set_path()`
4. Update notebook to use `with` statement

**Impact**: Fixes the HDF5 locking issue completely

### Phase 2: Exception Handling (2-3 days)

**Priority**: High
**Effort**: Medium

Add try-except blocks to all `_set_*` methods:
- `_set_line_param()` - Most time-consuming (27s)
- `_set_ramp()` - File loading
- `_set_wake()` - File loading and temp files
- `_set_bunch()` - Particle generation
- `_track()` - Main tracking loop

**Impact**: Graceful error handling with informative messages

### Phase 3: Advanced Features (1 week)

**Priority**: Medium
**Effort**: Medium-High

Implement:
- Checkpointing for long runs
- Progress monitoring
- MPI error handling with timeouts
- Comprehensive logging
- Memory profiling

**Impact**: Production-ready code for HPC environments

---

## Test Results Interpretation

### Example Output

```
TEST SUMMARY
================================================================================
Total tests: 5
Passed: 3
Failed: 2
Success rate: 60.0%
Total duration: 245.3s
Average duration: 49.1s

HDF5 File Statistics:
  Files created: 5/5
  Files accessible: 3/5
  Files properly closed: 2/5  ← ISSUE: 3 files not closed!
  ⚠ WARNING: 3 files not properly closed!

FAILURE BREAKDOWN:
  RuntimeError: 2

FAILED TESTS:
  Test: w1_ibs0_d0_j0_lattice
    Error: RuntimeError
    Message: Failed to configure wake field: Wake file not found
```

### What This Tells You

1. **Success Rate**: 60% means 40% of combinations fail
2. **HDF5 Statistics**: 3/5 files not properly closed → **CRITICAL ISSUE**
3. **Failure Types**: All failures are RuntimeError → Check file paths
4. **Next Steps**:
   - Check wake file paths
   - Implement file validation before use
   - Implement context manager to fix file closing

---

## Comparing Before/After Fixes

### Before (Current Code)

```python
# test2.ipynb - current usage
func = _collective_(_inputs=_inputs)  # If this fails, HDF5 file left open
```

**Issues**:
- ✗ File not closed on error
- ✗ No input validation
- ✗ Silent failures
- ✗ Cannot rerun in same directory after error

### After (With Fixes)

```python
# test2.ipynb - safe usage
try:
    with _collective_(_inputs=_inputs) as func:
        func.track()
        print("✓ Simulation completed successfully")
except ValueError as e:
    print(f"✗ Invalid inputs: {e}")
except RuntimeError as e:
    print(f"✗ Simulation failed: {e}")
except KeyboardInterrupt:
    print("✗ Interrupted by user")
```

**Benefits**:
- ✓ File always closed (even on error)
- ✓ Input validated before starting
- ✓ Clear error messages
- ✓ Can rerun immediately
- ✓ Graceful handling of Ctrl+C

---

## Recommended Testing Workflow

### Step 1: Baseline Testing

```bash
# 1. Check current state
python test_robustness.py --diagnose

# 2. Clean up any locked files
rm _results/results_bench/*/data/*.h5

# 3. Run quick tests with current code
python test_robustness.py --quick
```

### Step 2: Implement Critical Fixes

1. Backup current code:
   ```bash
   cp _classes/utilities57.py _classes/utilities57_backup.py
   ```

2. Implement fixes from [ROBUSTNESS_FIXES.md](ROBUSTNESS_FIXES.md):
   - Add `__enter__`, `__exit__`, `_cleanup` methods
   - Add `_validate_inputs` method
   - Modify `_set_path()` for safe file handling

3. Update [test2.ipynb](test2.ipynb):
   ```python
   # Change from:
   func = _collective_(_inputs=_inputs)

   # To:
   with _collective_(_inputs=_inputs) as func:
       func.track()
   ```

### Step 3: Validation Testing

```bash
# Test with fixes applied
python test_robustness.py --quick

# Compare results - should see:
# - 100% of files properly closed
# - Better error messages
# - No locked files after failures
```

### Step 4: Full Testing

```bash
# Run full parameter sweep
python test_robustness.py --full --turns 100 --particles 1000

# Check comprehensive test report
cat _results/test_reports/robustness_test_*.csv
```

---

## Monitoring Progress

### Test Report Files

After running tests, check:

```bash
_results/test_reports/
├── robustness_test_20260109_153045.csv        # Main results
└── robustness_test_20260109_153045_failures.txt  # Detailed failures
```

### CSV Columns

The test report includes:
- `test_id`: Unique identifier
- `success`: True/False
- `duration`: Seconds
- `error_type`: Exception type if failed
- `error_message`: Error description
- `h5_file_exists`: Was file created?
- `h5_accessible`: Can file be opened?
- `h5_closed_properly`: Was file properly closed?

### Tracking Improvements

Compare reports before/after fixes:

```python
import pandas as pd

before = pd.read_csv('_results/test_reports/robustness_test_20260109_120000.csv')
after = pd.read_csv('_results/test_reports/robustness_test_20260109_150000.csv')

print("Success rate improvement:")
print(f"  Before: {before['success'].mean()*100:.1f}%")
print(f"  After:  {after['success'].mean()*100:.1f}%")

print("\nFiles properly closed:")
print(f"  Before: {before['h5_closed_properly'].sum()}/{len(before)}")
print(f"  After:  {after['h5_closed_properly'].sum()}/{len(after)}")
```

---

## Integration with Existing Workflow

### Current Workflow (test2.ipynb)

```python
# Cell 1: Imports
from _classes.utilities57 import _collective_

# Cell 2: Define parameters
_inputs = {...}

# Cell 3: Run simulation
func = _collective_(_inputs=_inputs)  # Everything happens in __init__

# Cell 4: Analyze results
# Access func.output_statistics_file
```

### Improved Workflow

```python
# Cell 1: Imports
from _classes.utilities57 import _collective_
import time

# Cell 2: Define parameters
_inputs = {
    'n_macroparticles': int(1e3),
    'n_turns': 2,
    'mode': 'z',
    'origin': 'lattice',
    'kernel': 'cpu',
    'comp': 'bench',
    'dir_name': "test_simulation",
    'ramp': True,
    # ... other parameters
}

# Cell 3: Run simulation with error handling
start_time = time.time()

try:
    with _collective_(_inputs=_inputs) as func:
        # Tracking now separate from initialization
        func.track()

        print(f"✓ Simulation completed in {time.time()-start_time:.1f}s")
        print(f"✓ Output file: {func.output_statistics_file}")

        # Can access results here
        h5_file = func.output_statistics_file

except ValueError as e:
    print(f"✗ Invalid inputs: {e}")

except RuntimeError as e:
    print(f"✗ Simulation failed: {e}")
    print("  Check log for details")

except KeyboardInterrupt:
    print("\n✗ Interrupted by user")
    print("  Partial results may be available")

# Cell 4: Analyze results (only if successful)
if 'h5_file' in locals():
    import h5py
    with h5py.File(h5_file, 'r') as f:
        # Analyze data
        pass
```

---

## Troubleshooting

### Issue: "Resource temporarily unavailable"

```
OSError: errno = 11, error message = 'Resource temporarily unavailable'
```

**Cause**: HDF5 file is locked by a crashed process or wasn't closed properly

**Solution**:
```bash
# Find the locked file
python test_robustness.py --diagnose

# Remove it
rm _results/results_bench/delete_me/data/output_0.h5

# Or implement the context manager fix
```

### Issue: Test script fails to import

```
ModuleNotFoundError: No module named '_classes'
```

**Solution**:
```bash
# Make sure you're in the correct directory
cd code/v17/

# Or set PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:/path/to/code/v17"
```

### Issue: Tests pass but real simulation fails

**Cause**: Tests use small parameters (10 turns, 100 particles), but real simulation uses large parameters

**Solution**:
```bash
# Run tests with realistic parameters
python test_robustness.py --quick --turns 2443 --particles 10000
```

### Issue: Out of memory errors

**Cause**: Estimated memory requirement exceeds available memory

**Solution**:
- Reduce `n_turns` or `n_macroparticles`
- Use chunked tracking (requires code modification)
- Add memory validation (see Fix #2 in ROBUSTNESS_FIXES.md)

---

## Next Steps

1. **Immediate** (Today):
   - Run `python test_robustness.py --diagnose`
   - Run `python test_robustness.py --quick`
   - Review [ROBUSTNESS_ASSESSMENT.md](ROBUSTNESS_ASSESSMENT.md)

2. **Short-term** (This week):
   - Implement context manager fix (Phase 1)
   - Add input validation
   - Test with `python test_robustness.py --full`

3. **Medium-term** (Next 2 weeks):
   - Add exception handling to all methods (Phase 2)
   - Implement checkpointing
   - Create automated test suite for CI/CD

4. **Long-term** (Next month):
   - Comprehensive logging
   - Performance profiling
   - Documentation updates

---

## Questions?

If you have questions about:
- **The assessment**: See [ROBUSTNESS_ASSESSMENT.md](ROBUSTNESS_ASSESSMENT.md)
- **How to fix**: See [ROBUSTNESS_FIXES.md](ROBUSTNESS_FIXES.md)
- **How to test**: Run `python test_robustness.py --help`
- **Specific errors**: Check the test report CSV files

---

## Summary

### What You Now Have

✅ **Comprehensive assessment** of code robustness issues
✅ **Concrete fixes** with code examples
✅ **Test script** ready to run immediately
✅ **Implementation roadmap** with priorities
✅ **Documentation** for future reference

### What to Do Next

1. Run diagnostics to understand current state
2. Implement Phase 1 critical fixes (1-2 days effort)
3. Test with the robustness test script
4. Proceed with Phase 2-3 as needed

### Expected Outcomes

After implementing Phase 1 fixes:
- ✅ No more locked HDF5 files
- ✅ Can rerun simulations in same directory
- ✅ Clear error messages when things fail
- ✅ No manual cleanup required

Good luck with your simulations! 🚀
