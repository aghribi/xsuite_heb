#!/usr/bin/env python3
"""
FCCee Collective Effects Simulation - v21

Entry point with experiment management, checkpointing, and auto-resume.
Uses utilities62: v26.1 lattice, full wake, new parameter table, space charge.

Scenarios (--scenario):
  tmci       TMCI intensity scan — map origin, wake+IBS, variable Np, moments
  ramp       Energy ramp 20→45.6 GeV — lattice origin, IBS+SR, ~12k turns
  interplay  IBS+wake+SR+space charge at injection — lattice origin, 60k turns

Usage:
    # TMCI scan at 5e10 particles
    python run_simulation.py --scenario tmci --intensity 5e10

    # Ramp scenario
    python run_simulation.py --scenario ramp --ibs 1

    # Interplay (IBS+wake+SC)
    python run_simulation.py --scenario interplay

    # Resume from checkpoint
    python run_simulation.py --resume <exp_id>

    # List experiments
    python run_simulation.py --list
    python run_simulation.py --list --status interrupted
"""

import os
import sys
import argparse
import secrets

# ── Redirect cffi kernel compilation to logs/ ────────────────────────────────
# xobjects (xsuite) compiles C kernels with cffi, writing .c/.o source files
# into the current working directory.  On NFS, the subsequent os.remove() of
# those files leaves .nfs* stubs in code/.  Patching cffi.FFI.compile to use
# logs/ as tmpdir keeps all build artefacts (.c, .o, .nfs*) out of code/.
_LOGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs')
# PER-PROCESS build dir. Every MPI rank runs this module, so a SHARED tmpdir means
# all ranks compile the same kernel module (same hash → same filenames) into the
# same directory at once and clobber each other's .c/.o/.so mid-build → gcc/ld
# deadlock (the interplay/ramp "hang at Turns 0-100"). A pid-scoped dir isolates
# each rank's build artefacts. Still under logs/ so nothing lands in code/ (NFS).
_BUILD_DIR = os.path.join(_LOGS_DIR, f'_build_{os.getpid()}')
os.makedirs(_BUILD_DIR, exist_ok=True)
import atexit, shutil as _shutil, glob as _glob, time as _time
atexit.register(lambda: _shutil.rmtree(_BUILD_DIR, ignore_errors=True))
# Sweep stale build dirs left by HARD-KILLED jobs (SIGKILL skips the atexit cleanup).
# Anything older than 26h (> max 24h walltime) cannot belong to a live job. Without
# this, leaked _build_* dirs (and the old flat .c/.o dumping) silently filled the
# 100G /pbs/throng quota → every job failed at startup with ENOSPC.
try:
    _now = _time.time()
    for _d in _glob.glob(os.path.join(_LOGS_DIR, '_build_*')):
        try:
            if _now - os.path.getmtime(_d) > 26 * 3600:
                _shutil.rmtree(_d, ignore_errors=True)
        except OSError:
            pass
except Exception:
    pass
import cffi as _cffi
_orig_ffi_compile = _cffi.FFI.compile
def _ffi_compile_to_logs(self, tmpdir='.', target=None, verbose=False, debug=None):
    return _orig_ffi_compile(self, tmpdir=_BUILD_DIR, target=target,
                              verbose=verbose, debug=debug)
_cffi.FFI.compile = _ffi_compile_to_logs
# ─────────────────────────────────────────────────────────────────────────────

from mpi4py import MPI

# Initialize MPI
comm = MPI.COMM_WORLD
rank = comm.Get_rank()
size = comm.Get_size()

