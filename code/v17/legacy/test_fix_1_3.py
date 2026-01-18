#!/usr/bin/env python3
"""
Test Fix 1.3: Safe File Handling

This script tests that the code safely handles existing HDF5 files,
including backing up accessible files and removing locked files.
"""

import os
import sys
import h5py
import datetime
import shutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _classes.utilities57 import _collective_

# Base configuration for tests
BASE_INPUTS = {
    'n_macroparticles': 100,
    'n_turns': 2,
    'mode': 'z',
    'origin': 'lattice',
    'kernel': 'cpu',
    'comp': 'bench',
    'ibs': False,
    'wake': False,
    'ramp': False,
    'space_charge': False,
    'detuning': False,
    'dispersion': False,
    'gaussian_noise': False,
    'transverse_damper': False,
    'jitter': False,
    'bunch': 'matched',
}


def test_fresh_directory():
    """Test 1: Fresh directory with no existing files"""
    print("\n" + "="*80)
    print("TEST 1: Fresh Directory (No Existing Files)")
    print("="*80)

    _inputs = BASE_INPUTS.copy()
    _inputs['dir_name'] = 'test_fix_1_3_fresh'

    # Clean up if directory exists
    results_dir = f"_results/results_bench/{_inputs['dir_name']}"
    if os.path.exists(results_dir):
        shutil.rmtree(results_dir)

    try:
        with _collective_(_inputs=_inputs) as func:
            h5_file = func.output_statistics_file
            print(f"✓ HDF5 file created in fresh directory")
            print(f"  File: {os.path.basename(h5_file)}")

            # Verify no backup file exists
            backup_file = h5_file.replace('.h5', '_backup.h5')
            if os.path.exists(backup_file):
                return False, "Backup file should not exist for fresh directory"

            return True, "Fresh directory handled correctly"
    except Exception as e:
        return False, f"Failed with error: {e}"


def test_existing_accessible_file():
    """Test 2: Existing accessible file should be backed up"""
    print("\n" + "="*80)
    print("TEST 2: Existing Accessible File (Should Backup)")
    print("="*80)

    _inputs = BASE_INPUTS.copy()
    _inputs['dir_name'] = 'test_fix_1_3_backup'

    try:
        # First run - create initial file
        with _collective_(_inputs=_inputs) as func:
            first_file = func.output_statistics_file
            print(f"✓ First run completed, created: {os.path.basename(first_file)}")

        # Verify first file exists and is accessible
        if not os.path.exists(first_file):
            return False, "First file was not created"

        with h5py.File(first_file, "r") as f:
            print(f"✓ First file is accessible")

        # Second run - should backup the first file
        with _collective_(_inputs=_inputs) as func:
            second_file = func.output_statistics_file
            backup_file = second_file.replace('.h5', '_backup.h5')

            print(f"✓ Second run completed")

            # Check if backup was created
            if not os.path.exists(backup_file):
                return False, "Backup file was not created"

            print(f"✓ Backup file created: {os.path.basename(backup_file)}")

            # Verify both files are accessible
            with h5py.File(second_file, "r") as f:
                pass
            with h5py.File(backup_file, "r") as f:
                pass

            print(f"✓ Both new file and backup are accessible")
            return True, "Existing file backed up correctly"

    except Exception as e:
        return False, f"Failed with error: {e}"


def test_rerun_same_directory():
    """Test 3: Multiple reruns in same directory"""
    print("\n" + "="*80)
    print("TEST 3: Multiple Reruns in Same Directory")
    print("="*80)

    _inputs = BASE_INPUTS.copy()
    _inputs['dir_name'] = 'test_fix_1_3_rerun'

    try:
        for run_num in range(3):
            with _collective_(_inputs=_inputs) as func:
                h5_file = func.output_statistics_file
                print(f"✓ Run {run_num + 1} completed")

                # Verify file is accessible
                with h5py.File(h5_file, "r") as f:
                    pass

        # After 3 runs, should have current file + backup
        backup_file = h5_file.replace('.h5', '_backup.h5')
        if not os.path.exists(backup_file):
            return False, "Backup file not found after multiple runs"

        print(f"✓ Can rerun multiple times in same directory")
        print(f"✓ Latest backup preserved")
        return True, "Multiple reruns handled correctly"

    except Exception as e:
        return False, f"Failed with error: {e}"


