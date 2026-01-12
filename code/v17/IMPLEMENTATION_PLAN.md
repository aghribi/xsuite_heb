# Implementation Plan - Robustness Improvements

**Date Started:** 2026-01-09
**Project:** FCC-ee HEB - utilities57.py Robustness Improvements
**Approach:** Incremental fixes with backup → improve → test → correct cycle

---

## Overview

This plan implements robustness improvements to [utilities57.py](code/v17/_classes/utilities57.py) in a systematic, incremental manner. Each fix follows a rigorous cycle to ensure stability.

### Cycle for Each Fix

```
1. BACKUP    → Create timestamped backup of current working version
2. IMPROVE   → Implement the specific fix
3. TEST      → Run fast, low-memory tests (10 turns, 100 particles)
4. CORRECT   → Fix any issues found in testing
5. VALIDATE  → Run full validation when all fixes in a phase are done
6. NEXT      → Move to next fix
```

### Version Naming Convention

```
utilities57.py              → Current working version (always)
utilities57_YYYYMMDD_HHMM_backup.py   → Timestamped backups
utilities57_phase1.py       → Completed Phase 1
utilities57_phase2.py       → Completed Phase 2
utilities57_phase3.py       → Completed Phase 3 (final)
```

---

## Phase 1: Critical Fixes (Target: 1-2 Days)

**Goal:** Fix the HDF5 file locking issue and add input validation

**Status:** ⏳ Not Started

### Fix 1.1: Add Context Manager Infrastructure

**Priority:** 🔴 CRITICAL
**Files:** `utilities57.py`
**Estimated Time:** 2-3 hours

- [ ] **BACKUP**
  - [ ] Create backup: `utilities57_20260109_phase1_start.py`
  - [ ] Verify backup is identical: `diff utilities57.py utilities57_20260109_phase1_start.py`

- [ ] **IMPROVE**
  - [ ] Add `__enter__()` method
  - [ ] Add `__exit__()` method
  - [ ] Add `_cleanup()` method
  - [ ] Rename current `__init__()` logic to `_initialize()`
  - [ ] Simplify `__init__()` to just store inputs
  - [ ] Update docstring with context manager usage

- [ ] **TEST**
  - [ ] Create test script: `test_fix_1_1.py`
  - [ ] Test: Normal execution (success case)
  - [ ] Test: Simulated error during initialization
  - [ ] Test: Simulated error during tracking
  - [ ] Test: KeyboardInterrupt (Ctrl+C)
  - [ ] Verify: HDF5 file closed in all cases
  - [ ] Run: `python test_robustness.py --quick`

- [ ] **CORRECT**
  - [ ] Document any issues found: `IMPLEMENTATION_NOTES.md`
  - [ ] Apply corrections
  - [ ] Re-test after corrections

- [ ] **VALIDATE**
  - [ ] All tests pass
  - [ ] No locked HDF5 files after errors
  - [ ] Commit changes with message: "Phase 1.1: Add context manager infrastructure"

**Success Criteria:**
- ✅ Can use `with _collective_(...) as func:` syntax
- ✅ HDF5 file always closes, even on errors
- ✅ No locked files remain after failures
- ✅ All quick tests pass

---

### Fix 1.2: Add Input Validation

**Priority:** 🔴 CRITICAL
**Files:** `utilities57.py`
**Estimated Time:** 2-3 hours

- [ ] **BACKUP**
  - [ ] Create backup: `utilities57_20260109_fix1_1_complete.py`
  - [ ] Tag: After Fix 1.1 completion

- [ ] **IMPROVE**
  - [ ] Add `_validate_inputs()` method
  - [ ] Add `_estimate_memory_requirement()` method
  - [ ] Validate required parameters exist
  - [ ] Validate parameter types and ranges
  - [ ] Validate file paths exist
  - [ ] Check memory requirements
  - [ ] Call `_validate_inputs()` early in `_initialize()`

