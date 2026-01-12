#!/usr/bin/env python3
"""
Test Fix 1.1: Context Manager Infrastructure

This script tests that the context manager properly closes HDF5 files
even when errors occur.
"""

import os
import sys
import h5py
import datetime

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _classes.utilities57 import _collective_

def test_normal_execution():
    """Test 1: Normal execution - should work and close file"""
    print("\n" + "="*80)
    print("TEST 1: Normal Execution (Fast Test)")
    print("="*80)

    _inputs = {
        'n_macroparticles': 100,
        'n_turns': 2,
        'mode': 'z',
        'origin': 'lattice',
        'kernel': 'cpu',
        'comp': 'bench',
        'dir_name': 'test_fix_1_1_normal',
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

    h5_file = None
    try:
        with _collective_(_inputs=_inputs) as func:
            h5_file = func.output_statistics_file
            print(f"\n✓ Initialization successful")
            print(f"✓ HDF5 file created: {h5_file}")

            # Track
            func.track()
            print(f"✓ Tracking completed")

        print(f"\n✓ Context manager exited normally")

        # Check if file was closed
        if os.path.exists(h5_file):
            try:
                with h5py.File(h5_file, "r") as f:
                    groups = list(f.keys())
                print(f"✓ HDF5 file is accessible and properly closed")
                print(f"✓ Groups in file: {groups}")
                return True, "Normal execution passed"
            except Exception as e:
                return False, f"HDF5 file not properly closed: {e}"
        else:
            return False, "HDF5 file was not created"

    except Exception as e:
        return False, f"Test failed with error: {e}"


def test_error_during_initialization():
    """Test 2: Error during initialization - file should still close"""
    print("\n" + "="*80)
    print("TEST 2: Error During Initialization")
    print("="*80)

    _inputs = {
        'n_macroparticles': 100,
        'n_turns': 2,
        'mode': 'z',
        'origin': 'lattice',
        'kernel': 'cpu',
        'comp': 'bench',
        'dir_name': 'test_fix_1_1_init_error',
        'optics_file': '/path/to/nonexistent/file.json',  # This will cause error
        'ibs': False,
        'wake': False,
        'ramp': False,
    }

    h5_file = None
    try:
        with _collective_(_inputs=_inputs) as func:
            h5_file = func.output_statistics_file
            func.track()

        return False, "Should have failed but didn't"

    except Exception as e:
        print(f"✓ Expected error occurred: {type(e).__name__}")
        print(f"  Message: {str(e)[:100]}...")

        # Check if any HDF5 file was created and is properly closed
        if h5_file and os.path.exists(h5_file):
            try:
                with h5py.File(h5_file, "r") as f:
                    pass
                print(f"✓ HDF5 file (if created) is accessible and properly closed")
                return True, "Error handling passed - file properly closed"
            except Exception as h5_error:
                return False, f"HDF5 file not properly closed after error: {h5_error}"
        else:
            # File might not have been created yet, which is also OK
            print(f"✓ No HDF5 file created (error occurred before file creation)")
            return True, "Error handling passed - no file to clean up"


def test_tracking_without_context_manager():
    """Test 3: Tracking without context manager should fail"""
    print("\n" + "="*80)
    print("TEST 3: Tracking Without Context Manager (Should Fail)")
    print("="*80)

    _inputs = {
        'n_macroparticles': 100,
        'n_turns': 2,
        'mode': 'z',
    }

    try:
        func = _collective_(_inputs=_inputs)
        func.track()  # Should fail because not initialized
        return False, "Should have failed but didn't"

    except RuntimeError as e:
        if "not initialized" in str(e):
            print(f"✓ Correctly prevents tracking without initialization")
            print(f"  Error message: {e}")
            return True, "Protection check passed"
        else:
            return False, f"Wrong error: {e}"
    except Exception as e:
        return False, f"Unexpected error: {e}"


def check_no_locked_files():
    """Check if any HDF5 files are locked"""
    print("\n" + "="*80)
    print("TEST 4: Check for Locked HDF5 Files")
    print("="*80)

    results_dir = "_results/results_bench/"
    if not os.path.exists(results_dir):
        print(f"✓ No results directory yet")
        return True, "No files to check"

    locked_files = []
    for root, dirs, files in os.walk(results_dir):
        for file in files:
            if file.endswith('.h5'):
                h5_path = os.path.join(root, file)
                try:
                    with h5py.File(h5_path, "r") as f:
                        pass
                except (OSError, IOError) as e:
                    if "errno = 11" in str(e) or "Resource temporarily unavailable" in str(e):
                        locked_files.append((h5_path, str(e)))

    if locked_files:
        print(f"✗ Found {len(locked_files)} locked HDF5 files:")
        for path, error in locked_files:
            print(f"  - {path}")
        return False, f"{len(locked_files)} locked files found"
    else:
        print(f"✓ No locked HDF5 files found")
        return True, "No locked files"


def main():
    """Run all tests"""
    print("\n" + "="*80)
    print("FIX 1.1: CONTEXT MANAGER INFRASTRUCTURE - TEST SUITE")
    print("="*80)
    print(f"Date: {datetime.datetime.now()}")
    print(f"Test configuration: Fast (100 particles, 2 turns)")

    results = []

    # Run tests
    tests = [
        ("Normal Execution", test_normal_execution),
        ("Error During Initialization", test_error_during_initialization),
        ("Tracking Without Context Manager", test_tracking_without_context_manager),
        ("Check for Locked Files", check_no_locked_files),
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
        print("\n🎉 All tests passed! Fix 1.1 is working correctly.")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Please review the output above.")
        return 1


if __name__ == '__main__':
    sys.exit(main())
