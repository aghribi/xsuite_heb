#!/usr/bin/env python3
"""
Robustness Testing Script for _collective_ class

This script tests various parameter combinations and diagnoses issues
with the current implementation before applying fixes.

Usage:
    python test_robustness.py --quick    # Run quick tests (10 turns, 100 particles)
    python test_robustness.py --full     # Run full parameter sweep
    python test_robustness.py --diagnose # Diagnose HDF5 file issues
"""

import os
import sys
import time
import argparse
import traceback
import datetime
from pathlib import Path
import pandas as pd
import h5py

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _classes.utilities57 import _collective_


class RobustnessTest:
    """Test harness for robustness testing"""

    def __init__(self, n_turns=10, n_macroparticles=100, verbose=True):
        self.n_turns = n_turns
        self.n_macroparticles = n_macroparticles
        self.verbose = verbose
        self.results = []

    def check_open_h5_files(self):
        """Check for open HDF5 files in the results directory"""
        results_dir = Path("_results/results_bench/")
        open_files = []

        if results_dir.exists():
            for h5_file in results_dir.rglob("*.h5"):
                try:
                    # Try to open in read mode - will fail if locked
                    with h5py.File(h5_file, "r") as f:
                        pass
                except (OSError, IOError) as e:
                    open_files.append((h5_file, str(e)))

        return open_files

    def test_single_combination(self, wake, ibs, damper, jitter,
                                 origin='lattice', ramp=False,
                                 space_charge=False):
        """
        Test a single parameter combination

        Returns:
            dict: Test results
        """
        test_id = f"w{int(wake)}_ibs{int(ibs)}_d{int(damper)}_j{int(jitter)}_{origin}"
        if ramp:
            test_id += "_ramp"

        test_result = {
            'test_id': test_id,
            'wake': wake,
            'ibs': ibs,
            'damper': damper,
            'jitter': jitter,
            'origin': origin,
            'ramp': ramp,
            'space_charge': space_charge,
            'success': False,
            'duration': 0,
            'error_type': None,
            'error_message': None,
            'h5_file': None,
            'h5_file_exists': False,
            'h5_file_size': 0,
            'h5_accessible': False,
        }

        _inputs = {
            'n_macroparticles': self.n_macroparticles,
            'n_turns': self.n_turns,
            'mode': 'z',
            'jitter': jitter,
            'ibs': ibs,
            'wake': wake,
            'transverse_damper': damper,
            'detuning': True,
            'dispersion': True,
            'gaussian_noise': True,
            'origin': origin,
            'kernel': 'cpu',
            'comp': 'bench',
            'dir_name': f"test_robust_{test_id}",
            'comments': f'Robustness test: {test_id}',
            'bunch': 'matched',
            'space_charge': space_charge,
            'ramp': ramp,
        }

        if self.verbose:
            print(f"\n{'='*80}")
            print(f"Testing: {test_id}")
            print(f"{'='*80}")

        start_time = time.time()
        output_file = None

        try:
            # Use context manager (Phase 1 requirement)
            with _collective_(_inputs=_inputs) as func:
                func.track()  # Explicit tracking call

                # Save references before exiting context
                output_file = func.output_statistics_file
                test_result['h5_file'] = output_file

            # Check file after context manager exits (file is now closed)
            test_result['success'] = True

            # Check if file exists and is accessible
            if os.path.exists(output_file):
                test_result['h5_file_exists'] = True
                test_result['h5_file_size'] = os.path.getsize(output_file)

                try:
                    with h5py.File(output_file, "r") as f:
                        test_result['h5_accessible'] = True
                        # Check groups
                        groups = list(f.keys())
                        test_result['h5_groups'] = groups
                except Exception as h5_error:
                    test_result['h5_accessible'] = False
                    test_result['h5_error'] = str(h5_error)

            if self.verbose:
                print(f"✓ Test PASSED: {test_id}")

        except KeyboardInterrupt:
            test_result['error_type'] = 'KeyboardInterrupt'
            test_result['error_message'] = 'User interrupted'
            raise

        except (ValueError, RuntimeError) as e:
            # Expected errors from Phase 1 validation or Phase 2 exception handling
            test_result['error_type'] = type(e).__name__
            test_result['error_message'] = str(e)
            test_result['traceback'] = traceback.format_exc()

            if self.verbose:
                print(f"✗ Test FAILED: {test_id}")
                print(f"  Error: {type(e).__name__}: {e}")

            # Extract output_file from error if available
            if 'output_0.h5' in str(e) or 'output_' in str(e):
                # Try to guess the output file location
                potential_file = f"_results/results_bench/test_robust_{test_id}/data/output_0.h5"
                if os.path.exists(potential_file):
                    output_file = potential_file
                    test_result['h5_file'] = output_file

        finally:
            test_result['duration'] = time.time() - start_time

            # Check if HDF5 file was properly closed (use saved output_file reference)
            if output_file and os.path.exists(output_file):
                test_result['h5_file'] = output_file
                try:
                    # If we can open it, it was closed properly by context manager
                    with h5py.File(output_file, "r") as f:
                        test_result['h5_closed_properly'] = True
                except (OSError, IOError):
                    test_result['h5_closed_properly'] = False
                    if self.verbose:
                        print(f"  ⚠ Warning: HDF5 file not properly closed!")

        self.results.append(test_result)
        return test_result

    def run_quick_tests(self):
        """Run a subset of tests for quick diagnosis"""
        print("\n" + "="*80)
        print("QUICK ROBUSTNESS TESTS")
        print("="*80)
        print(f"Configuration: {self.n_macroparticles} particles, {self.n_turns} turns")
        print()

        # Test basic combinations
        test_cases = [
            # (wake, ibs, damper, jitter, origin)
            (False, False, False, False, 'lattice'),  # Simplest case
            (False, True, False, False, 'lattice'),   # With IBS
            (True, False, False, False, 'lattice'),   # With wake
            (False, False, False, False, 'map'),      # Map origin
            (True, True, False, False, 'lattice'),    # Wake + IBS
        ]

        for wake, ibs, damper, jitter, origin in test_cases:
            self.test_single_combination(wake, ibs, damper, jitter, origin)

        self.print_summary()

    def run_full_sweep(self):
        """Run comprehensive parameter sweep"""
        print("\n" + "="*80)
        print("FULL PARAMETER SWEEP")
        print("="*80)
        print(f"Configuration: {self.n_macroparticles} particles, {self.n_turns} turns")
        print(f"Total combinations: 2×2×2×2×2 = 32")
        print()

        count = 0
        for wake in [False, True]:
            for ibs in [False, True]:
                for damper in [False, True]:
                    for jitter in [False, True]:
                        for origin in ['lattice', 'map']:
                            count += 1
                            print(f"\nTest {count}/32")
                            self.test_single_combination(
                                wake, ibs, damper, jitter, origin,
                                ramp=False  # Disable ramp for speed
                            )

        self.print_summary()

    def run_error_scenarios(self):
        """Test error handling scenarios"""
        print("\n" + "="*80)
        print("ERROR SCENARIO TESTS")
        print("="*80)
        print()

        # Test 1: Invalid inputs
        print("\n--- Test 1: Invalid n_turns ---")
        try:
            _inputs = {
                'n_macroparticles': 100,
                'n_turns': -10,  # Invalid
                'mode': 'z',
                'comp': 'bench',
                'dir_name': 'test_error_invalid_turns',
            }
            func = _collective_(_inputs=_inputs)
            print("✗ Should have failed with invalid n_turns")
        except Exception as e:
            print(f"✓ Correctly failed: {type(e).__name__}: {e}")

        # Test 2: Missing file
        print("\n--- Test 2: Missing optics file ---")
        try:
            _inputs = {
                'n_macroparticles': 100,
                'n_turns': 10,
                'mode': 'z',
                'comp': 'bench',
                'dir_name': 'test_error_missing_file',
                'optics_file': 'nonexistent.json',
            }
            func = _collective_(_inputs=_inputs)
            print("✗ Should have failed with missing file")
        except Exception as e:
            print(f"✓ Correctly failed: {type(e).__name__}: {e}")

        # Test 3: Check file cleanup after errors
        print("\n--- Test 3: File cleanup after error ---")
        open_files_before = self.check_open_h5_files()
        print(f"Open/locked H5 files before: {len(open_files_before)}")

        try:
            _inputs = {
                'n_macroparticles': 100,
                'n_turns': 10,
                'mode': 'z',
                'comp': 'bench',
                'dir_name': 'test_error_cleanup',
                'optics_file': 'nonexistent.json',
            }
            func = _collective_(_inputs=_inputs)
        except Exception:
            pass

        open_files_after = self.check_open_h5_files()
        print(f"Open/locked H5 files after: {len(open_files_after)}")

        if len(open_files_after) > len(open_files_before):
            print("✗ ISSUE: Files not properly closed after error!")
            for f, err in open_files_after:
                print(f"  - {f}: {err}")
        else:
            print("✓ Files properly closed after error")

    def diagnose_h5_issues(self):
        """Diagnose HDF5 file issues in results directory"""
        print("\n" + "="*80)
        print("HDF5 FILE DIAGNOSTICS")
        print("="*80)
        print()

        results_dir = Path("_results/results_bench/")

        if not results_dir.exists():
            print(f"Results directory does not exist: {results_dir}")
            return

        # Find all HDF5 files
        h5_files = list(results_dir.rglob("*.h5"))
        print(f"Found {len(h5_files)} HDF5 files")
        print()

        issues = []

        for h5_file in h5_files:
            print(f"\nChecking: {h5_file.name}")
            print(f"  Path: {h5_file}")
            print(f"  Size: {h5_file.stat().st_size / 1024:.2f} KB")

            # Check if accessible
            try:
                with h5py.File(h5_file, "r") as f:
                    groups = list(f.keys())
                    print(f"  Status: ✓ Accessible")
                    print(f"  Groups: {groups}")

                    # Check if groups have data
                    for group in groups:
                        items = len(list(f[group].keys()))
                        print(f"    {group}: {items} items")

            except OSError as e:
                if "errno = 11" in str(e) or "Resource temporarily unavailable" in str(e):
                    print(f"  Status: ✗ LOCKED (file not properly closed)")
                    issues.append(('locked', h5_file, str(e)))
                else:
                    print(f"  Status: ✗ ERROR - {e}")
                    issues.append(('error', h5_file, str(e)))

            except Exception as e:
                print(f"  Status: ✗ CORRUPTED - {e}")
                issues.append(('corrupted', h5_file, str(e)))

        # Summary
        print("\n" + "="*80)
        print("DIAGNOSTIC SUMMARY")
        print("="*80)
        print(f"Total files: {len(h5_files)}")
        print(f"Issues found: {len(issues)}")

        if issues:
            print("\nISSUES:")
            for issue_type, path, error in issues:
                print(f"  [{issue_type.upper()}] {path.name}")
                print(f"    {error}")

            print("\nRECOMMENDED ACTIONS:")
            print("1. Close any running Python processes that may have these files open")
            print("2. Delete or backup the locked/corrupted files:")
            for issue_type, path, _ in issues:
                print(f"   rm \"{path}\"")
        else:
            print("✓ All HDF5 files are accessible and properly closed")

    def print_summary(self):
        """Print test summary"""
        if not self.results:
            print("\nNo test results to summarize")
            return

        df = pd.DataFrame(self.results)

        print("\n" + "="*80)
        print("TEST SUMMARY")
        print("="*80)
        print(f"Total tests: {len(self.results)}")
        print(f"Passed: {df['success'].sum()}")
        print(f"Failed: {(~df['success']).sum()}")
        print(f"Success rate: {df['success'].mean()*100:.1f}%")
        print(f"Total duration: {df['duration'].sum():.1f}s")
        print(f"Average duration: {df['duration'].mean():.1f}s")

        # HDF5 file statistics
        if 'h5_file_exists' in df.columns:
            h5_created = df['h5_file_exists'].sum()
            h5_accessible = df['h5_accessible'].sum() if 'h5_accessible' in df.columns else 0
            h5_closed = df['h5_closed_properly'].sum() if 'h5_closed_properly' in df.columns else 0

            print(f"\nHDF5 File Statistics:")
            print(f"  Files created: {h5_created}/{len(df)}")
            print(f"  Files accessible: {h5_accessible}/{h5_created}")
            print(f"  Files properly closed: {h5_closed}/{h5_created}")

            if h5_created > h5_closed:
                print(f"  ⚠ WARNING: {h5_created - h5_closed} files not properly closed!")

        # Group by error type
        failed = df[~df['success']]
        if len(failed) > 0:
            print(f"\nFAILURE BREAKDOWN:")
            error_counts = failed['error_type'].value_counts()
            for error_type, count in error_counts.items():
                print(f"  {error_type}: {count}")

            print(f"\nFAILED TESTS:")
            for idx, row in failed.iterrows():
                print(f"\n  Test: {row['test_id']}")
                print(f"    Error: {row['error_type']}")
                print(f"    Message: {row['error_message']}")

        # Save detailed report
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        report_dir = Path("_results/test_reports")
        report_dir.mkdir(parents=True, exist_ok=True)
        report_file = report_dir / f"robustness_test_{timestamp}.csv"

        df.to_csv(report_file, index=False)
        print(f"\nDetailed report saved to: {report_file}")

        # Save failed tests with traceback
        if len(failed) > 0:
            failed_file = report_dir / f"robustness_test_{timestamp}_failures.txt"
            with open(failed_file, 'w') as f:
                for idx, row in failed.iterrows():
                    f.write(f"\n{'='*80}\n")
                    f.write(f"Test: {row['test_id']}\n")
                    f.write(f"Error: {row['error_type']}: {row['error_message']}\n")
                    if 'traceback' in row and pd.notna(row['traceback']):
                        f.write(f"\nTraceback:\n{row['traceback']}\n")
            print(f"Failure details saved to: {failed_file}")