- [ ] **TEST**
  - [ ] Test: Missing required parameters
  - [ ] Test: Invalid n_turns (negative, zero)
  - [ ] Test: Invalid n_macroparticles (negative, zero)
  - [ ] Test: Invalid mode ('invalid_mode')
  - [ ] Test: Invalid kernel ('invalid_kernel')
  - [ ] Test: Invalid origin ('invalid_origin')
  - [ ] Test: GPU kernel without CuPy
  - [ ] Test: Missing optics file
  - [ ] Test: Insufficient memory
  - [ ] Run: `python test_robustness.py --errors`

- [ ] **CORRECT**
  - [ ] Fix any validation logic errors
  - [ ] Improve error messages
  - [ ] Re-test

- [ ] **VALIDATE**
  - [ ] Invalid inputs caught before file creation
  - [ ] Error messages are clear and actionable
  - [ ] Valid inputs pass without issues
  - [ ] Commit: "Phase 1.2: Add input validation"

**Success Criteria:**
- ✅ Invalid inputs rejected before resource allocation
- ✅ Clear, helpful error messages
- ✅ No HDF5 files created for invalid inputs
- ✅ Memory check warns before out-of-memory errors

---

### Fix 1.3: Safe File Handling

**Priority:** 🔴 CRITICAL
**Files:** `utilities57.py`
**Estimated Time:** 2 hours

- [ ] **BACKUP**
  - [ ] Create backup: `utilities57_20260109_fix1_2_complete.py`

- [ ] **IMPROVE**
  - [ ] Modify `_set_path()` method
  - [ ] Check if HDF5 file already exists
  - [ ] Test if existing file is accessible/locked
  - [ ] Backup existing files before overwriting
  - [ ] Remove locked/corrupted files with user warning
  - [ ] Add error handling to file creation
  - [ ] Add error handling to group creation

- [ ] **TEST**
  - [ ] Test: Fresh directory (no existing files)
  - [ ] Test: Existing file from previous run (accessible)
  - [ ] Test: Locked file from crashed run
  - [ ] Test: Corrupted HDF5 file
  - [ ] Test: Read-only directory (should fail gracefully)
  - [ ] Verify: Backups created with correct names
  - [ ] Run: `python test_robustness.py --quick`

- [ ] **CORRECT**
  - [ ] Handle edge cases
  - [ ] Improve backup logic
  - [ ] Re-test

- [ ] **VALIDATE**
  - [ ] Can rerun in same directory after errors
  - [ ] Existing files backed up before overwrite
  - [ ] Locked files detected and handled
  - [ ] Commit: "Phase 1.3: Safe file handling"

**Success Criteria:**
- ✅ Can rerun simulations in same directory
- ✅ Existing files backed up automatically
- ✅ Locked files detected and removed with warning
- ✅ Clear errors for permission issues

---

### Fix 1.4: Update Notebook and Documentation

**Priority:** 🟡 HIGH
**Files:** `test2.ipynb`
**Estimated Time:** 1 hour

- [ ] **BACKUP**
  - [ ] Create backup: `test2_20260109_backup.ipynb`

- [ ] **IMPROVE**
  - [ ] Update Cell 3: Add `with` statement
  - [ ] Add error handling (try-except)
  - [ ] Add success/failure messages
  - [ ] Update comments with new usage
  - [ ] Create example cell showing error handling
  - [ ] Add cell for checking HDF5 file accessibility

- [ ] **TEST**
  - [ ] Run notebook end-to-end
  - [ ] Test with invalid inputs
  - [ ] Test with keyboard interrupt
  - [ ] Verify HDF5 file closes properly

- [ ] **VALIDATE**
  - [ ] Notebook runs successfully
  - [ ] Examples demonstrate new patterns
  - [ ] Documentation is clear
  - [ ] Commit: "Phase 1.4: Update notebook for context manager usage"

**Success Criteria:**
- ✅ Notebook uses context manager pattern
- ✅ Proper error handling demonstrated
- ✅ Clear examples for users

---

### Phase 1 Complete Validation

- [ ] **COMPREHENSIVE TESTING**
  - [ ] Run: `python test_robustness.py --quick`
  - [ ] Run: `python test_robustness.py --full --turns 100 --particles 1000`
  - [ ] Success rate: ≥95%
  - [ ] HDF5 files properly closed: 100%