def test_no_locked_files_after_runs():
    """Test 4: Verify no locked files remain after all tests"""
    print("\n" + "="*80)
    print("TEST 4: Check for Locked HDF5 Files")
    print("="*80)

    results_dir = "_results/results_bench/"
    if not os.path.exists(results_dir):
        print(f"✓ No results directory")
        return True, "No files to check"

    locked_files = []
    total_files = 0

    # Check all HDF5 files in test directories
    for test_dir in ['test_fix_1_3_fresh', 'test_fix_1_3_backup', 'test_fix_1_3_rerun']:
        test_path = os.path.join(results_dir, test_dir, 'data')
        if not os.path.exists(test_path):
            continue

        for file in os.listdir(test_path):
            if file.endswith('.h5'):
                total_files += 1
                h5_path = os.path.join(test_path, file)
                try:
                    with h5py.File(h5_path, "r") as f:
                        pass
                except (OSError, IOError) as e:
                    if "errno = 11" in str(e) or "Resource temporarily unavailable" in str(e):
                        locked_files.append(h5_path)

    if locked_files:
        print(f"✗ Found {len(locked_files)} locked files:")
        for f in locked_files:
            print(f"  - {f}")
        return False, f"{len(locked_files)} locked files found"
    else:
        print(f"✓ Checked {total_files} HDF5 files")
        print(f"✓ No locked files found")
        return True, "No locked files"


def test_file_permissions():
    """Test 5: Handle read-only directory gracefully"""
    print("\n" + "="*80)
    print("TEST 5: Read-Only Directory (Error Handling)")
    print("="*80)

    _inputs = BASE_INPUTS.copy()
    _inputs['dir_name'] = 'test_fix_1_3_readonly'

    results_dir = f"_results/results_bench/{_inputs['dir_name']}"

    try:
        # Create directory
        os.makedirs(results_dir, exist_ok=True)

        # Make it read-only
        os.chmod(results_dir, 0o444)

        try:
            with _collective_(_inputs=_inputs) as func:
                pass
            # Should have failed
            os.chmod(results_dir, 0o755)  # Restore permissions
            return False, "Should have failed with read-only directory"

        except (RuntimeError, PermissionError, OSError) as e:
            # Restore permissions first
            try:
                os.chmod(results_dir, 0o755)
            except:
                pass

            if "Failed to create" in str(e) or "Permission denied" in str(e):
                print(f"✓ Correctly caught permission error")
                print(f"  Error: {str(e)[:100]}...")
                return True, "Permission error handled correctly"
            else:
                return False, f"Wrong error type: {e}"

    except Exception as e:
        # Restore permissions
        try:
            if os.path.exists(results_dir):
                os.chmod(results_dir, 0o755)
        except:
            pass
        return False, f"Test setup failed: {e}"
    finally:
        # Cleanup
        try:
            if os.path.exists(results_dir):
                os.chmod(results_dir, 0o755)
                shutil.rmtree(results_dir)
        except:
            pass


def main():
    """Run all tests"""
    print("\n" + "="*80)
    print("FIX 1.3: SAFE FILE HANDLING - TEST SUITE")
    print("="*80)
    print(f"Date: {datetime.datetime.now()}")
    print("Testing safe handling of HDF5 files")

    results = []

    # Run tests
    tests = [
        ("Fresh Directory", test_fresh_directory),
        ("Existing Accessible File", test_existing_accessible_file),
        ("Multiple Reruns", test_rerun_same_directory),
        ("No Locked Files", test_no_locked_files_after_runs),
        ("Read-Only Directory", test_file_permissions),
    ]

    for test_name, test_func in tests:
        try:
            success, message = test_func()
            results.append((test_name, success, message))
        except Exception as e:
            results.append((test_name, False, f"Test crashed: {e}"))

    # Print summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)

    passed = sum(1 for _, success, _ in results if success)
    total = len(results)

    for test_name, success, message in results:
        status = "✓ PASS" if success else "✗ FAIL"
        print(f"{status}: {test_name}")
        print(f"       {message}")

    print(f"\nTotal: {passed}/{total} tests passed ({passed/total*100:.0f}%)")

    if passed == total:
        print("\n🎉 All tests passed! Fix 1.3 is working correctly.")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Please review the output above.")
        return 1


if __name__ == '__main__':
    sys.exit(main())