# Optional stall diagnostics: FCC_STACKDUMP=1 makes every rank dump all Python
# stacks to stderr every FCC_STACKDUMP_INTERVAL seconds (default 300).
#
# ⚠️ NEVER SET THIS ON PRODUCTION JOBS. dump_traceback_later walks the frame
# objects of RUNNING threads without stopping them; a tick landing during
# numba-JIT (NAFF) or xobjects C-kernel execution intermittently reads freed
# frames → SIGSEGV. On 2026-07-02/03 this killed 8 jobs — every crash at
# exactly k*300s+(4-7)s elapsed, reproduced 3/3 with 5s ticks, 0/7 without.
# Proof: _analysis/segfault_watchdog_proof.ipynb. Short diagnostics runs only.
if os.environ.get('FCC_STACKDUMP'):
    import faulthandler
    faulthandler.enable()
    faulthandler.dump_traceback_later(
        int(os.environ.get('FCC_STACKDUMP_INTERVAL', '300')), repeat=True)

# Import after MPI init
from _classes.experiment_manager import ExperimentManager, list_experiments, code_version, env_version, job_id as current_job_id
from _classes.utilities62 import _collective_, check_monitor_memory


# Scenario-specific physics defaults.
# Any flag left as None on the CLI resolves to the scenario default.
SCENARIO_DEFAULTS = {
    'tmci': {
        'wake': 1, 'ibs': 1, 'damper': 0, 'space_charge': 0, 'ramp': 0,
        'origin': 'map', 'turns': 60000,
        'moments': 1, 'max_mom_order': 10,
        'detuning': 1, 'dispersion': 1,
    },
    'ramp': {
        'wake': 0, 'ibs': 1, 'damper': 1, 'space_charge': 0, 'ramp': 1,
        'origin': 'lattice', 'turns': 12000,
        'moments': 0, 'max_mom_order': 0,
        'detuning': 0, 'dispersion': 1,
    },
    'interplay': {
        'wake': 1, 'ibs': 1, 'damper': 0, 'space_charge': 1, 'ramp': 0,
        'origin': 'lattice', 'turns': 60000,
        'moments': 0, 'max_mom_order': 0,
        'detuning': 0, 'dispersion': 1,
    },
}


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description='FCCee collective effects simulation (v21)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Scenarios set physics defaults; explicit flags always override.

Examples:
  python run_simulation.py --scenario tmci --intensity 5e10
  python run_simulation.py --scenario tmci --intensity 1e11 --particles 1000000
  python run_simulation.py --scenario ramp
  python run_simulation.py --scenario interplay --space_charge 0
  python run_simulation.py --resume w1_i1_d0_n5_map_z_20260101_120000
  python run_simulation.py --list