- [ ] **FINAL BACKUP**
  - [ ] Create: `utilities57_phase1_complete.py`
  - [ ] Tag in git: `v57-phase1-complete`
  - [ ] Update: `IMPLEMENTATION_NOTES.md` with lessons learned

- [ ] **DOCUMENTATION**
  - [ ] Update main README with Phase 1 completion
  - [ ] Document any known issues
  - [ ] Update user guide

**Phase 1 Deliverables:**
- ✅ Context manager implemented
- ✅ Input validation implemented
- ✅ Safe file handling implemented
- ✅ Notebook updated
- ✅ No more HDF5 locking issues
- ✅ Test success rate ≥95%

---

## Phase 2: Exception Handling (Target: 2-3 Days)

**Goal:** Add robust error handling to all major methods

**Status:** ⏳ Not Started (Start after Phase 1 complete)

### Fix 2.1: Add Exception Handling to `_set_line_param()`

**Priority:** 🟡 HIGH
**Files:** `utilities57.py`
**Estimated Time:** 3-4 hours

- [ ] **BACKUP**
  - [ ] Create backup: `utilities57_phase1_complete.py` (if not already done)
  - [ ] Start from: `utilities57.py` (with Phase 1 complete)

- [ ] **IMPROVE**
  - [ ] Wrap lattice loading in try-except
  - [ ] Wrap particle creation in try-except
  - [ ] Wrap element slicing in try-except
  - [ ] Wrap tracker building in try-except
  - [ ] Wrap detuning calculation in try-except
  - [ ] Wrap radiation config in try-except
  - [ ] Wrap twiss calculation in try-except
  - [ ] Add informative error messages for each step
  - [ ] Add logging of successful steps

- [ ] **TEST**
  - [ ] Test: Invalid optics file path
  - [ ] Test: Corrupted optics file
  - [ ] Test: Invalid gamma value
  - [ ] Test: Detuning calculation failure
  - [ ] Test: Twiss calculation failure
  - [ ] Run: `python test_robustness.py --quick`

- [ ] **CORRECT**
  - [ ] Fix error handling logic
  - [ ] Improve error messages
  - [ ] Re-test

- [ ] **VALIDATE**
  - [ ] Errors caught with clear messages
  - [ ] Partial initialization doesn't leave resources
  - [ ] Commit: "Phase 2.1: Exception handling for _set_line_param"

**Success Criteria:**
- ✅ All errors caught and reported clearly
- ✅ No resource leaks on errors
- ✅ User knows exactly what went wrong and where

---

### Fix 2.2: Add Exception Handling to File-Loading Methods

**Priority:** 🟡 HIGH
**Files:** `utilities57.py`
**Estimated Time:** 2-3 hours

- [ ] **BACKUP**
  - [ ] Create backup: `utilities57_20260109_fix2_1_complete.py`

- [ ] **IMPROVE**
  - [ ] `_set_ramp()`: Wrap pickle file loading
  - [ ] `_set_ramp()`: Validate ramp data structure
  - [ ] `_set_wake()`: Wrap wake file loading
  - [ ] `_set_wake()`: Ensure temp file cleanup (already done if Fix 1.1 works)
  - [ ] `_set_params()`: Wrap JSON loading
  - [ ] Add file existence checks before loading
  - [ ] Add format validation after loading

- [ ] **TEST**
  - [ ] Test: Missing ramp file
  - [ ] Test: Corrupted ramp pickle file
  - [ ] Test: Invalid ramp data structure
  - [ ] Test: Missing wake file
  - [ ] Test: Invalid wake file format
  - [ ] Test: Missing beam parameter file
  - [ ] Run: `python test_robustness.py --errors`

- [ ] **CORRECT**
  - [ ] Fix file handling
  - [ ] Improve validation
  - [ ] Re-test

- [ ] **VALIDATE**
  - [ ] Missing files detected before loading
  - [ ] Corrupted files detected with clear errors
  - [ ] Commit: "Phase 2.2: Exception handling for file loading"

