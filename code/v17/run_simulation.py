#!/usr/bin/env python3
import os
import sys
import argparse
import datetime
from mpi4py import MPI  # <--- Added MPI import
from _classes.utilities58 import _collective_

# --- Initialize MPI globally ---
comm = MPI.COMM_WORLD
rank = comm.Get_rank()
size = comm.Get_size()

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='Run FCCee collective effects simulation')
    # ... (Your existing arguments remain exactly the same) ...
    parser.add_argument('--wake', type=int, choices=[0, 1], required=True)
    parser.add_argument('--ibs', type=int, choices=[0, 1], required=True)
    parser.add_argument('--damper', type=int, choices=[0, 1], required=True)
    parser.add_argument('--jitter', type=int, choices=[0, 1], required=True)
    parser.add_argument('--origin', type=str, choices=['lattice', 'map'], required=True)
    parser.add_argument('--ramp', type=int, choices=[0, 1], default=1)
    parser.add_argument('--particles', type=int, default=1000)
    parser.add_argument('--turns', type=int, default=2443)
    parser.add_argument('--mode', type=str, default='z', choices=['z', 'w', 'zh', 'ttbar'])
    parser.add_argument('--kernel', type=str, default='cpu', choices=['cpu', 'gpu', 'omp'])
    parser.add_argument('--comp', type=str, default='bench')
    parser.add_argument('--dir_name', type=str, default=None)
    parser.add_argument('--space_charge', type=int, choices=[0, 1], default=0)
    parser.add_argument('--bunch', type=str, default='matched', choices=['matched', 'unmatched'])
    parser.add_argument('--detuning', type=int, choices=[0, 1], default=1)
    parser.add_argument('--dispersion', type=int, choices=[0, 1], default=1)
    parser.add_argument('--gaussian_noise', type=int, choices=[0, 1], default=1)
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

    if args.dir_name is None:
        dir_name = generate_dir_name(wake, ibs, damper, jitter, args.origin, ramp)
    else:
        dir_name = args.dir_name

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

    # Only Rank 0 should print the config block to avoid 8x repeated text
    if rank == 0:
        print("="*80)
        print("SIMULATION CONFIGURATION")
        print("=" * 80)
        print(f"MPI Ranks:           {size}") # Helpful to see if MPI is actually working
        print(f"Wake field:          {wake}")
        print(f"IBS:                 {ibs}")
        print(f"Origin:              {args.origin}")
        print(f"Particles:           {args.particles} (Total)")
        print(f"Particles per rank:  {args.particles // size}")
        print("=" * 80)
        print()

    try:
        # Note: Your _collective_ class internal __init__ uses its own 
        # internal MPI init, but we passed the configuration via _inputs.
        with _collective_(_inputs=_inputs) as func:
            # We call _track() (with the underscore as defined in our logic)
            # or track() if your context manager routes to _track.
            func._track() 
            output_file = func.output_statistics_file
            
        if rank == 0:
            print("\n" + "=" * 80)
            print("✅ SIMULATION COMPLETED SUCCESSFULLY")
            print(f"Output file: {output_file}")
            print("=" * 80)
        return 0

    except Exception as e:
        # This will catch errors on ANY rank
        print(f"❌ [Rank {rank}] Error: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())