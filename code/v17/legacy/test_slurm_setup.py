#!/usr/bin/env python3
"""
Test the SLURM setup by running a quick local simulation.

This script verifies that:
1. run_simulation.py works correctly
2. Input parameters are properly validated
3. Output files are created
4. HDF5 files are properly closed

Usage:
    python test_slurm_setup.py
"""

import os
import sys
import subprocess
import time
from pathlib import Path


def run_test(test_name, cmd, should_succeed=True):
    """Run a test command and report results."""
    print(f"\n{'='*80}")
    print(f"TEST: {test_name}")
    print(f"{'='*80}")
    print(f"Command: {' '.join(cmd)}")
    print()

    start_time = time.time()
    result = subprocess.run(cmd, capture_output=True, text=True)
    elapsed = time.time() - start_time

    print(result.stdout)
    if result.stderr:
        print("STDERR:")
        print(result.stderr)

    success = (result.returncode == 0) == should_succeed

    print()
    print(f"Exit code: {result.returncode}")
    print(f"Elapsed time: {elapsed:.2f}s")
    print(f"Result: {'✅ PASS' if success else '❌ FAIL'}")
    print(f"{'='*80}")

    return success


def main():
    """Run all tests."""
    print("="*80)
    print("SLURM SETUP TEST SUITE")
    print("="*80)
    print()
    print("This script will test the SLURM simulation setup with quick tests.")
    print()

    # Create logs directory
    Path('logs').mkdir(exist_ok=True)

    all_passed = True

    # Test 1: Help message
    all_passed &= run_test(
        "Help Message",
        ["python", "run_simulation.py", "--help"],
        should_succeed=True
    )

    # Test 2: Invalid input (negative particles)
    all_passed &= run_test(
        "Input Validation (negative particles)",
        [
            "python", "run_simulation.py",
            "--wake", "0",
            "--ibs", "0",
            "--damper", "0",
            "--jitter", "0",
            "--origin", "lattice",
            "--particles", "-100",
            "--turns", "10"
        ],
        should_succeed=False
    )

    # Test 3: Valid quick simulation (minimal parameters)
    all_passed &= run_test(
        "Quick Simulation (50 particles, 2 turns)",
        [
            "python", "run_simulation.py",
            "--wake", "0",
            "--ibs", "0",
            "--damper", "0",
            "--jitter", "0",
            "--origin", "lattice",
            "--ramp", "0",
            "--particles", "50",
            "--turns", "2",
            "--dir_name", "test_slurm_setup"
        ],
        should_succeed=True
    )

    # Test 4: Check output file exists
    output_dir = Path("/sps/m4cast/FCCee/_results/results_ccin2p3/test_slurm_setup")
    output_file = output_dir / "output_0.h5"

    print(f"\n{'='*80}")
    print("TEST: Output File Check")
    print(f"{'='*80}")
    print(f"Looking for: {output_file}")

    if output_file.exists():
        file_size = output_file.stat().st_size
        print(f"✅ PASS - File exists ({file_size} bytes)")
    else:
        print(f"❌ FAIL - File not found")
        all_passed = False

    print(f"{'='*80}")

    # Test 5: Check HDF5 file is not locked
    print(f"\n{'='*80}")
    print("TEST: HDF5 File Not Locked")
    print(f"{'='*80}")

    try:
        import h5py
        with h5py.File(output_file, 'r') as f:
            keys = list(f.keys())
            print(f"✅ PASS - File opened successfully")
            print(f"Groups found: {keys}")
    except Exception as e:
        print(f"❌ FAIL - Could not open file: {e}")
        all_passed = False

    print(f"{'='*80}")

    # Test 6: submit_all.py dry run
    all_passed &= run_test(
        "submit_all.py Dry Run (first 4 configs)",
        [
            "python", "submit_all.py",
            "--dry-run",
            "--submit",
            "--wake", "0",
            "--ibs", "0"
        ],
        should_succeed=True
    )

    # Final summary
    print()
    print("="*80)
    print("FINAL SUMMARY")
    print("="*80)

    if all_passed:
        print("✅ ALL TESTS PASSED")
        print()
        print("Your SLURM setup is ready!")
        print()
        print("Next steps:")
        print("1. Review SLURM_GUIDE.md for detailed instructions")
        print("2. Edit submit_all.py to configure for your cluster")
        print("3. Run: python submit_all.py --dry-run --submit")
        print("4. If dry run looks good: python submit_all.py --submit")
    else:
        print("❌ SOME TESTS FAILED")
        print()
        print("Please check the error messages above and:")
        print("1. Ensure all dependencies are installed")
        print("2. Verify the conda environment is activated")
        print("3. Check file permissions")

    print("="*80)

    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
