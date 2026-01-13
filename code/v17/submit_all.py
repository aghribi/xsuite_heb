#!/usr/bin/env python3
"""
Generate and submit SLURM jobs for all simulation configurations.

This script creates separate SLURM job scripts for each parameter combination
and optionally submits them to the cluster.

Usage:
    # Generate job scripts and submit
    python submit_all.py --submit

    # Only generate job scripts without submitting
    python submit_all.py

    # Generate and submit with custom parameters
    python submit_all.py --submit --particles 5000 --turns 10000 --walltime 24:00:00
"""

import os
import sys
import argparse
import itertools
import subprocess
from pathlib import Path


# ============================================================================
# Configuration
# ============================================================================

# Parameter combinations to test
PARAMETER_GRID = {
    'wake': [0, 1],
    'ibs': [0, 1],
    'damper': [0, 1],
    'jitter': [0, 1],
    'origin': ['lattice', 'map'],
    'ramp': [1],  # Always use ramp
}

# SLURM configuration (adjust for your cluster)
SLURM_CONFIG = {
    'walltime': '12:00:00',       # Wall time per job
    'cpus': 1,                     # CPUs per job
    'memory': '16GB',              # Memory per job
    'partition': 'standard',       # Partition name (adjust for your cluster)
    'extra_sbatch_options': '',    # Additional SBATCH options (e.g., '#SBATCH --account=myaccount')
}

# Simulation parameters (adjust as needed)
SIMULATION_PARAMS = {
    'particles': 1000,
    'turns': 2443,
    'mode': 'z',
    'kernel': 'cpu',
    'comp': 'bench',
    'extra_python_options': '',
}

# Environment setup (adjust for your cluster)
ENVIRONMENT_SETUP = """
# Load required modules (adjust for your cluster)
# module load python/3.9
# module load anaconda3

# Activate conda environment
ENV_PATH="/pbs/home/a/aghribi/throng_m4cast/environment/env_fccee/fccee_sim"
source $(conda info --base)/etc/profile.d/conda.sh
conda activate "$ENV_PATH"

# Set environment variables
export CFLAGS="-w -Wno-maybe-uninitialized"
export PYTHONUNBUFFERED=1
"""


