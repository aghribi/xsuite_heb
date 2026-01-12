# Quick Start Guide - Robustness Improvements

**Ready to start improving the code?** This guide gets you going in 5 minutes.

---

## 🎯 Current Status

✅ **Planning Complete**
- Comprehensive assessment of 11 robustness issues
- Detailed implementation plan with checklists
- Test suite ready to use
- Initial backup created

⏭️ **Next Step: Phase 1.1 - Context Manager**

---

## 📋 Your Files

| File | Purpose | When to Use |
|------|---------|-------------|
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) | **Master plan** with detailed checklists | Reference throughout development |
| [IMPLEMENTATION_NOTES.md](IMPLEMENTATION_NOTES.md) | **Daily log** and progress tracking | Update as you work |
| [ROBUSTNESS_ASSESSMENT.md](ROBUSTNESS_ASSESSMENT.md) | Analysis of what's wrong | Understand the issues |
| [ROBUSTNESS_FIXES.md](ROBUSTNESS_FIXES.md) | Code examples for all fixes | Copy/adapt code from here |
| [test_robustness.py](test_robustness.py) | Test script | Run after each change |
| [README_ROBUSTNESS.md](README_ROBUSTNESS.md) | Complete user guide | Reference documentation |

---

## 🚀 Getting Started (5 Minutes)

### Step 1: Understand the Problem (2 min)

The main issue: **HDF5 files don't close when code fails**

```python
# Current code (BROKEN):
func = _collective_(_inputs=_inputs)  # If this fails, file stays open forever

# Next run in same directory:
# OSError: Resource temporarily unavailable ❌
```