**Success Criteria:**
- ✅ File errors caught before processing
- ✅ Clear error messages indicating which file and why
- ✅ No partial data from corrupted files

---

### Fix 2.3: Add Exception Handling to `_track()`

**Priority:** 🟡 HIGH
**Files:** `utilities57.py`
**Estimated Time:** 3-4 hours

- [ ] **BACKUP**
  - [ ] Create backup: `utilities57_20260109_fix2_2_complete.py`

- [ ] **IMPROVE**
  - [ ] Wrap particle filtering in try-except
  - [ ] Wrap monitor creation in try-except
  - [ ] Wrap tracking loop in try-except
  - [ ] Add progress indicators
  - [ ] Add particle loss detection
  - [ ] Add NaN/Inf detection in coordinates
  - [ ] Wrap statistics computation in try-except
  - [ ] Add MPI error detection and broadcasting

- [ ] **TEST**
  - [ ] Test: Tracking with particle losses
  - [ ] Test: Tracking that produces NaN
  - [ ] Test: Keyboard interrupt during tracking
  - [ ] Test: Statistics computation error
  - [ ] Test: MPI rank failure (if using MPI)
  - [ ] Run: `python test_robustness.py --quick`

- [ ] **CORRECT**
  - [ ] Handle particle losses gracefully
  - [ ] Detect and report NaN early
  - [ ] Re-test

- [ ] **VALIDATE**
  - [ ] Tracking errors reported clearly
  - [ ] Partial results saved on error
  - [ ] MPI errors don't hang other ranks
  - [ ] Commit: "Phase 2.3: Exception handling for tracking"

**Success Criteria:**
- ✅ Tracking errors don't corrupt HDF5 file
- ✅ Partial results available after errors
- ✅ Can resume from checkpoint (if implemented)

---

### Fix 2.4: Add Exception Handling to Remaining Methods

**Priority:** 🟢 MEDIUM
**Files:** `utilities57.py`
**Estimated Time:** 2-3 hours

- [ ] **BACKUP**
  - [ ] Create backup: `utilities57_20260109_fix2_3_complete.py`

- [ ] **IMPROVE**
  - [ ] `_set_bunch()`: Wrap bunch generation
  - [ ] `_set_wake()`: Wrap wake configuration
  - [ ] `_set_transverse_damper()`: Wrap damper setup
  - [ ] `_set_radiation()`: Wrap radiation config
  - [ ] `_set_ibs()`: Wrap IBS setup
  - [ ] `_set_map()`: Wrap map creation
  - [ ] Add specific error messages for each

- [ ] **TEST**
  - [ ] Test each method with invalid inputs
  - [ ] Test with incompatible parameter combinations
  - [ ] Run: `python test_robustness.py --full --turns 100`

- [ ] **CORRECT**
  - [ ] Fix any remaining issues
  - [ ] Re-test

- [ ] **VALIDATE**
  - [ ] All methods have error handling
  - [ ] Error messages are consistent
  - [ ] Commit: "Phase 2.4: Complete exception handling coverage"

**Success Criteria:**
- ✅ 100% of major methods have error handling
- ✅ Consistent error message format
- ✅ Full test suite passes

---

### Phase 2 Complete Validation

- [ ] **COMPREHENSIVE TESTING**
  - [ ] Run: `python test_robustness.py --full --turns 100 --particles 1000`
  - [ ] Run: `python test_robustness.py --errors`
  - [ ] Success rate: ≥98%
  - [ ] All errors have clear messages

- [ ] **FINAL BACKUP**
  - [ ] Create: `utilities57_phase2_complete.py`
  - [ ] Tag in git: `v57-phase2-complete`
  - [ ] Update: `IMPLEMENTATION_NOTES.md`

- [ ] **DOCUMENTATION**
  - [ ] Update README with Phase 2 completion
  - [ ] Document error handling patterns
  - [ ] Create troubleshooting guide

**Phase 2 Deliverables:**
- ✅ All major methods have exception handling
- ✅ Clear, actionable error messages
- ✅ No silent failures
- ✅ Test success rate ≥98%

---