def main():
    parser = argparse.ArgumentParser(
        description='Test robustness of _collective_ class',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python test_robustness.py --quick
  python test_robustness.py --full --turns 1000 --particles 1000
  python test_robustness.py --diagnose
  python test_robustness.py --errors
        """
    )

    parser.add_argument('--quick', action='store_true',
                        help='Run quick test suite (5 tests)')
    parser.add_argument('--full', action='store_true',
                        help='Run full parameter sweep (32 tests)')
    parser.add_argument('--errors', action='store_true',
                        help='Test error handling scenarios')
    parser.add_argument('--diagnose', action='store_true',
                        help='Diagnose HDF5 file issues')
    parser.add_argument('--turns', type=int, default=10,
                        help='Number of turns (default: 10)')
    parser.add_argument('--particles', type=int, default=100,
                        help='Number of macroparticles (default: 100)')
    parser.add_argument('--quiet', action='store_true',
                        help='Reduce output verbosity')

    args = parser.parse_args()

    # If no mode specified, run quick tests
    if not any([args.quick, args.full, args.errors, args.diagnose]):
        args.quick = True

    tester = RobustnessTest(
        n_turns=args.turns,
        n_macroparticles=args.particles,
        verbose=not args.quiet
    )

    try:
        if args.diagnose:
            tester.diagnose_h5_issues()

        if args.errors:
            tester.run_error_scenarios()

        if args.quick:
            tester.run_quick_tests()

        if args.full:
            tester.run_full_sweep()

    except KeyboardInterrupt:
        print("\n\n[INTERRUPTED] Test suite interrupted by user")
        if tester.results:
            tester.print_summary()
        sys.exit(1)

    return 0 if all(r['success'] for r in tester.results) else 1


if __name__ == '__main__':
    sys.exit(main())
