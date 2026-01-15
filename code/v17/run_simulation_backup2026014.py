#!/usr/bin/env python3
"""
Run a single simulation configuration with specified parameters.
This script is designed to be called by SLURM with different arguments.

Usage:
    python run_simulation.py --wake 1 --ibs 0 --damper 0 --jitter 1 --origin lattice --ramp 1 \\
                             --particles 1000 --turns 2443 --mode z --kernel cpu
"""

import os
import sys
import argparse
import datetime
from _classes.utilities57 import _collective_


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='Run FCCee collective effects simulation')

    # Physics parameters
    parser.add_argument('--wake', type=int, choices=[0, 1], required=True,
                        help='Enable wake field (0=False, 1=True)')
    parser.add_argument('--ibs', type=int, choices=[0, 1], required=True,
                        help='Enable intrabeam scattering (0=False, 1=True)')
    parser.add_argument('--damper', type=int, choices=[0, 1], required=True,
                        help='Enable transverse damper (0=False, 1=True)')
    parser.add_argument('--jitter', type=int, choices=[0, 1], required=True,
                        help='Enable jitter (0=False, 1=True)')
    parser.add_argument('--origin', type=str, choices=['lattice', 'map'], required=True,
                        help='Tracking mode: lattice or map')
    parser.add_argument('--ramp', type=int, choices=[0, 1], default=1,
                        help='Enable energy ramp (0=False, 1=True)')

    # Simulation parameters
    parser.add_argument('--particles', type=int, default=1000,
                        help='Number of macroparticles (default: 1000)')
    parser.add_argument('--turns', type=int, default=2443,
                        help='Number of turns (default: 2443)')
    parser.add_argument('--mode', type=str, default='z', choices=['z', 'w', 'zh', 'ttbar'],
                        help='Operation mode (default: z)')
    parser.add_argument('--kernel', type=str, default='cpu', choices=['cpu', 'gpu', 'omp'],
                        help='Computational kernel (default: cpu)')
    parser.add_argument('--comp', type=str, default='bench',
                        choices=['bench', 'ccin2p3', 'lxplus', 'criann', 'local'],
                        help='Computing facility (default: bench)')

    # Optional parameters
    parser.add_argument('--dir_name', type=str, default=None,
                        help='Custom directory name for output (default: auto-generated)')
    parser.add_argument('--space_charge', type=int, choices=[0, 1], default=0,
                        help='Enable space charge (0=False, 1=True)')
    parser.add_argument('--bunch', type=str, default='matched', choices=['matched', 'unmatched'],
                        help='Bunch type (default: matched)')
    parser.add_argument('--detuning', type=int, choices=[0, 1], default=1,
                        help='Enable detuning (0=False, 1=True)')
    parser.add_argument('--dispersion', type=int, choices=[0, 1], default=1,
                        help='Enable dispersion (0=False, 1=True)')
    parser.add_argument('--gaussian_noise', type=int, choices=[0, 1], default=1,
                        help='Enable Gaussian noise (0=False, 1=True)')

    return parser.parse_args()


def generate_dir_name(wake, ibs, damper, jitter, origin, ramp):
    """Generate output directory name based on parameters."""
    date = str(datetime.datetime.now())[0:10].replace('-', '')
    ramp_str = '_ramp' if ramp else ''
    return f"{origin}_{date}_w{int(wake)}_ibs{int(ibs)}_d{int(damper)}_j{int(jitter)}{ramp_str}"


def main():
    """Main execution function."""
    args = parse_arguments()

    # Convert integer flags to booleans
    wake = bool(args.wake)
    ibs = bool(args.ibs)
    damper = bool(args.damper)
    jitter = bool(args.jitter)
    ramp = bool(args.ramp)
    space_charge = bool(args.space_charge)
    detuning = bool(args.detuning)
    dispersion = bool(args.dispersion)
    gaussian_noise = bool(args.gaussian_noise)

    # Generate directory name if not provided
    if args.dir_name is None:
        dir_name = generate_dir_name(wake, ibs, damper, jitter, args.origin, ramp)
    else:
        dir_name = args.dir_name

    # Build input dictionary
    _inputs = {
        'n_macroparticles': args.particles,
        'n_turns': args.turns,
        'mode': args.mode,
        'jitter': jitter,
        'ibs': ibs,
        'wake': wake,
        'transverse_damper': damper,
        'detuning': detuning,
        'dispersion': dispersion,
        'gaussian_noise': gaussian_noise,
        'origin': args.origin,
        'kernel': args.kernel,
        'comp': args.comp,
        'dir_name': dir_name,
        'comments': f'Auto-generated: w={int(wake)} ibs={int(ibs)} d={int(damper)} j={int(jitter)} origin={args.origin} ramp={int(ramp)}',
        'bunch': args.bunch,
        'space_charge': space_charge,
        'ramp': ramp,
    }

    # Print configuration
    if rank == 0:
        print("="*80)
        print("=" * 80)
        print("SIMULATION CONFIGURATION")
        print("=" * 80)
        print(f"Wake field:          {wake}")
        print(f"IBS:                 {ibs}")
        print(f"Transverse damper:   {damper}")
        print(f"Jitter:              {jitter}")
        print(f"Origin:              {args.origin}")
        print(f"Ramp:                {ramp}")
        print(f"Particles:           {args.particles}")
        print(f"Turns:               {args.turns}")
        print(f"Mode:                {args.mode}")
        print(f"Kernel:              {args.kernel}")
        print(f"Output directory:    {dir_name}")
        print("=" * 80)
        print()

    # Run simulation with context manager
    try:
        with _collective_(_inputs=_inputs) as func:
            func.track()
            output_file = func.output_statistics_file
        if rank == 0:
            print()
            print("=" * 80)
            print("✅ SIMULATION COMPLETED SUCCESSFULLY")
            print("=" * 80)
            print(f"Output file: {output_file}")
            print("=" * 80)
        return 0

    except ValueError as e:
        print()
        print("=" * 80)
        print("❌ INPUT VALIDATION ERROR")
        print("=" * 80)
        print(f"Error: {e}")
        print("=" * 80)
        return 1

    except RuntimeError as e:
        print()
        print("=" * 80)
        print("❌ SIMULATION RUNTIME ERROR")
        print("=" * 80)
        print(f"Error: {e}")
        print("=" * 80)
        return 2

    except KeyboardInterrupt:
        print()
        print("=" * 80)
        print("⚠️  SIMULATION INTERRUPTED BY USER")
        print("=" * 80)
        return 3

    except Exception as e:
        print()
        print("=" * 80)
        print("❌ UNEXPECTED ERROR")
        print("=" * 80)
        print(f"Error type: {type(e).__name__}")
        print(f"Error: {e}")
        print("=" * 80)
        return 4


if __name__ == "__main__":
    sys.exit(main())