"""
    )

    # Scenario
    parser.add_argument('--scenario', type=str, default='tmci',
                        choices=['tmci', 'ramp', 'interplay'],
                        help='Physics scenario — sets defaults for physics flags (default: tmci)')

    # Experiment management
    parser.add_argument('--resume', type=str, default=None,
                        help='Resume from experiment ID')
    parser.add_argument('--list', action='store_true',
                        help='List experiments and exit')
    parser.add_argument('--status', type=str, default=None,
                        choices=['running', 'completed', 'failed', 'interrupted'],
                        help='Filter experiments by status (use with --list)')

    # Physics flags — default None means "use scenario default"
    parser.add_argument('--wake', type=int, choices=[0, 1], default=None)
    parser.add_argument('--ibs', type=int, choices=[0, 1], default=None)
    parser.add_argument('--damper', type=int, choices=[0, 1], default=None)
    parser.add_argument('--space_charge', type=int, choices=[0, 1], default=None)
    parser.add_argument('--ramp', type=int, choices=[0, 1], default=None)

    # Jitter (independent of scenario — always explicit)
    parser.add_argument('--jitter_l', type=int, choices=[0, 1], default=0,
                        help='Longitudinal jitter at injection: coherent zeta offset (default: 0)')
    parser.add_argument('--jitter_l_amplitude', type=float, default=1.0,
                        help='Longitudinal jitter amplitude in units of the configured sigma_z (default: 1.0)')
    parser.add_argument('--jitter_t', type=int, choices=[0, 1], default=0,
                        help='Transverse jitter at injection: coherent x/y offset (default: 0)')
    parser.add_argument('--jitter_t_amplitude', type=float, default=1.0,
                        help='Transverse jitter amplitude in units of sigma_x/y (default: 1.0)')
    parser.add_argument('--jitter_d', type=int, choices=[0, 1], default=0,
                        help='Energy error at injection: coherent delta offset (default: 0)')
    parser.add_argument('--jitter_d_amplitude', type=float, default=1.0,
                        help='Energy error in units of the table energy spread sigma_delta (default: 1.0)')

    # Override wake file (default from scenario; use legacy path to test old wake)
    parser.add_argument('--wakefile', type=str, default=None,
                        help='Path to wake file (overrides default). E.g. _inputs/legacy/heb_wake_round_cu_30.0mm.csv')

    parser.add_argument('--ramp_file', type=str, default=None,
                        help='Cycle pickle, required for a ramp run. '
                             'E.g. _inputs/cycle_Z_v261_hold4s.pickle')

    # TMCI: physical bunch intensity override
    parser.add_argument('--intensity', type=float, default=None,
                        help='Physical bunch population Np [particles] (e.g. 5e10). '
                             'Overrides the default from Booster_parameter_table.json.')

    # v22: RF frequency and bunch length overrides (fixed RF voltage)
    parser.add_argument('--rf_freq', type=float, default=None,
                        help='RF frequency [Hz] (e.g. 600e6). Voltage stays at the table value; '
                             'Qs is rescaled ∝ sqrt(f). Pair with --wakefile _inputs/wake_scaled/... '
                             'for the scaled-cavity impedance.')
    parser.add_argument('--sigmaz', type=float, default=None,
                        help='Initial rms bunch length [m] (default: table BUNCH_LENGTH_INJECTION). '
                             'Use the matched value for the chosen --rf_freq to avoid a mismatched start.')
    parser.add_argument('--emit_scale', type=float, default=None,
                        help='Factor on the table injection emittances epsnx, epsny (default: 1).')
    parser.add_argument('--map_cuts', type=str, default=None,
                        help='Map origin: element names, colon-separated, where the map is cut in '
                             'addition to the line start, the kick point and the cavities.')
    parser.add_argument('--optics_file', type=str, default=None,
                        help='Lattice JSON (default: _inputs/heb_ring_z_v261.json).')
    parser.add_argument('--energy_point', type=str, default='injection',
                        choices=['injection', 'extraction'],
                        help='Fixed-energy runs: table values at injection (default) or '
                             'extraction (energy, RF voltage, bunch, Qs, damping; transverse '
                             'emittances at the table equilibrium).')
    parser.add_argument('--taper', type=str, default='table',
                        choices=['table', '0', '1'],
                        help='Lattice magnets scaled to the local energy: '
                             'table TAPER key (default), 0 off, 1 on.')
    parser.add_argument('--param_file', type=str, default=None,
                        help='Parameter table JSON (default: _inputs/Booster_parameter_table.json '
                             'with its xlsx).')

    # Moments computation — default None → scenario default
    parser.add_argument('--chunk_size', type=int, default=100,
                        help='Turns per tracking chunk. Use ~100-128: >=100 so per-chunk NAFF '
                             'tunes are resolvable (when --compute_tunes 1); <=128 to fit the '
                             '~38-field monitor (~288 B/particle-turn -> ~29 GB/node at chunk=100, '
                             '1M particles/4 ranks). chunk>=200 OOMs a 64 GB node.')
    parser.add_argument('--compute_tunes', type=int, choices=[0, 1], default=1,
                        help='1=compute per-particle NAFF tunes each chunk (expensive), 0=skip.')
    parser.add_argument('--moments', type=int, choices=[0, 1], default=None,
                        help='Compute transverse cross-moments for TMCI analysis')
    parser.add_argument('--max_mom_order', type=int, default=None,
                        help='Maximum order of transverse moments')

    # Tracking — default None → scenario default
    parser.add_argument('--origin', type=str, choices=['lattice', 'map'], default=None)
    parser.add_argument('--turns', type=int, default=None)
    parser.add_argument('--detuning', type=int, choices=[0, 1], default=None)
    parser.add_argument('--detuning_cross', type=int, choices=[0, 1], default=1,
                        help='0 = cross terms det_xy, det_yx of the map amplitude detuning set to '
                             'zero, det_xx and det_yy kept (default 1)')
    parser.add_argument('--dispersion', type=int, choices=[0, 1], default=None)
    parser.add_argument('--wake_dz', type=float, default=None,
                        help='wake and damper slice width [m]; default with the wake: the smallest '
                             'bunch length of the wake table over 5.3 (wake_table.default_dz); required '
                             'with the damper alone; the slice count over the window follows '
                             '(KNOWN_ISSUES 42)')
    parser.add_argument('--wake_columns', type=str, default='all',
                        choices=['all', 'longitudinal', 'longitudinal+dipole_x',
                                 'longitudinal+dipole_y'],
                        help='wake table columns: all (default), longitudinal only (reference of the '
                             'wake beta benchmark), or longitudinal with one dipolar plane')
    parser.add_argument('--wake_kicks', type=int, default=1,
                        help='wake kick points per turn, C / n apart from the line start, each with '
                             'the share of the table of its length; map and lattice, every column '
                             '(KNOWN_ISSUES 46)')
    parser.add_argument('--wake_local', type=str, default=None,
                        help='table of the wake components that are local in the machine (RF cavities; '
                             'time grid of --wakefile, rf_scaling.py --rf_only): kicked once at the '
                             'cavities, the rest of the table at the --wake_kicks points')
    parser.add_argument('--wake_window', type=float, default=20.0,
                        help='wake slicing window half-width in sigma_z of the matched bunch (default 20); '
                             'particles outside get no kick, recorded in bunch/f_out_window')
    parser.add_argument('--chromaticity', type=int, choices=[0, 1], default=1,
                        help="Chromaticity: 1=natural (default), 0=Q' matched to zero with the arc sextupoles (Q'' kept), lattice and map")

    # Tracking — these have fixed defaults (not scenario-dispatched)
    parser.add_argument('--particles', type=int, default=1000000)
    parser.add_argument('--mode', type=str, default='z', choices=['z', 'w', 'h', 't', 'toy'])
    parser.add_argument('--kernel', type=str, default='omp', choices=['cpu', 'gpu', 'omp'])
    parser.add_argument('--comp', type=str, default=os.environ.get('XSH_SITE', 'local'),
                        help='site name (sites/<comp>.env); default $XSH_SITE')
    parser.add_argument('--gaussian_noise', type=int, choices=[0, 1], default=1)
    parser.add_argument('--bunch', type=str, default='unmatched',
                        choices=['matched', 'unmatched', 'equilibrium'],
                        help='equilibrium: matched bunch with the line density of the RF and wake '
                             'equilibrium (Haissinski, origin map; KNOWN_ISSUES 44)')
    parser.add_argument('--seed', type=int, default=None,
                        help='random seed of the run (initial bunch, per-particle RNG), 0 to 2**53; default: drawn and recorded')
    parser.add_argument('--dir_name', type=str, default=None)

    # Checkpointing
    parser.add_argument('--checkpoint-interval', type=int, default=7200,
                        help='Checkpoint interval in seconds (default: 7200 = 2h)')
    parser.add_argument('--no-checkpoint', action='store_true',
                        help='Disable checkpointing')

    # Graceful timeout: the job time limit comes from tools/xsh-submit (XSH_TIME_S)
    parser.add_argument('--timeout-margin', type=int, default=300,
                        help='Floor [s] of the margin before the job limit; the margin is twice the '
                             'longest chunk plus write measured in the job (default: 300)')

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
    """Build configuration from scenario defaults, overridden by any explicit CLI flags."""
    sd = SCENARIO_DEFAULTS[args.scenario]

    def resolve(arg_val, key):
        """None = not explicitly set → use scenario default."""
        return sd[key] if arg_val is None else arg_val

    return {
        'scenario': args.scenario,
        'n_macroparticles': args.particles,
        'n_turns': resolve(args.turns, 'turns'),
        'mode': args.mode,
        'ibs': bool(resolve(args.ibs, 'ibs')),
        'wake': bool(resolve(args.wake, 'wake')),
        'transverse_damper': bool(resolve(args.damper, 'damper')),
        'detuning': bool(resolve(args.detuning, 'detuning')),
        'dispersion': bool(resolve(args.dispersion, 'dispersion')),
        'gaussian_noise': bool(args.gaussian_noise),
        'origin': resolve(args.origin, 'origin'),
        'kernel': args.kernel,
        'comp': args.comp,
        'dir_name': args.dir_name,
        'bunch': args.bunch,
        'space_charge': bool(resolve(args.space_charge, 'space_charge')),
        'ramp': bool(resolve(args.ramp, 'ramp')),
        'jitter_l': bool(args.jitter_l),
        'jitter_l_amplitude': args.jitter_l_amplitude,
        'jitter_t': bool(args.jitter_t),
        'jitter_t_amplitude': args.jitter_t_amplitude,
        'jitter_d': bool(args.jitter_d),
        'jitter_d_amplitude': args.jitter_d_amplitude,
        # backward compat
        'compute_moments': bool(resolve(args.moments, 'moments')),
        'max_mom_order': resolve(args.max_mom_order, 'max_mom_order'),
        'compute_tunes': bool(args.compute_tunes),
        'chunk_size': args.chunk_size,
        'Np_override': args.intensity,
        'rf_freq_override': args.rf_freq,
        'sigmaz_override': args.sigmaz,
        'emit_scale': args.emit_scale,
        'map_cuts': args.map_cuts,
        'optics_file': args.optics_file,
        'energy_point': args.energy_point,
        'param_file': args.param_file,
        'taper_override': None if args.taper == 'table' else args.taper == '1',
        'wakefile': args.wakefile,   # None → _set_defaults() uses heb_wake_total.csv
        'ramp_file': args.ramp_file,
        'chromaticity': args.chromaticity,  # 1=natural, 0=Q' matched to zero
        'wake_dz': args.wake_dz,
        'wake_window': args.wake_window,
        'wake_columns': args.wake_columns,
        'detuning_cross': bool(args.detuning_cross),
        'wake_kicks': args.wake_kicks,
        'wake_local': args.wake_local,
        'seed': args.seed if args.seed is not None else secrets.randbits(53),   # 53 bits: exact as float64 in the run index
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
        # Resume mode — reload config from checkpoint metadata
        exp_manager = ExperimentManager(
            exp_id=args.resume,
            comp=args.comp,
            checkpoint_interval=args.checkpoint_interval,
            rank=rank,
            size=size,
            timeout_margin=args.timeout_margin
        )
        config = exp_manager.config
    else:
        # New experiment mode
        config = build_config(args)
        config['seed'] = comm.bcast(config['seed'], root=0)   # every rank draws one: rank 0's is the run seed
        exp_manager = ExperimentManager(
            config=config,
            comp=args.comp,
            checkpoint_interval=args.checkpoint_interval,
            rank=rank,
            size=size,
            timeout_margin=args.timeout_margin
        )

    # Get experiment paths
    paths = exp_manager.get_paths()

    # Update config with experiment-specific dir_name
    config['dir_name'] = exp_manager.exp_id

    # Write experiment ID for bash auto-resubmit and tracking
    if rank == 0:
        job_id = current_job_id()
        experiments_dir = os.path.join(os.getcwd(), '_experiments')
        os.makedirs(experiments_dir, exist_ok=True)
        with open(os.path.join(experiments_dir, f'exp_id_{job_id}'), 'w') as f:
            f.write(exp_manager.exp_id)
        with open(os.path.join(experiments_dir, f'.current_exp_id_{job_id}'), 'w') as f:
            f.write(exp_manager.exp_id)

    # Print configuration (rank 0 only)
    if rank == 0:
        np_val = config.get('Np_override')
        np_str = f"{np_val:.3e}" if np_val is not None else "default (from param table)"
        scenario = config.get('scenario', 'tmci')
        print("="*80)
        print(f"SIMULATION CONFIGURATION (v21 — {scenario.upper()})")
        print("="*80)
        print(f"Scenario:            {scenario}")
        print(f"Experiment ID:       {exp_manager.exp_id}")
        print(f"MPI Ranks:           {size}")
        print(f"Resume mode:         {exp_manager.is_resumed}")
        print(f"Origin:              {config.get('origin')}")
        print(f"Wake field:          {config.get('wake')}")
        print(f"IBS:                 {config.get('ibs')}")
        print(f"Space charge:        {config.get('space_charge')}")
        print(f"Ramp:                {config.get('ramp')}")
        jl = config.get('jitter_l'); jla = config.get('jitter_l_amplitude', 1.0)
        jt = config.get('jitter_t'); jta = config.get('jitter_t_amplitude', 1.0)
        print(f"Long. jitter:        {jl}  (A={jla} σ_z)" if jl else "Long. jitter:        off")
        print(f"Trans. jitter:       {jt}  (A={jta} σ_x/y)" if jt else "Trans. jitter:       off")
        jd = config.get('jitter_d'); jda = config.get('jitter_d_amplitude', 1.0)
        print(f"Energy error:        {jd}  (A={jda} σ_δ)" if jd else "Energy error:        off")
        print(f"Intensity (Np):      {np_str}")
        print(f"Compute moments:     {config.get('compute_moments')} (order 0..{config.get('max_mom_order')})")
        print(f"Macroparticles:      {config.get('n_macroparticles')}")
        print(f"Turns:               {config.get('n_turns')}")
        print(f"Checkpoint interval: {args.checkpoint_interval}s")
        if exp_manager._job_wall_time:
            wt = exp_manager._job_wall_time
            print(f"Wall time:           {wt}s ({wt/3600:.1f}h)")
            print(f"Timeout margin:      {exp_manager._timeout_margin:.0f}s at least, "
                  f"{exp_manager.MARGIN_FACTOR} x (longest chunk + write)")
        print(f"Output:              {paths['output_statistics_file']}")
        print("="*80)
        print()

    # Prepare inputs for _collective_
    _inputs = {
        'n_macroparticles': config['n_macroparticles'],
        'n_turns': config['n_turns'],
        'mode': config['mode'],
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
        'ramp': config['ramp'],
        'jitter_l': config.get('jitter_l', False),
        'jitter_l_amplitude': config.get('jitter_l_amplitude', 1.0),
        'jitter_t': config.get('jitter_t', False),
        'jitter_t_amplitude': config.get('jitter_t_amplitude', 1.0),
        'jitter_d': config.get('jitter_d', False),
        'jitter_d_amplitude': config.get('jitter_d_amplitude', 1.0),
        'compute_moments': config['compute_moments'],
        'max_mom_order': config['max_mom_order'],
        'compute_tunes': config.get('compute_tunes', True),
        'chunk_size': config.get('chunk_size', 200),
        'Np_override': config.get('Np_override'),
        'rf_freq_override': config.get('rf_freq_override'),
        'sigmaz_override': config.get('sigmaz_override'),
        'emit_scale': config.get('emit_scale'),
        'map_cuts': config.get('map_cuts'),
        'optics_file': config.get('optics_file'),
        'energy_point': config.get('energy_point'),
        'param_file': config.get('param_file'),
        'taper_override': config.get('taper_override'),
        'wakefile': config.get('wakefile'),   # None → _set_defaults() uses heb_wake_total.csv
        'ramp_file': config.get('ramp_file'),
        'chromaticity': config.get('chromaticity', 1),  # 1=natural, 0=Q' matched to zero
        'wake_dz': config.get('wake_dz'),
        'wake_window': config.get('wake_window', 20.0),
        'wake_columns': config.get('wake_columns', 'all'),
        'detuning_cross': config.get('detuning_cross', True),
        'wake_kicks': config.get('wake_kicks', 1),
        'wake_local': config.get('wake_local'),
        'seed': config.get('seed'),   # None: run created before v22.17 (unseeded)
        'comments': f'Scenario: {config.get("scenario", "tmci")} | Experiment: {exp_manager.exp_id}',
        'is_resumed': exp_manager.is_resumed,
        'code': {**code_version(), **env_version()},   # written to HDF5 metadata/, not inputs/
    }

    # Same check on every rank: all refuse together, before the setup
    check_monitor_memory(config['n_macroparticles'] // size, config.get('chunk_size', 100),
                         int(os.environ.get('SLURM_NTASKS_PER_NODE', size)))

    try:
        with _collective_(_inputs=_inputs, rank=rank, size=size) as sim:
            refusal = comm.bcast(exp_manager.resume_refusal(size, sim.input_files())
                                 if exp_manager.is_resumed and rank == 0 else None, root=0)
            if refusal:
                if rank == 0:
                    print("RESUME REFUSED, run left unchanged:\n  " + "\n  ".join(refusal))
                return 3
            exp_manager.mark_running()
            exp_manager.record_inputs(sim.input_files())

            start_turn = 0
            checkpoint = exp_manager.load_checkpoint() if exp_manager.is_resumed else None
            if checkpoint:
                if checkpoint['mpi_size'] != size:
                    raise RuntimeError(f"checkpoint of {checkpoint['mpi_size']} ranks, job of {size}")
                if (checkpoint['rng_states'] is None) != (sim.ibs_kick is None):
                    raise RuntimeError("checkpoint and run disagree on IBS")
                start_turn = checkpoint['current_turn']
                sim.particles = sim.particles.__class__.from_dict(
                    checkpoint['particles_dict'],
                    _context=sim.context
                )
                if sim.ibs_kick is not None:
                    sim.ibs_kick.rng.bit_generator.state = checkpoint['rng_states'][rank]
                if rank == 0:
                    print(f"Restored particles from checkpoint at turn {start_turn}")

            final_turn = sim._track(
                exp_manager=exp_manager,
                start_turn=start_turn,
                enable_checkpoint=not args.no_checkpoint
            )

            output_file = sim.output_statistics_file

        interrupted = final_turn < config['n_turns']
        if interrupted:
            exp_manager.mark_interrupted(final_turn)
        else:
            exp_manager.mark_completed(final_turn)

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
        print(f"ERROR [Rank {rank}]: {e}")
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        # mpirun can drop the output of an aborted job: the traceback goes to the run too
        os.makedirs(exp_manager.logs_dir, exist_ok=True)
        with open(os.path.join(exp_manager.logs_dir, f"error_{current_job_id()}_rank{rank}.txt"), "w") as f:
            traceback.print_exc(file=f)
        # In an MPI job, one rank raising here leaves the other ranks blocked in a
        # collective (e.g. the init Barrier after rank-0 opens the HDF5 file) — the
        # job then HANGS until the wall clock (24h zombie burning a whole node).
        # Abort the communicator so the whole job dies immediately; the batch script
        # then exits/resubmits or surfaces the error instead of hanging.
        if size > 1:
            comm.Abort(1)
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        # Errors raised before the tracking loop (setup, directories) would leave
        # the other ranks blocked in MPI until the wall clock.
        import traceback
        traceback.print_exc()
        sys.stderr.flush()
        if MPI.COMM_WORLD.Get_size() > 1:
            MPI.COMM_WORLD.Abort(1)
        sys.exit(1)