## Phase 3: Advanced Features (Target: 1 Week)

**Goal:** Add production-ready features for long-running HPC simulations

**Status:** ⏳ Not Started (Start after Phase 2 complete)

### Fix 3.1: Implement Checkpointing

**Priority:** 🟢 MEDIUM
**Files:** `utilities57.py`
**Estimated Time:** 1 day

- [ ] **BACKUP**
  - [ ] Start from: `utilities57_phase2_complete.py`

- [ ] **IMPROVE**
  - [ ] Add `_save_checkpoint()` method
  - [ ] Add `_load_checkpoint()` method
  - [ ] Add checkpoint_every parameter
  - [ ] Save particle state periodically
  - [ ] Save monitor data incrementally
  - [ ] Allow resuming from checkpoint

- [ ] **TEST**
  - [ ] Test: Save checkpoint during tracking
  - [ ] Test: Resume from checkpoint
  - [ ] Test: Checkpoint after error
  - [ ] Test: Multiple checkpoints
  - [ ] Verify: Resumed simulation continues correctly

- [ ] **VALIDATE**
  - [ ] Can resume long runs after failure
  - [ ] Checkpoint overhead <5%
  - [ ] Commit: "Phase 3.1: Checkpointing implementation"

---

### Fix 3.2: Add Progress Monitoring and Logging

**Priority:** 🟢 MEDIUM
**Files:** `utilities57.py`
**Estimated Time:** 1 day

- [ ] **BACKUP**
  - [ ] Create backup: `utilities57_20260109_fix3_1_complete.py`

- [ ] **IMPROVE**
  - [ ] Set up Python logging module
  - [ ] Add progress bars for long operations
  - [ ] Log all parameter values at start
  - [ ] Log memory usage per step
  - [ ] Log timing per step
  - [ ] Add separate log file per MPI rank
  - [ ] Add log level control (DEBUG, INFO, WARNING, ERROR)

- [ ] **TEST**
  - [ ] Verify logs created
  - [ ] Verify log contains all key information
  - [ ] Verify progress bars work
  - [ ] Test log rotation for long runs

- [ ] **VALIDATE**
  - [ ] Logs helpful for debugging
  - [ ] Progress indication accurate
  - [ ] Commit: "Phase 3.2: Progress monitoring and logging"

---

### Fix 3.3: Improve MPI Error Handling

**Priority:** 🟢 MEDIUM
**Files:** `utilities57.py`
**Estimated Time:** 1-2 days

- [ ] **BACKUP**
  - [ ] Create backup: `utilities57_20260109_fix3_2_complete.py`

- [ ] **IMPROVE**
  - [ ] Add timeout to MPI barriers
  - [ ] Broadcast errors across ranks
  - [ ] Add rank-specific error logging
  - [ ] Implement graceful shutdown on rank failure
  - [ ] Add health check pings between ranks

- [ ] **TEST**
  - [ ] Test: Intentional failure on rank 0
  - [ ] Test: Intentional failure on rank N
  - [ ] Test: Network interruption simulation
  - [ ] Test: Barrier timeout
  - [ ] Verify: No hanging ranks

- [ ] **VALIDATE**
  - [ ] Rank failures don't hang simulation
  - [ ] Clear indication which rank failed
  - [ ] Commit: "Phase 3.3: Robust MPI error handling"

---

### Fix 3.4: Memory Profiling and Optimization

**Priority:** 🟢 LOW
**Files:** `utilities57.py`
**Estimated Time:** 1-2 days

- [ ] **BACKUP**
  - [ ] Create backup: `utilities57_20260109_fix3_3_complete.py`

- [ ] **IMPROVE**
  - [ ] Add memory profiling decorators
  - [ ] Implement chunked monitor data processing
  - [ ] Add memory-efficient statistics computation
  - [ ] Add garbage collection hints
  - [ ] Optimize tune calculation memory usage

- [ ] **TEST**
  - [ ] Test: Large particle count (10^6)
  - [ ] Test: Long run (10000+ turns)
  - [ ] Monitor: Peak memory usage
  - [ ] Verify: Memory doesn't grow unbounded

