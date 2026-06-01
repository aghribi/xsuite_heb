#!/usr/bin/env python3
"""
FCCee Collective Effects Simulation - v20

Entry point with experiment management, checkpointing, and auto-resume.
Focus: TMCI (Transverse Mode Coupling Instability) intensity scans at fixed
injection energy (20 GeV, Z mode). Transverse cross-moments are computed
and saved every turn for FFT-based TMCI modal analysis.

Usage:
    # New simulation (intensity scan point Np = 5e10)
    python run_simulation.py --wake 1 --ibs 1 --intensity 5e10

    # Resume from checkpoint
    python run_simulation.py --resume <exp_id>

    # List experiments
    python run_simulation.py --list
    python run_simulation.py --list --status interrupted
"""

import os
import sys
import argparse
import datetime
from mpi4py import MPI

# Initialize MPI
comm = MPI.COMM_WORLD
rank = comm.Get_rank()
size = comm.Get_size()

# Import after MPI init
from _classes.experiment_manager import ExperimentManager, list_experiments
from _classes.utilities61 import _collective_


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='FCCee TMCI intensity scan simulation (v20)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # TMCI scan point at 5e10 particles
  python run_simulation.py --wake 1 --ibs 1 --intensity 5e10

  # TMCI scan, 1M macroparticles, map tracking
  python run_simulation.py --wake 1 --ibs 1 --intensity 1e11 --particles 1000000 --origin map

  # Resume interrupted simulation
  python run_simulation.py --resume w1_i1_d0_n5_map_z_20260101_120000

  # List all experiments
  python run_simulation.py --list