Read more: [ROBUSTNESS_ASSESSMENT.md - Critical Issue #1](ROBUSTNESS_ASSESSMENT.md#1-hdf5-file-not-closing-on-errors-️-critical)

### Step 2: Run Initial Tests (2 min)

```bash
cd /Users/aghribi/Documents/work_space/projects_active/FCCee/_development/_collective_effects_fccee/_single_bunch_instabilities/xsuite_heb/code/v17

# Check for any existing locked files
python test_robustness.py --diagnose

# Run quick baseline tests (5 tests, ~5 minutes)
python test_robustness.py --quick
```

This shows you the current state before any fixes.

### Step 3: Review the Plan (1 min)

Open [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) and look at:
- **Phase 1, Fix 1.1** - This is what we'll do first
- The **BACKUP → IMPROVE → TEST → CORRECT** cycle
- The checklist format

---

## 📅 Implementation Workflow

### For Each Fix

```bash
# 1. BACKUP - Create timestamped backup
cp _classes/utilities57.py "_classes/backups/utilities57_$(date +%Y%m%d_%H%M)_phase1_1_start.py"

# 2. IMPROVE - Edit utilities57.py
#    - Follow code examples in ROBUSTNESS_FIXES.md
#    - Make ONE focused change at a time

# 3. TEST - Run fast tests
python test_robustness.py --quick

# 4. CORRECT - Fix any issues found
#    - If major issues: restore from backup
#    - If minor issues: fix and re-test

# 5. VALIDATE - Update checklist
#    - Mark items complete in IMPLEMENTATION_PLAN.md
#    - Add notes in IMPLEMENTATION_NOTES.md

# 6. NEXT - Move to next fix
```

---

## 🔧 Phase 1 Overview

**Goal:** Fix HDF5 locking issue
**Time:** 1-2 days
**Fixes:** 4 fixes (1.1 to 1.4)

### Fix 1.1: Context Manager (Start Here!)

**What it does:** Makes HDF5 file close automatically, even on errors

**Code to add:** See [ROBUSTNESS_FIXES.md - Fix 1](ROBUSTNESS_FIXES.md#fix-1-hdf5-file-cleanup-with-context-manager)

**Key changes:**
1. Add `__enter__()` method
2. Add `__exit__()` method
3. Add `_cleanup()` method
4. Rename `__init__()` logic to `_initialize()`

**Test it:**
```python
# New usage (in test2.ipynb)
with _collective_(_inputs=_inputs) as func:
    func.track()
```

**Expected result:** File closes even if error occurs ✅

---

## 📊 Test Configurations

### Fast Tests (Use During Development)

```python
_inputs_fast = {
    'n_macroparticles': 100,
    'n_turns': 10,
    'mode': 'z',
    'origin': 'lattice',
    'kernel': 'cpu',
    'comp': 'bench',
    'dir_name': 'test_fast',
    'ibs': False,
    'wake': False,
    'ramp': False,
    'space_charge': False,
    'detuning': False,
}
```

**Runtime:** ~30 seconds
**Use for:** Quick validation after each code change

### Medium Tests (Use for Validation)

```python
_inputs_medium = {
    'n_macroparticles': 1000,
    'n_turns': 100,
    'mode': 'z',
    'origin': 'lattice',
    'kernel': 'cpu',
    'comp': 'bench',
    'dir_name': 'test_medium',
    'ibs': True,
    'wake': True,
    'ramp': True,
}
```

**Runtime:** ~5-10 minutes
**Use for:** Validation before moving to next fix

---

## ✅ Success Checklist - Phase 1.1

Working on Fix 1.1? Use this checklist:

- [ ] **BACKUP**
  - [ ] Created backup: `utilities57_YYYYMMDD_HHMM_phase1_1_start.py`
  - [ ] Verified backup: `diff` shows no differences

- [ ] **IMPROVE** - Add Context Manager
  - [ ] Added `__enter__()` method (lines ~265)
  - [ ] Added `__exit__()` method (lines ~275)
  - [ ] Added `_cleanup()` method (lines ~285)
  - [ ] Renamed `__init__()` content to `_initialize()` (lines ~295+)
  - [ ] Simplified `__init__()` to store inputs only (lines ~265-270)
  - [ ] Updated docstring with context manager example

- [ ] **TEST** - Verify It Works
  - [ ] Test 1: Normal execution (should work)
  - [ ] Test 2: With invalid optics file (should fail but close file)
  - [ ] Test 3: Keyboard interrupt (Ctrl+C) (should close file)
  - [ ] Test 4: Run `python test_robustness.py --quick`
  - [ ] Check: No locked HDF5 files after errors

- [ ] **CORRECT**
  - [ ] All tests pass ✅
  - [ ] OR: Fixed issues and re-tested ✅

- [ ] **VALIDATE**
  - [ ] Updated [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) checkboxes
  - [ ] Added entry to [IMPLEMENTATION_NOTES.md](IMPLEMENTATION_NOTES.md)
  - [ ] Created completion backup: `utilities57_YYYYMMDD_fix1_1_complete.py`

- [ ] **READY FOR FIX 1.2** ✅

---

## 🆘 Troubleshooting

### Issue: "Test script fails to import"

```
ModuleNotFoundError: No module named '_classes'
```

**Solution:**
```bash
# Make sure you're in the correct directory
cd /Users/aghribi/Documents/work_space/projects_active/FCCee/_development/_collective_effects_fccee/_single_bunch_instabilities/xsuite_heb/code/v17
python test_robustness.py --quick
```

### Issue: "Tests fail with import error after changes"

**Solution:**
```bash
# Check for syntax errors
python -m py_compile _classes/utilities57.py

# If syntax error found, restore from backup
cp _classes/backups/utilities57_LAST_GOOD.py _classes/utilities57.py
```

### Issue: "Not sure what to do next"

**Solution:**
1. Check [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for current phase
2. Look at unchecked [ ] items in your current fix
3. Refer to [ROBUSTNESS_FIXES.md](ROBUSTNESS_FIXES.md) for code examples
4. Ask for help if stuck!

### Issue: "Tests taking too long"

**Solution:**
```bash
# Use fast configuration
python test_robustness.py --quick  # Just 5 tests

# Or single test
python -c "from test_robustness import RobustnessTest; t = RobustnessTest(10, 100); t.test_single_combination(False, False, False, False, 'lattice')"
```

---

## 📈 Tracking Progress

### Update Daily

In [IMPLEMENTATION_NOTES.md](IMPLEMENTATION_NOTES.md), add entries like:

```markdown
## 2026-01-09 - Phase 1.1 Started

### What I Did
- [x] Created initial backup
- [x] Added __enter__ and __exit__ methods
- [ ] Testing context manager

### Issues Encountered
- None yet

### Next Steps
- Complete testing
- Move to Fix 1.2

### Time Spent
- 2 hours
```

### Check Progress Tables

In [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md), update the progress table:

```markdown
| Fix | Status | Started | Completed |
|-----|--------|---------|-----------|
| 1.1 Context Manager | 🔄 In Progress | 2026-01-09 | - |
```

Legend:
- ⏳ Not Started
- 🔄 In Progress
- ✅ Complete
- ❌ Blocked

---

## 🎯 Phase 1 Goal

**By the end of Phase 1, you should have:**

✅ No more HDF5 locking issues
✅ Input validation preventing invalid parameters
✅ Safe file handling with automatic backups
✅ Updated notebook with new usage pattern
✅ Test success rate ≥95%

**Expected time:** 1-2 days of focused work

---

## 📚 Quick Reference

### Essential Commands

```bash
# Create backup
cp _classes/utilities57.py "_classes/backups/utilities57_$(date +%Y%m%d_%H%M)_backup.py"

# Quick test (5 tests, ~5 min)
python test_robustness.py --quick

# Diagnose HDF5 issues
python test_robustness.py --diagnose

# Test error handling
python test_robustness.py --errors

# Compare with backup
diff _classes/utilities57.py _classes/backups/utilities57_YYYYMMDD_HHMM.py

# Syntax check
python -m py_compile _classes/utilities57.py

# View test results
cat _results/test_reports/robustness_test_*.csv | tail -20
```

### File Locations

```
code/v17/
├── _classes/
│   ├── utilities57.py              ← EDIT THIS
│   └── backups/                    ← BACKUPS HERE
├── IMPLEMENTATION_PLAN.md          ← MASTER CHECKLIST
├── IMPLEMENTATION_NOTES.md         ← YOUR DAILY LOG
├── ROBUSTNESS_FIXES.md             ← CODE EXAMPLES
├── test_robustness.py              ← RUN TESTS
└── test2.ipynb                     ← UPDATE AFTER FIX 1.1
```

---

## 💡 Tips for Success

1. **Take small steps** - Don't implement all fixes at once
2. **Test frequently** - After every significant change
3. **Keep backups** - You can always roll back
4. **Document as you go** - Future you will thank you
5. **Use fast tests** - Don't wait 30 minutes to see if it works
6. **Read the error messages** - They tell you what's wrong
7. **Check the examples** - ROBUSTNESS_FIXES.md has working code
8. **Update checklists** - Satisfying to check things off!

---

## 🚦 Ready to Start?

**Do this now:**

1. ✅ Read this file (you're almost done!)
2. ⏭️ Run baseline tests: `python test_robustness.py --quick`
3. ⏭️ Open [ROBUSTNESS_FIXES.md - Fix 1](ROBUSTNESS_FIXES.md#fix-1-hdf5-file-cleanup-with-context-manager)
4. ⏭️ Open [IMPLEMENTATION_PLAN.md - Fix 1.1](IMPLEMENTATION_PLAN.md#fix-11-add-context-manager-infrastructure)
5. ⏭️ Create backup: `cp _classes/utilities57.py "_classes/backups/utilities57_$(date +%Y%m%d_%H%M)_phase1_1_start.py"`
6. ⏭️ Start coding!

**You've got this!** 🚀

---

## 📞 Need Help?

- **Confused about what to do?** → Read [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)
- **Don't understand the issue?** → Read [ROBUSTNESS_ASSESSMENT.md](ROBUSTNESS_ASSESSMENT.md)
- **Need code examples?** → Read [ROBUSTNESS_FIXES.md](ROBUSTNESS_FIXES.md)
- **Tests not working?** → Run with `--help` flag
- **Made a mistake?** → Restore from backup

Remember: You have backups of everything. You can't break anything permanently! 💪

---

_Happy coding! Let's make this code robust!_ ✨