- [ ] **VALIDATE**
  - [ ] Can run larger simulations
  - [ ] Memory usage predictable
  - [ ] Commit: "Phase 3.4: Memory optimization"

---

### Phase 3 Complete Validation

- [ ] **COMPREHENSIVE TESTING**
  - [ ] Run: Full parameter sweep with large parameters
  - [ ] Run: Long duration test (1000+ turns)
  - [ ] Run: MPI test with 4+ ranks
  - [ ] Test: Checkpoint and resume
  - [ ] Success rate: ≥99%

- [ ] **FINAL BACKUP**
  - [ ] Create: `utilities57_phase3_complete.py`
  - [ ] Copy to: `utilities57_final.py`
  - [ ] Tag in git: `v57-phase3-complete`
  - [ ] Update: `IMPLEMENTATION_NOTES.md`

- [ ] **DOCUMENTATION**
  - [ ] Complete user guide
  - [ ] Create admin/developer guide
  - [ ] Document all new features
  - [ ] Create FAQ

**Phase 3 Deliverables:**
- ✅ Checkpointing working
- ✅ Comprehensive logging
- ✅ Robust MPI handling
- ✅ Memory optimized
- ✅ Production-ready code

---

## Testing Strategy

### Fast Test Configuration (For Quick Iteration)

```python
FAST_TEST_CONFIG = {
    'n_macroparticles': 100,        # Small particle count
    'n_turns': 10,                   # Short run
    'detuning': False,               # Skip slow operations
    'ibs': False,                    # Skip slow operations
    'wake': False,                   # Skip slow operations
    'space_charge': False,           # Skip slow operations
    'ramp': False,                   # Skip slow operations
}
```

**Expected duration:** ~30 seconds per test

### Medium Test Configuration (For Validation)

```python
MEDIUM_TEST_CONFIG = {
    'n_macroparticles': 1000,
    'n_turns': 100,
    'detuning': True,
    'ibs': True,
    'wake': True,
    'space_charge': True,
    'ramp': True,
}
```

**Expected duration:** ~5-10 minutes per test

### Full Test Configuration (For Final Validation)

```python
FULL_TEST_CONFIG = {
    'n_macroparticles': 10000,
    'n_turns': 2443,
    'detuning': True,
    'ibs': True,
    'wake': True,
    'space_charge': True,
    'ramp': True,
}
```

**Expected duration:** ~30-60 minutes per test

---

## Progress Tracking

### Phase 1 Progress

| Fix | Status | Started | Completed | Issues | Notes |
|-----|--------|---------|-----------|--------|-------|
| 1.1 Context Manager | ⏳ | - | - | - | - |
| 1.2 Input Validation | ⏳ | - | - | - | - |
| 1.3 Safe File Handling | ⏳ | - | - | - | - |
| 1.4 Update Notebook | ⏳ | - | - | - | - |

### Phase 2 Progress

| Fix | Status | Started | Completed | Issues | Notes |
|-----|--------|---------|-----------|--------|-------|
| 2.1 _set_line_param | ⏳ | - | - | - | - |
| 2.2 File Loading | ⏳ | - | - | - | - |
| 2.3 _track | ⏳ | - | - | - | - |
| 2.4 Remaining Methods | ⏳ | - | - | - | - |

### Phase 3 Progress

| Fix | Status | Started | Completed | Issues | Notes |
|-----|--------|---------|-----------|--------|-------|
| 3.1 Checkpointing | ⏳ | - | - | - | - |
| 3.2 Logging | ⏳ | - | - | - | - |
| 3.3 MPI Handling | ⏳ | - | - | - | - |
| 3.4 Memory Optimization | ⏳ | - | - | - | - |

---

## Backup Management

### Backup Directory Structure