# ============================================================================
# Functions
# ============================================================================

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='Generate and submit SLURM jobs for FCCee simulations',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate and submit all jobs
  python submit_all.py --submit

  # Generate job scripts only (no submission)
  python submit_all.py

  # Custom simulation parameters
  python submit_all.py --submit --particles 5000 --turns 10000 --walltime 24:00:00

  # Select specific parameter combinations
  python submit_all.py --submit --wake 1 --origin lattice
        """
    )

    # Submission options
    parser.add_argument('--submit', action='store_true',
                        help='Submit jobs to SLURM (default: only generate scripts)')
    parser.add_argument('--dry-run', action='store_true',
                        help='Show what would be done without actually doing it')

    # SLURM options
    parser.add_argument('--walltime', type=str, default=SLURM_CONFIG['walltime'],
                        help=f"Wall time per job (default: {SLURM_CONFIG['walltime']})")
    parser.add_argument('--cpus', type=int, default=SLURM_CONFIG['cpus'],
                        help=f"CPUs per job (default: {SLURM_CONFIG['cpus']})")
    parser.add_argument('--memory', type=str, default=SLURM_CONFIG['memory'],
                        help=f"Memory per job (default: {SLURM_CONFIG['memory']})")
    parser.add_argument('--partition', type=str, default=SLURM_CONFIG['partition'],
                        help=f"SLURM partition (default: {SLURM_CONFIG['partition']})")

    # Simulation options
    parser.add_argument('--particles', type=int, default=SIMULATION_PARAMS['particles'],
                        help=f"Number of macroparticles (default: {SIMULATION_PARAMS['particles']})")
    parser.add_argument('--turns', type=int, default=SIMULATION_PARAMS['turns'],
                        help=f"Number of turns (default: {SIMULATION_PARAMS['turns']})")
    parser.add_argument('--mode', type=str, default=SIMULATION_PARAMS['mode'],
                        choices=['z', 'w', 'zh', 'ttbar'],
                        help=f"Operation mode (default: {SIMULATION_PARAMS['mode']})")
    parser.add_argument('--kernel', type=str, default=SIMULATION_PARAMS['kernel'],
                        choices=['cpu', 'gpu', 'omp'],
                        help=f"Computational kernel (default: {SIMULATION_PARAMS['kernel']})")

    # Parameter filtering
    parser.add_argument('--wake', type=int, nargs='+', choices=[0, 1],
                        help='Only submit jobs with these wake values (default: all)')
    parser.add_argument('--ibs', type=int, nargs='+', choices=[0, 1],
                        help='Only submit jobs with these IBS values (default: all)')
    parser.add_argument('--damper', type=int, nargs='+', choices=[0, 1],
                        help='Only submit jobs with these damper values (default: all)')
    parser.add_argument('--jitter', type=int, nargs='+', choices=[0, 1],
                        help='Only submit jobs with these jitter values (default: all)')
    parser.add_argument('--origin', type=str, nargs='+', choices=['lattice', 'map'],
                        help='Only submit jobs with these origin values (default: all)')

    return parser.parse_args()


def generate_config_name(wake, ibs, damper, jitter, origin, ramp):
    """Generate configuration name."""
    ramp_str = '_ramp' if ramp else ''
    return f"w{wake}_ibs{ibs}_d{damper}_j{jitter}_{origin}{ramp_str}"


def filter_configurations(args):
    """Generate list of configurations based on parameter grid and filters."""
    # Apply filters if specified
    param_grid = PARAMETER_GRID.copy()

    if args.wake is not None:
        param_grid['wake'] = args.wake
    if args.ibs is not None:
        param_grid['ibs'] = args.ibs
    if args.damper is not None:
        param_grid['damper'] = args.damper
    if args.jitter is not None:
        param_grid['jitter'] = args.jitter
    if args.origin is not None:
        param_grid['origin'] = args.origin

    # Generate all combinations
    keys = param_grid.keys()
    values = param_grid.values()
    configurations = []

    for combination in itertools.product(*values):
        config = dict(zip(keys, combination))
        config['config_name'] = generate_config_name(
            config['wake'], config['ibs'], config['damper'],
            config['jitter'], config['origin'], config['ramp']
        )
        configurations.append(config)

    return configurations


def generate_slurm_script(config, args, output_dir):
    """Generate SLURM script for a single configuration."""
    # Read template
    template_path = Path(__file__).parent / 'slurm_template.sh'
    with open(template_path, 'r') as f:
        template = f.read()

    # Replace placeholders
    script = template.format(
        CONFIG_NAME=config['config_name'],
        WAKE=config['wake'],
        IBS=config['ibs'],
        DAMPER=config['damper'],
        JITTER=config['jitter'],
        ORIGIN=config['origin'],
        RAMP=config['ramp'],
        PARTICLES=args.particles,
        TURNS=args.turns,
        MODE=args.mode,
        KERNEL=args.kernel,
        COMP=SIMULATION_PARAMS['comp'],
        WALLTIME=args.walltime,
        CPUS=args.cpus,
        MEMORY=args.memory,
        PARTITION=args.partition,
        ENV_SETUP=ENVIRONMENT_SETUP.strip(),
        EXTRA_SBATCH_OPTIONS=SLURM_CONFIG['extra_sbatch_options'],
        EXTRA_PYTHON_OPTIONS=SIMULATION_PARAMS['extra_python_options'],
    )

    # Write script
    script_path = output_dir / f"job_{config['config_name']}.sh"
    with open(script_path, 'w') as f:
        f.write(script)

    # Make executable
    os.chmod(script_path, 0o755)

    return script_path


def submit_job(script_path, dry_run=False):
    """Submit a single job to SLURM."""
    if dry_run:
        print(f"  [DRY RUN] Would submit: sbatch {script_path}")
        return None

    try:
        result = subprocess.run(
            ['sbatch', str(script_path)],
            capture_output=True,
            text=True,
            check=True
        )
        # Parse job ID from output (format: "Submitted batch job 12345")
        job_id = result.stdout.strip().split()[-1]
        return job_id
    except subprocess.CalledProcessError as e:
        print(f"  ✗ Failed to submit job: {e.stderr}")
        return None


def main():
    """Main execution function."""
    args = parse_arguments()

    # Create directories
    script_dir = Path('slurm_jobs')
    script_dir.mkdir(exist_ok=True)

    log_dir = Path('logs')
    log_dir.mkdir(exist_ok=True)

    # Generate configurations
    configurations = filter_configurations(args)

    print("=" * 80)
    print("FCCee SLURM Job Generator")
    print("=" * 80)
    print(f"Total configurations: {len(configurations)}")
    print(f"Simulation parameters:")
    print(f"  - Particles: {args.particles}")
    print(f"  - Turns: {args.turns}")
    print(f"  - Mode: {args.mode}")
    print(f"  - Kernel: {args.kernel}")
    print(f"SLURM parameters:")
    print(f"  - Walltime: {args.walltime}")
    print(f"  - CPUs: {args.cpus}")
    print(f"  - Memory: {args.memory}")
    print(f"  - Partition: {args.partition}")
    print(f"Output directories:")
    print(f"  - Job scripts: {script_dir}")
    print(f"  - Logs: {log_dir}")
    print("=" * 80)
    print()

    if args.dry_run:
        print("🔍 DRY RUN MODE - No files will be created or jobs submitted")
        print()

    # Generate and optionally submit jobs
    submitted_jobs = []

    for i, config in enumerate(configurations, 1):
        print(f"[{i}/{len(configurations)}] {config['config_name']}")

        if not args.dry_run:
            # Generate script
            script_path = generate_slurm_script(config, args, script_dir)
            print(f"  ✓ Generated: {script_path}")

            # Submit if requested
            if args.submit:
                job_id = submit_job(script_path, dry_run=args.dry_run)
                if job_id:
                    print(f"  ✓ Submitted: Job ID {job_id}")
                    submitted_jobs.append((config['config_name'], job_id))
                else:
                    print(f"  ✗ Submission failed")
        else:
            print(f"  [DRY RUN] Would generate: slurm_jobs/job_{config['config_name']}.sh")
            if args.submit:
                print(f"  [DRY RUN] Would submit job")

        print()

    # Summary
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"Total configurations: {len(configurations)}")
    if not args.dry_run:
        print(f"Scripts generated: {len(configurations)}")
    if args.submit and not args.dry_run:
        print(f"Jobs submitted: {len(submitted_jobs)}")
        if submitted_jobs:
            print("\nSubmitted job IDs:")
            for name, job_id in submitted_jobs:
                print(f"  {name}: {job_id}")
    print("=" * 80)

    if not args.submit and not args.dry_run:
        print("\n💡 To submit the jobs, run:")
        print(f"   python {sys.argv[0]} --submit")
        print("\n   Or submit individual jobs with:")
        print(f"   sbatch slurm_jobs/job_<config_name>.sh")

    return 0


if __name__ == "__main__":
    sys.exit(main())