"""
    )

    # Experiment management
    parser.add_argument('--resume', type=str, default=None,
                        help='Resume from experiment ID')
    parser.add_argument('--list', action='store_true',
                        help='List experiments and exit')
    parser.add_argument('--status', type=str, default=None,
                        choices=['running', 'completed', 'failed', 'interrupted'],
                        help='Filter experiments by status (use with --list)')

    # Physics parameters
    parser.add_argument('--wake', type=int, choices=[0, 1], default=0)
    parser.add_argument('--ibs', type=int, choices=[0, 1], default=0)
    parser.add_argument('--damper', type=int, choices=[0, 1], default=0)

    # v20: physical bunch intensity (overrides Np from Booster_parameter_table.json)
    parser.add_argument('--intensity', type=float, default=None,
                        help='Physical bunch population Np [particles] (e.g. 5e10). '
                             'Overrides the default from Booster_parameter_table.json.')

    # v20: moments computation
    parser.add_argument('--moments', type=int, choices=[0, 1], default=1,
                        help='Compute transverse cross-moments for TMCI analysis (default: 1)')
    parser.add_argument('--max_mom_order', type=int, default=10,
                        help='Maximum order of transverse moments (default: 10)')

    # Tracking
    parser.add_argument('--origin', type=str, choices=['lattice', 'map'], default='map')
    parser.add_argument('--particles', type=int, default=1000000)
    parser.add_argument('--turns', type=int, default=60000)
    parser.add_argument('--mode', type=str, default='z', choices=['z', 'w', 'zh', 'ttbar'])
    parser.add_argument('--kernel', type=str, default='omp', choices=['cpu', 'gpu', 'omp'])
    parser.add_argument('--comp', type=str, default='ccin2p3')

    # Advanced options
    parser.add_argument('--dir_name', type=str, default=None)
    parser.add_argument('--space_charge', type=int, choices=[0, 1], default=0)
    parser.add_argument('--bunch', type=str, default='matched', choices=['matched', 'unmatched'])
    parser.add_argument('--detuning', type=int, choices=[0, 1], default=1)
    parser.add_argument('--dispersion', type=int, choices=[0, 1], default=1)
    parser.add_argument('--gaussian_noise', type=int, choices=[0, 1], default=1)

    # Checkpointing
    parser.add_argument('--checkpoint-interval', type=int, default=7200,
                        help='Checkpoint interval in seconds (default: 7200 = 2h)')
    parser.add_argument('--no-checkpoint', action='store_true',
                        help='Disable checkpointing')

    # Wall time for graceful timeout (passed from SLURM)
    parser.add_argument('--wall-time', type=int, default=None,
                        help='Job wall time in seconds (for graceful timeout)')
    parser.add_argument('--timeout-margin', type=int, default=1800,
                        help='Seconds before job end to start graceful shutdown (default: 1800 = 30min)')

    return parser.parse_args()


def handle_list_command(args):
    """Handle --list command."""
    if rank != 0:
        return

    experiments = list_experiments(status=args.status)

    if not experiments:
        print("No experiments found.")
        return

    print(f"\n{'='*80}")
    print(f"{'Experiment ID':<50} {'Status':<12} {'Progress':<15} {'Created':<20}")
    print(f"{'='*80}")

    for exp in experiments:
        created = exp.get('created_at', '')[:19] if exp.get('created_at') else ''
        print(f"{exp['exp_id']:<50} {exp['status']:<12} {exp['progress']:<15} {created:<20}")

    print(f"{'='*80}")
    print(f"Total: {len(experiments)} experiments\n")


def build_config(args) -> dict:
    """Build configuration dictionary from arguments."""
    return {
        'n_macroparticles': args.particles,
        'n_turns': args.turns,
        'mode': args.mode,
        'ibs': bool(args.ibs),
        'wake': bool(args.wake),
        'transverse_damper': bool(args.damper),
        'detuning': bool(args.detuning),
        'dispersion': bool(args.dispersion),
        'gaussian_noise': bool(args.gaussian_noise),
        'origin': args.origin,
        'kernel': args.kernel,
        'comp': args.comp,
        'dir_name': args.dir_name,
        'bunch': args.bunch,
        'space_charge': bool(args.space_charge),
        'ramp': False,
        'jitter': False,
        'jitter_amplitude': 0.0,
        # v20: moments and intensity
        'compute_moments': bool(args.moments),
        'max_mom_order': args.max_mom_order,
        'Np_override': args.intensity,
    }


def main():
    """Main execution function."""
    args = parse_arguments()

    # Handle --list command
    if args.list:
        handle_list_command(args)
        return 0

    # Initialize experiment manager
    if args.resume:
        # Resume mode
        exp_manager = ExperimentManager(
            exp_id=args.resume,
            comp=args.comp,
            checkpoint_interval=args.checkpoint_interval,
            rank=rank,
            size=size,
            job_wall_time=args.wall_time,
            timeout_margin=args.timeout_margin
        )
        config = exp_manager.config
    else:
        # New experiment mode
        config = build_config(args)
        exp_manager = ExperimentManager(
            config=config,
            comp=args.comp,
            checkpoint_interval=args.checkpoint_interval,
            rank=rank,
            size=size,
            job_wall_time=args.wall_time,
            timeout_margin=args.timeout_margin
        )

    # Get experiment paths
    paths = exp_manager.get_paths()

    # Update config with experiment-specific dir_name
    config['dir_name'] = exp_manager.exp_id

    # Write experiment ID for bash auto-resubmit and tracking.
    # New location: _experiments/exp_id_{job_id} (permanent record).
    # Legacy location: .current_exp_id_{job_id} in cwd (for backward compat
    # with submit scripts already queued in SLURM).
    if rank == 0:
        job_id = os.environ.get('SLURM_JOB_ID', 'local')
        experiments_dir = os.path.join(os.getcwd(), '_experiments')
        os.makedirs(experiments_dir, exist_ok=True)
        with open(os.path.join(experiments_dir, f'exp_id_{job_id}'), 'w') as f:
            f.write(exp_manager.exp_id)
        with open(os.path.join(os.getcwd(), f'.current_exp_id_{job_id}'), 'w') as f:
            f.write(exp_manager.exp_id)

    # Print configuration (rank 0 only)
    if rank == 0:
        np_val = config.get('Np_override')
        np_str = f"{np_val:.3e}" if np_val is not None else "default (from param table)"
        print("="*80)
        print("SIMULATION CONFIGURATION (v20 — TMCI scan)")
        print("="*80)
        print(f"Experiment ID:       {exp_manager.exp_id}")
        print(f"MPI Ranks:           {size}")
        print(f"Resume mode:         {exp_manager.is_resumed}")
        print(f"Wake field:          {config.get('wake')}")
        print(f"IBS:                 {config.get('ibs')}")
        print(f"Intensity (Np):      {np_str}")
        print(f"Compute moments:     {config.get('compute_moments')} (order 0..{config.get('max_mom_order')})")
        print(f"Origin:              {config.get('origin')}")
        print(f"Macroparticles:      {config.get('n_macroparticles')}")
        print(f"Turns:               {config.get('n_turns')} (fixed injection energy, no ramp)")
        print(f"Checkpoint interval: {args.checkpoint_interval}s")
        if args.wall_time:
            print(f"Wall time:           {args.wall_time}s ({args.wall_time/3600:.1f}h)")
            actual_margin = exp_manager._timeout_margin
            print(f"Timeout margin:      {actual_margin}s ({actual_margin/60:.0f}min)")
        print(f"Output:              {paths['output_statistics_file']}")
        print("="*80)
        print()

    # Mark experiment as running
    exp_manager.mark_running()

    # Prepare inputs for _collective_
    _inputs = {
        'n_macroparticles': config['n_macroparticles'],
        'n_turns': config['n_turns'],
        'mode': config['mode'],
        'jitter': False,
        'jitter_amplitude': 0.0,
        'ibs': config['ibs'],
        'wake': config['wake'],
        'transverse_damper': config['transverse_damper'],
        'detuning': config['detuning'],
        'dispersion': config['dispersion'],
        'gaussian_noise': config['gaussian_noise'],
        'origin': config['origin'],
        'kernel': config['kernel'],
        'comp': config['comp'],
        'dir_name': exp_manager.exp_id,
        'bunch': config['bunch'],
        'space_charge': config['space_charge'],
        'ramp': False,
        'compute_moments': config['compute_moments'],
        'max_mom_order': config['max_mom_order'],
        'Np_override': config.get('Np_override'),
        'comments': f'Experiment: {exp_manager.exp_id}',
        'is_resumed': exp_manager.is_resumed,
    }

    try:
        with _collective_(_inputs=_inputs, rank=rank, size=size) as sim:
            # Check for checkpoint to resume from
            start_turn = 0
            if exp_manager.is_resumed and exp_manager.has_checkpoint():
                checkpoint = exp_manager.load_checkpoint()
                if checkpoint:
                    start_turn = checkpoint['current_turn']
                    # Restore particles
                    sim.particles = sim.particles.__class__.from_dict(
                        checkpoint['particles_dict'],
                        _context=sim.context
                    )
                    if rank == 0:
                        print(f"Restored particles from checkpoint at turn {start_turn}")

            # Run tracking with checkpointing
            sim._track(
                exp_manager=exp_manager,
                start_turn=start_turn,
                enable_checkpoint=not args.no_checkpoint
            )

            output_file = sim.output_statistics_file

        # Mark completion based on status
        if exp_manager.timeout_received():
            exp_manager.mark_interrupted(exp_manager.metadata.get('completed_turns', 0))
            interrupted = True
        else:
            exp_manager.mark_completed(config['n_turns'])
            interrupted = False

        # Print summary for email
        exp_manager.print_summary()

        if rank == 0:
            print("\n" + "="*80)
            if interrupted:
                print("SIMULATION INTERRUPTED (timeout)")
                print(f"Resume with: --resume {exp_manager.exp_id}")
            else:
                print("SIMULATION COMPLETED SUCCESSFULLY")
            print(f"Output file: {output_file}")
            print("="*80)

        # Return different exit codes for auto-resubmit detection
        return 2 if interrupted else 0

    except Exception as e:
        exp_manager.mark_failed(str(e))
        if rank == 0:
            print(f"ERROR [Rank {rank}]: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