```
_classes/
├── utilities57.py                          # Current working version
└── backups/
    ├── utilities57_20260109_phase1_start.py
    ├── utilities57_20260109_fix1_1_complete.py
    ├── utilities57_20260109_fix1_2_complete.py
    ├── utilities57_20260109_fix1_3_complete.py
    ├── utilities57_phase1_complete.py      # Milestone
    ├── utilities57_20260109_fix2_1_complete.py
    ├── utilities57_20260109_fix2_2_complete.py
    ├── utilities57_20260109_fix2_3_complete.py
    ├── utilities57_phase2_complete.py      # Milestone
    ├── utilities57_20260109_fix3_1_complete.py
    ├── utilities57_20260109_fix3_2_complete.py
    ├── utilities57_20260109_fix3_3_complete.py
    └── utilities57_phase3_complete.py      # Milestone
```

### Backup Commands

```bash
# Create backup directory
mkdir -p _classes/backups

# Create timestamped backup
cp _classes/utilities57.py _classes/backups/utilities57_$(date +%Y%m%d_%H%M)_backup.py

# Verify backup
diff _classes/utilities57.py _classes/backups/utilities57_YYYYMMDD_HHMM_backup.py

# List all backups
ls -lh _classes/backups/

# Restore from backup if needed
cp _classes/backups/utilities57_YYYYMMDD_HHMM_backup.py _classes/utilities57.py
```

---

## Risk Management

### Rollback Plan

If a fix causes major issues:

1. **Immediate Rollback**
   ```bash
   cp _classes/backups/utilities57_LAST_GOOD_backup.py _classes/utilities57.py
   ```

2. **Document Issue**
   - Add to `IMPLEMENTATION_NOTES.md`
   - Describe what went wrong
   - Note what needs different approach

3. **Re-plan**
   - Revise implementation approach
   - Create new backup
   - Restart fix with new approach

### Known Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Context manager breaks existing code | Medium | High | Thorough testing, maintain backward compatibility if needed |
| Input validation too strict | Low | Medium | Start permissive, tighten gradually |
| MPI handling complex | Medium | Medium | Test with single rank first |
| Performance degradation | Low | Medium | Profile before/after each change |

---

## Success Metrics

### Phase 1 Success Metrics

- ✅ HDF5 file locking issues: 0 occurrences
- ✅ Test success rate: ≥95%
- ✅ HDF5 files properly closed: 100%
- ✅ Can rerun in same directory: Yes
- ✅ Input validation catches invalid inputs: 100%

### Phase 2 Success Metrics

- ✅ Test success rate: ≥98%
- ✅ All errors have clear messages: Yes
- ✅ No silent failures: 0 occurrences
- ✅ Error message quality: User can fix issue without code inspection

### Phase 3 Success Metrics

- ✅ Test success rate: ≥99%
- ✅ Can run 10000+ turn simulations: Yes
- ✅ Checkpoint/resume works: Yes
- ✅ MPI doesn't hang on errors: Yes
- ✅ Memory usage predictable: Yes

---

## Daily Progress Log

### Format

```
## YYYY-MM-DD

### What I Did
- [ ] Task 1
- [x] Task 2 (completed)

### Issues Encountered
- Issue description
- How I solved it / Need help with

### Next Steps
- What to do next
- Blockers if any

### Time Spent
- X hours
```

---

## Notes

### General Implementation Notes

- Always create backup before making changes
- Run fast tests after each change
- Document any unexpected behavior
- Keep changes small and focused
- Test both success and failure cases
- Update this plan as you learn

### Resources

- Assessment: [ROBUSTNESS_ASSESSMENT.md](ROBUSTNESS_ASSESSMENT.md)
- Fixes: [ROBUSTNESS_FIXES.md](ROBUSTNESS_FIXES.md)
- Test Script: [test_robustness.py](test_robustness.py)
- User Guide: [README_ROBUSTNESS.md](README_ROBUSTNESS.md)

---

## Start Here

**Ready to begin?**

1. ✅ Review this plan
2. ⏭️ Create backup directory: `mkdir -p _classes/backups`
3. ⏭️ Start with **Fix 1.1: Add Context Manager Infrastructure**
4. ⏭️ Follow the BACKUP → IMPROVE → TEST → CORRECT cycle
5. ⏭️ Update progress table as you go
6. ⏭️ Document everything in daily log

**Let's build robust, production-ready code!** 🚀
