'''
Author: Adnan Ghribi
Date: 2026-06-02
Description: This file contains utility functions for the FCCee collective effects simulation.

Version: v62 (v21 branch)
- Built on v61 (TMCI scan, transverse moments, MPI parallelization, checkpointing)
- Multi-scenario support: ramp / TMCI / interplay (scenario flag in run_simulation.py)
- Updated inputs: v26.1 lattice (heb_ring_z.json), full wake (heb_wake_total.csv)
- read_param() rewritten for new ALL_CAPS flat parameter table (breaking change from v61)
  - Old: inputs_tab['C']['value'], inputs_tab['Np'][mode]
  - New: p['CIRCUMFERENCE'], p['BUNCH_POPULATION_FILLING']  (p = d[mode])
  - chix/chiy not in table — placeholder 2.0, overridden by Twiss in _set_line_param
- Frozen BiGaussian space charge via xf.install_spacecharge_frozen (new in v62)
  - Only valid with origin='lattice'; num_spacecharge_interactions default=360
- Default optics file: heb_ring_z.json (v26.1 inner_side)
- Default wake file: heb_wake_total.csv (RW + bellows + BPMs + RF, all components)
'''

## Import the necessary packages
from copyreg import pickle
import pickle
import json, sys, os, warnings, random, string, shutil, tempfile
from contextlib import contextmanager, redirect_stdout, redirect_stderr
import numpy as np
from astropy.io import ascii
if not sys.warnoptions:
    warnings.simplefilter("ignore")
import psutil
from tqdm import tqdm
import scipy.constants as cons
import xtrack as xt
import xpart as xp
import xfields as xf
import xobjects as xo
import xcoll as xc
import xwakes as xw
import h5py
import nafflib as nl
import datetime
from datetime import date
from time import time
import matplotlib.pyplot as plt
import xplt
xplt.apply_style()

from _classes.experiment_manager import input_record, site_roots
from _classes.ibs_kicks import make_kick
from mpi4py import MPI
# Initialize MPI
comm = MPI.COMM_WORLD
rank = comm.Get_rank()  # Rank of the current process
size = comm.Get_size()  # Total number of processes

try:
    import cupy
    GPU_AVAILABLE = True
except ImportError:
    GPU_AVAILABLE = False
    
def dump_data(filename, output):
    with open(filename, 'w') as json_file:
        json.dump(output, json_file)

def get_available_cpu_memory():
    """Returns available CPU memory in bytes."""
    return psutil.virtual_memory().available

def get_available_gpu_memory():
    """Returns available GPU memory in bytes."""
    if GPU_AVAILABLE:
        mempool = cupy.get_default_memory_pool()
        return mempool.get_limit() - mempool.used_bytes()
    else:
        raise RuntimeError("GPU memory monitoring requires CuPy.")

def _det_beam_matrix(sigma11, sigma12, sigma22):
    """Function which computes the determinant of the 2x2 beam matrix as defined
    in F.Loehl 2005
    Args:
        sigma11: cov(u,u)- disp(u)**2*cov(dp,dp)
        sigma12: cov(u,up) - disp(u)*disp(up)*cov(dp,dp)
    """
    return sigma11 * sigma22 - sigma12 * sigma12
        
def cov(a, b):
    r""" function which calculates the covariance 
    (not the covariance matrix!) of two data sets
    a and b using a shifted single pass algorithm
    definition: cov(a,b) = E[(A - E[A])*(B - E[B])]
    implementation: cov(a,b) = 1/(n-1)sum_{i=1}^n (a_i -<a>)*(b_i -<b>)
    a and b do not necessarily have to reference different data -> var
    shifts are for makeing the algorithm more stable against cancellation
    Args:
        a: numpy array, a.shape[0] defines n. n must be > 1
        b: numpy array, at least with length a.shape[0]

    ~ 3 times faster than cov() for n > 1e5 (timed using %timeit)
    Faster than np.cov() because it does not compute the whole cov matrix
    """
    n = a.shape[0]
    if n < 2:
        return 0.
    shift_a = a[0]
    shift_b = b[0]
    a_sum = 0.
    b_sum = 0.
    ab_sum = 0.
    for i in np.arange(n):
        a_sum += a[i] - shift_a
        b_sum += b[i] - shift_b
        ab_sum += (a[i] - shift_a) * (b[i] - shift_b)
    return (ab_sum - a_sum * b_sum / n) / (n - 1)

def emittance(u, up, dp):
        """ Cython function to calculate the effective (neglecting dispersion)
        emittance of datasets u and up, i.e. a coordinate-momentum pair.
        To calculate the emittance, one needs the mean values of quantities u and
        up.
        Args:
            u spatial coordinate array
            up momentum coordinate array
            dp momentum deviation array: (p-p_0)/p_0. If None, the effective
               emittance is computed instead (dispersion is set to 0)
        """
        covariance = cov
        sigma11 = 0.
        sigma12 = 0.
        sigma22 = 0.
        cov_u2 = covariance(u, u)
        cov_up2 = covariance(up, up)
        cov_u_up = covariance(up, u)

        term_u2_dp = 0.
        term_u_up_dp = 0.
        term_up2_dp = 0.

        if dp != None: #if not None, assign values to variables involving dp
            cov_dp2 = covariance(dp, dp)

            if cov_dp2 != 0:
                cov_u_dp = covariance(u, dp)
                cov_up_dp = covariance(up, dp)

                term_u2_dp = cov_u_dp * cov_u_dp / cov_dp2
                term_u_up_dp = cov_u_dp * cov_up_dp / cov_dp2
                term_up2_dp = cov_up_dp * cov_up_dp / cov_dp2

        sigma11 = cov_u2 - term_u2_dp
        sigma12 = cov_u_up - term_u_up_dp
        sigma22 = cov_up2 - term_up2_dp

        return np.sqrt(_det_beam_matrix(sigma11, sigma12, sigma22))

def estimate_memory_per_particle(n_quantities=6):
    """
    Estimate memory usage per particle per turn.
    n_quantities: Number of quantities tracked (e.g., x, y, zeta, px, py, delta).
    """
    bytes_per_float = np.dtype('float64').itemsize  # Typically 8 bytes for float64
    return n_quantities * bytes_per_float

def calculate_chunk_size(available_memory, n_particles, n_quantities=6):
    """
    Calculate the maximum chunk size based on available memory.
    available_memory: Available memory in bytes.
    n_particles: Number of particles being tracked.
    n_quantities: Number of quantities tracked (e.g., x, y, zeta, px, py, delta).
    """
    memory_per_turn = n_particles * estimate_memory_per_particle(n_quantities)
    max_chunk_size = available_memory // memory_per_turn
    return max(1, int(max_chunk_size))  # Ensure at least 1 turn

def make_unique(filename):
    '''
    Function to make a unique filename by adding a random string to the filename
    '''
    make_unique = lambda filename: f"{filename.rsplit('.', 1)[0]}_{''.join(random.choices(string.ascii_lowercase + string.digits, k=8))}.{filename.rsplit('.', 1)[1]}"
    new_name = make_unique(filename)
    return new_name

# Wrapper to measure execution time
def timeit(method):
    def timed(*args, **kwargs):
        start_time = time()
        result = method(*args, **kwargs)
        end_time = time()
        print(f"Execution time for {method.__name__}: {end_time - start_time:.4f} seconds")
        return result
    return timed

class beam_param:
    """
    Class to define the beam parameters from input file
    """
    
    #@timeit
    def __init__(self, mode, **kw):
        if mode == None:
            print('No mode entered -> default = z')
            mode = 'z'
        self.filename()
        self.read_param(mode)
        self.set_param()
    
    #@timeit
    def filename(self):
        input_dir = '_inputs/'
        self.filename     = input_dir + 'Booster_parameter_table.json'
        self.xlsx_filename = input_dir + 'Booster_parameter_table.xlsx'

    @staticmethod
    def _unit_to_si(val, unit_str):
        """Convert *val* from the xlsx unit to SI.  Returns (si_value, applied_factor)."""
        if val is None:
            return None, 1.0
        # Numeric unit column means a plain scale factor (e.g. I2 column shows 0.0001)
        try:
            factor = float(unit_str)
            return val * factor, factor
        except (TypeError, ValueError):
            pass
        unit_map = {
            'km': 1e3,   'm': 1.0,    'mm': 1e-3,   'µm': 1e-6,  'nm': 1e-9,  'pm': 1e-12,
            'GeV': 1e9,  'MeV': 1e6,  'keV': 1e3,   'eV': 1.0,
            'MHz': 1e6,  'kHz': 1e3,  'Hz': 1.0,
            'MV': 1e6,   'kV': 1e3,   'V': 1.0,
            's': 1.0,    'ms': 1e-3,
            'A': 1.0,    'mA': 1e-3,
            'C': 1.0,    'nC': 1e-9,  'pC': 1e-12,
            '%': 1e-2,
            'µrad': 1e-6, 'mrad': 1e-3, 'rad': 1.0,
            'kJ': 1e3,   'J': 1.0,
            'Tm': 1.0,   'T': 1.0,
            '-': 1.0,    '': 1.0,
            'degree': 1.0,
        }
        factor = unit_map.get(str(unit_str).strip(), 1.0)
        return val * factor, factor

    def _load_xlsx_params(self, mode):
        """Read Booster_parameter_table.xlsx and return {keyword: si_value} for *mode*.

        Uses the 'Keyword' and 'Unit' columns to convert to SI automatically.
        Only rows with a non-empty Keyword cell are included.
        Returns an empty dict if the file is absent or unreadable.
        """
        if not os.path.exists(self.xlsx_filename):
            return {}
        try:
            import openpyxl
            wb = openpyxl.load_workbook(self.xlsx_filename, data_only=True)
        except Exception:
            return {}

        # Header layout: Keyword(0) | Parameter(1) | Unit(2) | Z(3) | W(4) | ZH(5) | ttbar(6)
        mode_col = {'z': 3, 'w': 4, 'zh': 5, 'ttbar': 6}  # 0-based column index
        col_idx = mode_col.get(mode, 3)

        result = {}
        for sheet in wb.worksheets:
            rows = list(sheet.iter_rows(values_only=True))
            if not rows:
                continue
            header = rows[0]
            if str(header[0] or '').strip().lower() != 'keyword':
                continue
            # This is the parameter table sheet
            for row in rows[1:]:
                kw   = row[0]
                unit = row[2] if len(row) > 2 else None
                val  = row[col_idx] if len(row) > col_idx else None
                if not kw or not str(kw).strip():
                    continue
                if val is None:
                    continue
                try:
                    si_val, _ = self._unit_to_si(float(val), str(unit or '').strip())
                    result[str(kw).strip()] = si_val
                except (TypeError, ValueError):
                    pass
            break  # first matching sheet is enough
        return result

    #@timeit
    def read_param(self, mode):
        """Load beam parameters.

        Beam-physics injection inputs (emittances, bunch length, population, energy) are
        read from the xlsx with automatic unit conversion — the xlsx Keyword/Unit columns
        are the canonical source for these values.  Lattice-computed quantities (I2/I3/I5,
        tunes, alpha, damping times, Vrf, Qs) are read from the JSON which tracks the
        current lattice version (V26.1_LCC) and may differ from the xlsx (V24.1_FODO).
        """
        # Step 1: Check JSON exists
        if not os.path.exists(self.filename):
            raise RuntimeError(f"❌ Beam parameter file not found: {self.filename}\n   "
                             f"Please ensure the parameter file is in the _inputs directory")

        # Step 2: Load JSON
        try:
            with open(self.filename, 'r') as f:
                d = json.load(f)
        except json.JSONDecodeError as e:
            raise RuntimeError(f"❌ Invalid JSON format in parameter file: {self.filename}\n   Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ Failed to load parameter file: {self.filename}\n   Error: {e}") from e

        # Step 3: Load xlsx (beam-physics inputs with units) — empty dict if xlsx absent
        xl = self._load_xlsx_params(mode)
        xl_src = 'xlsx' if xl else 'json-fallback'
        self.xl_src = xl_src   # input_files() records the xlsx only when it was read

        # Step 4: Extract parameters
        try:
            p = d[mode]

            # --- Circumference & beam composition (same in both sources) ---
            self.C      = p['CIRCUMFERENCE']                          # m  (V26.1 lattice)
            self.Nb     = p['NUMBER_BUNCHES']

            # --- Beam-physics injection inputs: xlsx (unit-safe) or JSON fallback ---
            if xl:
                self.Np     = xl['BUNCH_POPULATION_FILLING']          # particles
                self.Etot   = xl['ENERGY_INJECTION']                  # eV  (xlsx GeV → ×1e9)
                self.epsnx  = xl['NORM_EMITTANCE_X_INJECTION']        # m   (xlsx µm  → ×1e-6)
                self.epsny  = xl['NORM_EMITTANCE_Y_INJECTION']        # m   (xlsx µm  → ×1e-6)
                self.sigmaz = xl['BUNCH_LENGTH_INJECTION']            # m   (xlsx mm  → ×1e-3)
                self.sigmae = xl.get('ENERGY_SPREAD_INJECTION', p['ENERGY_SPREAD_INJECTION'])
            else:
                self.Np     = p['BUNCH_POPULATION_FILLING']
                self.Etot   = p['ENERGY_INJECTION']                   # eV
                self.epsnx  = p['NORM_EMITTANCE_X_INJECTION'] * 1e-6  # µm → m (JSON has no unit)
                self.epsny  = p['NORM_EMITTANCE_Y_INJECTION'] * 1e-6  # µm → m
                self.sigmaz = p['BUNCH_LENGTH_INJECTION']             # m
                self.sigmae = p['ENERGY_SPREAD_INJECTION']

            # --- Extraction energy (JSON only — lattice version specific) ---
            self.E_ext  = p['ENERGY_EXTRACTION']                      # eV

            # --- Tunes & optics — JSON (V26.1 lattice) ---
            self.Qx     = p['QX']
            self.Qy     = p['QY']
            # chix/chiy not in parameter table — placeholder, overridden by Twiss in _set_line_param
            self.chix   = 2.0
            self.chiy   = 2.0
            self.alpha  = p['ALPHA_P']                                # momentum compaction (V26.1)
            self.I2     = p['I2']
            self.I3     = p['I3']
            self.I5     = p['I5']
            self.I6     = 0

            # --- RF & synchrotron — JSON (V26.1 lattice) ---
            self.dpt    = p['RF_ENERGY_ACCEPTANCE_INJECTION']
            self.damp_xy = p['DAMPING_TIME_X_INJECTION']              # s
            self.damp_s  = p['DAMPING_TIME_LONG_INJECTION']           # s
            self.freq   = p['RF_FREQUENCY']                           # Hz
            self.Vtot   = p['RF_VOLTAGE_INJECTION']                   # V
            self.Qs     = p['QS_INJECTION']

            # --- Physical constants / placeholders ---
            self.coupling = 0.01                                       # not in table; placeholder
            self.Cq     = 3.8319e-13
            self.Cgamma = 8.846e-05
            self.Erest  = 510998.9499961642                           # rest energy [eV]
            self.Egain  = 0
            self.phi_s  = 0.0  # computed in set_param() after U0 is known

        except KeyError as e:
            raise RuntimeError(f"❌ Missing required parameter in {self.filename}\n   "
                             f"Key not found: {e}\n   "
                             f"Mode: '{mode}'") from e
        except (TypeError, ValueError) as e:
            raise RuntimeError(f"❌ Invalid parameter value in {self.filename}\n   Error: {e}") from e

        if rank == 0:
            print(f"   beam_param: injection inputs from {xl_src} | lattice params from json (V26.1)")
    
    #@timeit
    def set_param(self):
        self.lambdaRF = cons.c/self.freq # RF wavelength
        self.frev = cons.c/self.C # revolution frequency
        self.h = self.freq/self.frev # Schottky number
        self.U0 = self.Cgamma*(self.Etot*1e-9)**4/2/np.pi*self.I2*1e9 # Synchrotron energy loss per turn
        self.phi_s = np.arcsin(min(self.U0 / self.Vtot, 1.0))  # synchronous phase at injection [rad]
        self.gamma = self.Etot / self.Erest
        self.sig_e_eq = np.sqrt(self.Cq*self.gamma**2*self.I3/(2*self.I2))#*(self.Etot*1e-9)**2)
        self.emit_eq = self.Cq * self.gamma**2 * self.I5 / self.I2 # geometrical equilibrium emittance
        self.epsnx_eq = self.emit_eq * self.gamma # normalized equilibrium emittance X
        self.epsny_eq = self.epsnx_eq * 2e-3 # normalized equilibrium emittance Y
        self.eta = 1/self.gamma**2-self.alpha # momentum compaction

class _collective_():
    '''
    Class for tracking with collective effects

    Usage with context manager (RECOMMENDED):
    _inputs = {
        'n_turns' : n_turns, # number of turns
        'n_macroparticles' : n_macroparticles,
        'mode' : 'z', # mode of operation
        'ibs' : ibs, # boolean
        'wake' : wake, # boolean
        'detuning' : detuning, # boolean
        'dispersion' : dispersion, # boolean
        'origin' : origin, # can be "map" or "lattice"
        'kernel': kernel, # kernel to be used, can be 'cpu' or 'gpu' or 'omp'
        'comp' : 'bench',
        'space_charge' : True,
        'jitter_amplitude' : 1.0, # longitudinal jitter amplitude in units of sigma_z (v60, replaces ramp)
    }

    # Use context manager to ensure proper cleanup
    with _collective_(_inputs=_inputs) as func:
        func.track()  # Tracking is now separate from initialization

    # HDF5 file is automatically closed even if errors occur
    '''

    def __init__(self, _inputs=None, **kw):
        """Initialize the _collective_ class. Use as context manager for automatic cleanup."""
        self._inputs = _inputs
        self.output_data = None
        self._is_initialized = False
        self.rank = rank#0
        self.size = size#1

    def __enter__(self):
        """Context manager entry - initialize everything."""
        try:
            self._initialize()
            self._is_initialized = True
            return self
        except Exception as e:
            # Cleanup on initialization failure
            self._cleanup()
            raise RuntimeError(f"Failed to initialize _collective_: {e}") from e

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - always cleanup, even on errors."""
        self._cleanup()
        return False  # Don't suppress exceptions

    def _cleanup(self):
        """Ensure all resources are properly released."""
        if self.output_data is not None:
            try:
                self.output_data.close()
                if self.rank == 0:
                    print(f"[Rank {self.rank}] HDF5 file closed successfully")
            except Exception as e:
                if self.rank == 0:
                    print(f"⚠️ Error closing HDF5: {e}")
            finally:
                self.output_data = None

    #@timeit
    def _initialize(self):
        """Main initialization logic (replaces old __init__)."""
        if self.rank == 0:
            print('== loading inputs ==\n')
        if self._inputs is not None:
            for key, value in self._inputs.items():
                setattr(self, key, value)
        else:
            raise ValueError('Input parameters are missing')
        # One seed per run and rank, before any draw: the initial bunch (xpart, rank 0) and the
        # per-particle RNG of xtrack (np.random.randint at first tracking) use numpy's global generator.
        self.seed = getattr(self, 'seed', None)
        if self.seed is not None:
            np.random.seed(np.random.SeedSequence([self.seed, self.rank]).generate_state(1)[0])

        self._set_defaults()
        if self.rank == 0:
            print('== validating inputs ==\n')
        self._validate_inputs()  # Validate inputs before creating resources
        self._set_path()  # Initialize paths and HDF5 file before setting parameters
        if self.rank == 0:
            print('\n== setting parameters ==')
        self._set_params()
        if self.rank == 0:
            print('\n== setting line ==\n')
        self._set_line_param()
        if self.rank == 0:
            print('\n== calculating one turn map ==')
        self._set_map()
        if self.ramp:
            if self.rank == 0:
                print('\n== setting energy ramp ==')
            self._set_ramp()
        # Space charge must be installed BEFORE wake/damper/IBS are appended to the line.
        # install_spacecharge_frozen calls line.twiss() internally, which copies all
        # line elements — WakeFromTable/IBSKick do not support .copy() and would cause failure.
        if self.space_charge:
            if self.rank == 0:
                print('\n== setting space charge ==\n')
            self._set_space_charge()
        if self.rank == 0:
            print('\n== creating bunch ==')
        self._set_bunch()
        if self.rank == 0:
            print('\n== setting wake ==')
        self._set_wake()
        if self.transverse_damper:
            if self.rank == 0:
                print('\n== setting transverse damper ==')
            self._set_transverse_damper()
        if self.rank == 0:
            print('\n== setting radiation ==\n')
        self._set_radiation()
        if self.rank == 0:
            print('\n== setting IBS ==\n')
        self._set_ibs()
        if self.rank == 0:
            print('\n== Initialization complete ==\n')

    def track(self):
        """
        Public method to run tracking. Should be called after initialization.
        Use within context manager to ensure proper cleanup.
        """
        if not self._is_initialized:
            raise RuntimeError("Cannot track: simulation not initialized. Use context manager: with _collective_(...) as func:")
        print(f"--- Acceleration Check ---")
        print(f"Target Kernel: {self.kernel}")
        print(f"Active Context: {self.line._context}")
        if hasattr(self.line._context, 'device'):
            print(f"GPU Device detected: {self.line._context.device}")
        print(f"--------------------------")
        print('== tracking ==\n')
        self._track()

    def _validate_inputs(self):
        """
        Validate all input parameters before starting simulation.
        Raises ValueError if any parameter is invalid.
        """
        errors = []

        # Required parameters
        required = ['n_macroparticles', 'n_turns', 'mode']
        for param in required:
            if not hasattr(self, param):
                errors.append(f"Missing required parameter: '{param}'")

        # Validate n_macroparticles
        if hasattr(self, 'n_macroparticles'):
            if not isinstance(self.n_macroparticles, (int, float)) or self.n_macroparticles <= 0:
                errors.append(f"n_macroparticles must be positive number, got {self.n_macroparticles}")

        # Validate n_turns
        if hasattr(self, 'n_turns'):
            if not isinstance(self.n_turns, (int, float)) or self.n_turns <= 0:
                errors.append(f"n_turns must be positive number, got {self.n_turns}")

        # Validate mode
        if hasattr(self, 'mode'):
            valid_modes = ['z', 'w', 'zh', 'ttbar']
            if self.mode not in valid_modes:
                errors.append(f"mode must be one of {valid_modes}, got '{self.mode}'")

        # Validate kernel
        if hasattr(self, 'kernel'):
            valid_kernels = ['cpu', 'gpu', 'omp']
            if self.kernel not in valid_kernels:
                errors.append(f"kernel must be one of {valid_kernels}, got '{self.kernel}'")
            if self.kernel == 'gpu' and not GPU_AVAILABLE:
                errors.append("kernel='gpu' requested but CuPy not available")

        # Validate origin
        if hasattr(self, 'origin'):
            valid_origins = ['map', 'lattice']
            if self.origin not in valid_origins:
                errors.append(f"origin must be one of {valid_origins}, got '{self.origin}'")

        # Space charge requires lattice origin — SC elements live on the full lattice,
        # not on the one-turn map (LineSegmentMap has no position information for
        # distributing SC kicks around the ring)
        if getattr(self, 'space_charge', False) and getattr(self, 'origin', None) == 'map':
            errors.append("space_charge=True requires origin='lattice' — "
                          "frozen SC elements need the full ring to distribute kicks; "
                          "LineSegmentMap is incompatible")

        # Validate bunch type
        if hasattr(self, 'bunch'):
            valid_bunch = ['matched', 'unmatched']
            if self.bunch not in valid_bunch:
                errors.append(f"bunch must be one of {valid_bunch}, got '{self.bunch}'")


        # Validate file paths if provided
        if hasattr(self, 'optics_file'):
            if not os.path.exists(self.optics_file):
                errors.append(f"Optics file not found: {self.optics_file}")

        if hasattr(self, 'wake') and self.wake and hasattr(self, 'wakefile'):
            if not os.path.exists(self.wakefile):
                errors.append(f"Wake file not found: {self.wakefile}")

        # Check memory requirements
        if hasattr(self, 'n_macroparticles') and hasattr(self, 'n_turns'):
            estimated_memory = self._estimate_memory_requirement()
            available_memory = get_available_cpu_memory()
            if estimated_memory > available_memory * 0.8:  # 80% threshold
                warning_msg = (
                    f"WARNING: Estimated memory requirement ({estimated_memory/1e9:.2f} GB) "
                    f"exceeds 80% of available memory ({available_memory/1e9:.2f} GB). "
                    f"Simulation may fail or run slowly."
                )
                print(f"\n⚠️  {warning_msg}\n")
                # This is a warning, not an error - don't add to errors list

        # Report all errors
        if errors:
            error_msg = "Input validation failed:\n" + "\n".join(f"  ❌ {e}" for e in errors)
            raise ValueError(error_msg)
        if self.rank == 0:
            print("✓ Input validation passed")

    def _estimate_memory_requirement(self):
        """
        Estimate memory requirement for the simulation.
        Returns estimated bytes needed.
        """
        # Particles: 6 coordinates × 8 bytes × n_particles
        particle_memory = 6 * 8 * self.n_macroparticles

        # Monitor: 6 coordinates × 8 bytes × n_particles × n_turns
        monitor_memory = 6 * 8 * self.n_macroparticles * self.n_turns

        # Statistics arrays (approximate)
        stats_memory = 15 * 8 * self.n_turns  # ~15 statistics per turn

        # Tune calculation: 1000 particles × n_turns × 2 planes
        n_tune_particles = min(1000, self.n_macroparticles)
        tune_memory = n_tune_particles * 8 * self.n_turns * 2

        # Buffer for operations (50% overhead)
        buffer = 1.5

        total = (particle_memory + monitor_memory + stats_memory + tune_memory) * buffer
        return total

    def input_files(self):
        """Input files this run reads, by role (valid once _set_params has run)."""
        files = {'params': self.param.filename, 'lattice': self.optics_file}
        if getattr(self.param, 'xl_src', None) == 'xlsx':
            files['params_xlsx'] = self.param.xlsx_filename
        if self.wake:
            files['wake'] = self.wakefile
        if self.ramp:
            files['ramp'] = self.ramp_file
        return files

    #@timeit
    def _set_defaults(self):
        # Only set defaults if not already provided by user
        if not hasattr(self, 'input_dir'):
            self.input_dir = '_inputs/'
        if not hasattr(self, 'optics_file'):
            self.optics_file = self.input_dir + 'heb_ring_z_v261.json' # v26.1 lattice
        if not hasattr(self, 'mass'):
            self.mass = xp.ELECTRON_MASS_EV # mass of the particle
        if not hasattr(self, 'q0'):
            self.q0 = -1 # charge of the particle
        if not hasattr(self, 'wakefile') or self.wakefile is None:
            self.wakefile = self.input_dir + 'heb_wake_total.csv' # full wake (all components)
        if not hasattr(self, 'ramp_file') or self.ramp_file is None:
            self.ramp_file = self.input_dir + 'cycle_Z_overshoot_no_wigglers.pickle'
        if not hasattr(self, 'output_xsuite_file'):
            self.output_xsuite_file = self.input_dir + 'xsuite_inputs.json' # output file for xsuite inputs
        # slicing parameters
        if not hasattr(self, 'n_slices_wake'):
            self.n_slices_wake = 500
        if not hasattr(self, 'slicing_mode'):
            self.slicing_mode = 'fixed_cuts' # can be 'fixed_cuts' or 'from_first_to_last_particles'
        if not hasattr(self, 'fixed_cuts_perc_min_max'):
            self.fixed_cuts_perc_min_max = 0.50
        if not hasattr(self, 'chunk_size'):
            # turns per tracking chunk (CLI/env: --chunk_size). Window [100,128]:
            #  - FLOOR ~100: with compute_tunes=True the NAFF tune is taken over each
            #    chunk, so the chunk must span enough turns to resolve a tune (10 is
            #    meaningless). 100 is the smallest tune-compatible value.
            #  - CEILING ~128: the turn-by-turn monitor stores ~38 particle fields
            #    (~288 B per particle-turn) = ~7.2 GB/rank at chunk=100, 250k part/rank
            #    (~29 GB/node + ~7 GB baseline ~= 35 GB). chunk=200 -> ~58 GB monitor
            #    -> OOM on a 64 GB node. Also keeps H5/accumulator churn ~10x lower
            #    than chunk=10.
            self.chunk_size = 100
        if hasattr(self, 'n_turns'):  # Only set if n_turns is available
            if not hasattr(self, 'n_chunk'):
                self.n_chunk = int(np.ceil(self.n_turns / self.chunk_size))
        # IBS parameters
        if not hasattr(self, 'n_slices_ibs'):
            self.n_slices_ibs = 50
        if not hasattr(self, 'ibs_formalism'):
            self.ibs_formalism = 'nagaitsev' # can be 'nagaitsev' or 'kinetic'
        # bunch parameters
        if not hasattr(self, 'bunch'):
            self.bunch = 'unmatched' # can be 'matched' or 'unmatched'
        # phase space snapshots: save first n_phasespace_turns turns, subsampled to n_phasespace_sample particles
        if not hasattr(self, 'n_phasespace_turns'):
            self.n_phasespace_turns = 200
        if not hasattr(self, 'n_phasespace_sample'):
            self.n_phasespace_sample = 5000
        if not hasattr(self, 'damping_time'):
            self.damping_time = 1/310 # damping time for the transverse damper in 1/Turns
        if not hasattr(self, 'is_resumed'):
            self.is_resumed = False
        # per-particle tune (NAFF) computation — expensive; CLI/env: --compute_tunes
        if not hasattr(self, 'compute_tunes'):
            self.compute_tunes = True
        # v61: moments computation (TMCI analysis)
        if not hasattr(self, 'compute_moments'):
            self.compute_moments = True
        if not hasattr(self, 'max_mom_order'):
            self.max_mom_order = 10
        # v61: physical bunch intensity override (replaces beam_param default Np)
        if not hasattr(self, 'Np_override'):
            self.Np_override = None
        # v22: RF frequency [Hz] and bunch length [m] overrides (None = parameter table)
        if not hasattr(self, 'rf_freq_override'):
            self.rf_freq_override = None
        if not hasattr(self, 'sigmaz_override'):
            self.sigmaz_override = None
        # Longitudinal jitter (v60): coherent zeta offset at injection
        if not hasattr(self, 'jitter_l'):
            self.jitter_l = False
        if not hasattr(self, 'jitter_l_amplitude'):
            self.jitter_l_amplitude = 0.0
        # v62: transverse jitter — coherent x/y offset at injection
        if not hasattr(self, 'jitter_t'):
            self.jitter_t = False
        if not hasattr(self, 'jitter_t_amplitude'):
            self.jitter_t_amplitude = 0.0
        # backward-compat aliases (v60 used 'jitter'/'jitter_amplitude')
        if not hasattr(self, 'jitter'):
            self.jitter = self.jitter_l
        if not hasattr(self, 'jitter_amplitude'):
            self.jitter_amplitude = self.jitter_l_amplitude
        if not hasattr(self, 'ramp'):
            self.ramp = False
        # v62: frozen space charge
        if not hasattr(self, 'num_spacecharge_interactions'):
            self.num_spacecharge_interactions = 360

    #@timeit
    def _set_params(self, **kw):
        """
        Sets up parameters and writes inputs to the HDF5 file.
        Modified for MPI: Only Rank 0 writes to HDF5.
        """
        self.param = beam_param(self.mode)
        for key, value in self.param.__dict__.items():
            setattr(self, key, value)
            self._inputs[key] = value

        # v61: override physical bunch intensity for TMCI scans
        if self.Np_override is not None:
            self.Np = self.Np_override
            self._inputs['Np'] = self.Np
            if self.rank == 0:
                print(f'   Np overridden to {self.Np:.3e} (TMCI intensity scan)')

        # v22: RF frequency override at fixed RF voltage (fixed RF budget).
        # Qs ∝ sqrt(h) at fixed V, so the table Qs is rescaled; it is saved to moments/Q_s
        # and normalises the TMCI mode axis.
        if self.rf_freq_override is not None:
            f_table = self.freq
            self.freq = float(self.rf_freq_override)
            self.Qs = self.Qs * np.sqrt(self.freq / f_table)
            self.lambdaRF = cons.c / self.freq
            self.h = self.freq / self.frev
            for key in ('freq', 'Qs', 'lambdaRF', 'h'):
                self._inputs[key] = getattr(self, key)
            if self.rank == 0:
                print(f'   RF frequency overridden: {f_table/1e6:.2f} → {self.freq/1e6:.2f} MHz '
                      f'(V = {self.Vtot/1e6:.2f} MV fixed, Qs = {self.Qs:.5f})')
        if self.sigmaz_override is not None:
            self.sigmaz = float(self.sigmaz_override)
            self._inputs['sigmaz'] = self.sigmaz
            if self.rank == 0:
                print(f'   Bunch length overridden: sigma_z = {self.sigmaz*1e3:.3f} mm')

        self.limit_z = 3 * self.sigmaz
        
        # --- Context Selection ---
        if self.kernel == 'gpu':
            import cupy
            cupy.cuda.Device().use()
            self.context2 = xo.ContextCupy()
            if self.rank == 0: print('Running in GPU mode')
        elif self.kernel == 'omp':
            self.context2 = xo.ContextCpu(omp_num_threads="auto")
            if self.rank == 0: print('Running in OMP mode')
        else:
            self.context2 = xo.ContextCpu()
            if self.rank == 0: print('Running in CPU mode')
        
        self.context = xo.ContextCpu()
        self.lag_rf = 180

        # --- HDF5 Writing (Rank 0 ONLY) ---
        # On resume we normally skip this (inputs/tunes are already in the file).
        # Exception: if the H5 was deleted before resuming, the inputs group is empty —
        # write everything so the file is self-contained regardless of resume history.
        _inputs_empty = (self._inputs_group is not None and
                         len(list(self._inputs_group.keys())) == 0)
        if self.rank == 0 and (not getattr(self, 'is_resumed', False) or _inputs_empty):
            # Save Inputs
            if hasattr(self, '_inputs') and self._inputs:
                for key, value in self._inputs.items():
                    if key == 'code':
                        continue
                    try:
                        # Conversion logic for strings/lists
                        if isinstance(value, str):
                            data_to_save = np.bytes_(value)
                        elif isinstance(value, list) and all(isinstance(v, str) for v in value):
                            data_to_save = np.array(value, dtype='S')
                        else:
                            data_to_save = value
                        
                        self._inputs_group.create_dataset(key, data=data_to_save)
                    except Exception as e:
                        print(f"[HDF5 WARNING] Skipping key '{key}': {e}")

            # Save Metadata
            metadata = {
                'author': 'Adnan Ghribi',
                'date': date.today().strftime("%Y-%m-%d"),
                'project': 'FCC-ee High Energy Booster',
                'simulation_software': 'XSuite',
                **self._inputs.get('code', {}),
                **{f'input_{role}_{k}': v for role, rec in input_record(self.input_files()).items()
                   for k, v in rec.items()},
            }
            for key, value in metadata.items():
                self._metadata.create_dataset(key, data=value)

            # v61: save tune parameters needed for TMCI FFT analysis into moments group
            if self._moments_group is not None:
                self._moments_group.create_dataset('Q_s', data=self.Qs)
                self._moments_group.create_dataset('Q_x', data=self.Qx)
                self._moments_group.create_dataset('Q_y', data=self.Qy)
            
    # Workers simply skip the writing block and move on
    # def _set_params(self, **kw):
    #     """
    #     Sets up parameters and writes inputs to the HDF5 file.
    #     """
    #     self.param = beam_param(self.mode)
    #     for key, value in self.param.__dict__.items():
    #         setattr(self, key, value)
    #         self._inputs[key] = value  # Store the parameter in the _inputs dictionary
    #     self.limit_z = 3 * self.sigmaz
    #     if self.kernel == 'gpu':
    #         import cupy
    #         cupy.cuda.Device().use()
    #         self.context2 = xo.ContextCupy()
    #         print('Running in GPU mode')
    #     elif self.kernel == 'omp':
    #         self.context2 = xo.ContextCpu(omp_num_threads="auto")
    #         print('Running in OMP mode')
    #     else:
    #         self.context2 = xo.ContextCpu()
    #         print('Running in single CPU mode')
    #     self.context = xo.ContextCpu()
    #     self.lag_rf = 180

    #     # Write inputs to the HDF5 file
    #     if hasattr(self, '_inputs') and self._inputs:
    #         for key, value in self._inputs.items():
    #             self._inputs_group.create_dataset(key, data=value)  # Store simple types
    #     if hasattr(self, '_inputs') and self._inputs:
    #         for key, value in self._inputs.items():
    #             try:
    #                 # Convert string values to fixed-length bytes
    #                 if isinstance(value, str):
    #                     value = np.bytes_(value)
    #                 # Convert lists of strings to fixed-size NumPy arrays
    #                 elif isinstance(value, list) and all(isinstance(v, str) for v in value):
    #                     value = np.array(value, dtype='S')
    #             except Exception as e:
    #                 print(f"[HDF5 WARNING] Skipping key '{key}' (type: {type(value)}): {e}")
    #     metadata = {
    #         'author': 'Adnan Ghribi',
    #         'date': date.today().strftime("%Y-%m-%d"),
    #         'project': 'FCC-ee High Energy Booster',
    #         'simulation_software': 'XSuite',
    #     }
        
    #     # Write metadata to the HDF5 file
    #     for key, value in metadata.items():
    #         self._metadata.create_dataset(key, data=value)
    #     # self.output_data.close()
    
    # #@timeit
    # def _set_path(self):
    #     """
    #     Sets up the directory structure and initializes the HDF5 file and groups.
    #     """
    #     parent_dir = os.getcwd()
    #     self.input_dir = parent_dir + '/_inputs'
    #     if self.dir_name is not None:
    #         self.dir_ = self.dir_name + '/'
    #     else:
    #         self.dir_ = 'part' + str(int(self.Np / 1e10)) + 'e10_freq' + str(int(self.freq * 1e-6)) + '_sz' + str(self.sigmaz) + '_mode_' + self.mode + '/'
    #     if self.comp == 'feynman':
    #         self.res_directory = parent_dir + '/_results/results_feynman/' + self.dir_
    #     elif self.comp == 'ccin2p3':
    #         self.res_directory = parent_dir + '/_results/results_ccin2p3/' + self.dir_
    #     elif self.comp == 'lxplus':
    #         self.res_directory = '/eos/project-f/fcc-ee-ce/Adnan/_dev_collective_effects/fccee_collective_effects/pyhdt_heb/heb_single_bunch/_results/results_lxplus/' + self.dir_
    #     elif self.comp == 'bench':
    #         self.res_directory = parent_dir + '/_results/results_bench/' + self.dir_
    #     elif self.comp == 'criann':
    #         self.res_directory = parent_dir + '/_results/results_criann/' + self.dir_
    #     self.fig_directory = self.res_directory + 'figures/'
    #     self.data_directory = self.res_directory + 'data/'

    #     # Create necessary directories
    #     os.makedirs(self.res_directory, exist_ok=True)
    #     os.makedirs(self.fig_directory, exist_ok=True)
    #     os.makedirs(self.data_directory, exist_ok=True)
    #     # os.makedirs(self.data_directory + 'moments', exist_ok=True)
        
            
    #     # Initialize the HDF5 file and groups
    #     if MPI.COMM_WORLD:
    #         comm = MPI.COMM_WORLD
    #         self.rank = comm.Get_rank()
    #         self.size = comm.Get_size()
    #         # self.output_data = h5py.File(self.output_statistics_file, "w", driver='mpio', comm=comm)
    #     else:
    #         self.rank = 0
    #         self.size = 1
        
    #     self.output_statistics_file = self.data_directory + f"output_{self.rank}.h5"

    #     # Safe file handling: Check if file already exists and handle it
    #     if os.path.exists(self.output_statistics_file):
    #         # Check if file is accessible (not locked by another process)
    #         try:
    #             with h5py.File(self.output_statistics_file, "r") as test_file:
    #                 pass  # File is accessible

    #             # File exists and is accessible - backup before overwriting
    #             backup_file = self.output_statistics_file.replace('.h5', '_backup.h5')
    #             if os.path.exists(backup_file):
    #                 # Remove old backup
    #                 os.remove(backup_file)
    #             shutil.move(self.output_statistics_file, backup_file)
    #             if self.rank == 0:
    #                 print(f"✓ Existing output file backed up to {os.path.basename(backup_file)}")

    #         except (OSError, IOError) as e:
    #             # File might be locked or corrupted
    #             error_str = str(e)
    #             if "errno = 11" in error_str or "Resource temporarily unavailable" in error_str:
    #                 # File is locked - try to remove it
    #                 if self.rank == 0:
    #                     print(f"⚠️  Warning: Existing output file appears to be locked")
    #                     print(f"   Attempting to remove: {os.path.basename(self.output_statistics_file)}")
    #                 try:
    #                     os.remove(self.output_statistics_file)
    #                     if self.rank == 0:
    #                         print(f"✓ Successfully removed locked file")
    #                 except Exception as remove_error:
    #                     raise RuntimeError(
    #                         f"Cannot access or remove existing output file: {self.output_statistics_file}. "
    #                         f"Please manually delete this file or choose a different output directory."
    #                     ) from remove_error
    #             else:
    #                 # Some other file access error
    #                 raise RuntimeError(
    #                     f"Cannot access existing output file: {self.output_statistics_file}. "
    #                     f"Error: {e}"
    #                 ) from e

    #     # Now safely open the file
    #     if self.rank == 0:
    #         print(f"Creating new HDF5 output file: {os.path.basename(self.output_statistics_file)}")
    #         try:
    #             self.output_data = h5py.File(
    #                 self.output_statistics_file,
    #                 "w",  # Write mode (file should not exist now or we've handled it)
    #                 libver="latest",
    #                 swmr=True
    #             )
    #             if self.rank == 0:
    #                 print(f"✓ HDF5 file opened: {os.path.basename(self.output_statistics_file)}")
    #         except Exception as e:
    #             raise RuntimeError(
    #                 f"Failed to create HDF5 output file: {self.output_statistics_file}"
    #             ) from e

    #     # Create groups in the HDF5 file with error handling
    #     try:
    #         self._metadata = self.output_data.create_group("metadata")
    #         self._inputs_group = self.output_data.create_group("inputs")
    #         self._bunch = self.output_data.create_group("bunch")
    #         self._slices = self.output_data.create_group("slices")
    #         self._tunes = self.output_data.create_group("tunes")
    #         self._moments_group = self.output_data.create_group("moments")
    #         if self.rank == 0:
    #             print(f"✓ HDF5 groups created successfully")
    #     except Exception as e:
    #         # Cleanup on failure
    #         try:
    #             self.output_data.close()
    #         except:
    #             pass
    #         raise RuntimeError("Failed to create HDF5 groups") from e
    
    #@timeit
    def _set_path(self):
        """
        Sets up the directory structure and initializes the HDF5 file.
        Modified for MPI: Only Rank 0 manages the filesystem and file handles.
        """
        parent_dir = os.getcwd()
        self.input_dir = os.path.join(parent_dir, '_inputs')
        
        # Directory naming logic
        if self.dir_name is not None:
            self.dir_ = self.dir_name + '/'
        else:
            self.dir_ = f'part{int(self.Np / 1e10)}e10_freq{int(self.freq * 1e-6)}_sz{self.sigmaz}_mode_{self.mode}/'
        
        # Results root of the current site (sites/<site>.env)
        self.res_directory = os.path.join(site_roots()[1], self.dir_)

        self.fig_directory = os.path.join(self.res_directory, 'figures/')
        self.data_directory = os.path.join(self.res_directory, 'data/')

        # --- STEP 1: Filesystem Creation (Rank 0 ONLY) ---
        if self.rank == 0:
            os.makedirs(self.res_directory, exist_ok=True)
            os.makedirs(self.fig_directory, exist_ok=True)
            os.makedirs(self.data_directory, exist_ok=True)

        # --- STEP 2: MPI Synchronization ---
        # Ensure directories exist before any rank tries to define file paths
        comm.Barrier()

        # --- STEP 3: Define output files ---
        # Final file (only written on completion)
        self.output_statistics_file = os.path.join(self.data_directory, "output_combined.h5")
        # Live file (updated on each checkpoint, safe to read anytime)
        self.output_live_file = os.path.join(self.data_directory, "output_live.h5")

        # --- STEP 4: Clean up existing files (fresh runs only) ---
        if self.rank == 0 and not getattr(self, 'is_resumed', False):
            for old_file in [self.output_statistics_file, self.output_live_file]:
                if os.path.exists(old_file):
                    try:
                        os.remove(old_file)
                        print(f"✓ Removed existing file: {os.path.basename(old_file)}")
                    except Exception as e:
                        print(f"⚠️  Warning: Could not remove {old_file}: {e}")

        # --- STEP 5: Initialize HDF5 Handle (Rank 0 ONLY) ---
        _REQUIRED_GROUPS = ("metadata", "inputs", "bunch", "slices", "tunes",
                            "moments", "phase_space")
        if self.rank == 0:
            # Set by the corruption path below; broadcast to all ranks in
            # run_simulation so the checkpoint is skipped and the run restarts clean.
            self.h5_corrupt_restart = False
            is_resume = getattr(self, 'is_resumed', False) and os.path.exists(self.output_statistics_file)

            def _open_h5(mode):
                """Open the master file and TOUCH every required group. Corruption
                from a SIGKILL mid-write (e.g. 'bad object header version number')
                frequently surfaces only on group access, not on h5py.File()."""
                f = h5py.File(self.output_statistics_file, mode, libver="latest")
                for g in _REQUIRED_GROUPS:
                    f.require_group(g)
                return f

            if is_resume:
                # Resume → "a" (append): groups/turn data present, _set_params skips writes.
                print(f"Rank 0: Opening existing HDF5 file (mode='a'): {os.path.basename(self.output_statistics_file)}")
                try:
                    self.output_data = _open_h5("a")
                except Exception as e:
                    self.output_data = None
                    # (a) Stale SWMR flag left by an unclean kill — h5clear resets it.
                    if "SWMR" in str(e) or "already open for write" in str(e):
                        print("⚠️  Stale SWMR flag detected — running h5clear and retrying...")
                        import subprocess
                        subprocess.run(["h5clear", "-s", self.output_statistics_file],
                                       capture_output=True, text=True)
                        try:
                            self.output_data = _open_h5("a")
                        except Exception as e2:
                            e = e2
                            self.output_data = None
                    # (b) Genuine corruption (bad object header, truncated file, …):
                    #     the partial statistics are unrecoverable. Preserve the bad
                    #     file for forensics and RESTART this experiment cleanly from
                    #     turn 0 (fresh file) rather than crash/hang or write a gapped
                    #     dataset. run_simulation skips the checkpoint when this flag is set.
                    if self.output_data is None:
                        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                        bad = f"{self.output_statistics_file}.corrupt-{ts}"
                        print(f"⚠️  HDF5 output is CORRUPT ({e}).")
                        print(f"    Backing up to {os.path.basename(bad)} and restarting from turn 0.")
                        try:
                            os.rename(self.output_statistics_file, bad)
                        except Exception as me:
                            print(f"    (rename failed: {me}; removing corrupt file)")
                            os.remove(self.output_statistics_file)
                        self.h5_corrupt_restart = True
                        self.is_resumed = False
                        is_resume = False

            if not is_resume:
                # Fresh run (or post-corruption clean restart): start from an empty file.
                if os.path.exists(self.output_statistics_file):
                    try:
                        os.remove(self.output_statistics_file)
                    except Exception:
                        pass
                print(f"Rank 0: Creating master HDF5 file (mode='w'): {os.path.basename(self.output_statistics_file)}")
                self.output_data = _open_h5("w")

            # require_group: returns existing group on resume, creates on fresh run
            self._metadata      = self.output_data.require_group("metadata")
            self._inputs_group  = self.output_data.require_group("inputs")
            self._bunch         = self.output_data.require_group("bunch")
            self._slices        = self.output_data.require_group("slices")
            self._tunes         = self.output_data.require_group("tunes")
            self._moments_group = self.output_data.require_group("moments")
            self._phase_space   = self.output_data.require_group("phase_space")
            print(f"✓ HDF5 groups ready on Rank 0")
        else:
            # Workers (Ranks 1-7) hold None.
            # They will never call _write_statistics; they only send data via MPI.
            self.output_data = None
            self._metadata = self._inputs_group = self._bunch = None
            self._slices = self._tunes = self._moments_group = None
            self._phase_space = None

        # Final Barrier to ensure Rank 0 has finished file initialization
        comm.Barrier()
    
    @contextmanager
    def silence_worker(self):
        """Forcibly redirects stdout and stderr to devnull for workers."""
        if self.rank != 0:
            with open(os.devnull, 'w') as fnull:
                with redirect_stdout(fnull), redirect_stderr(fnull):
                    yield
        else:
            yield
                
    #@timeit
    def _set_line_param(self):
        """Modified MPI version: Rank 0 computes physics; all ranks build trackers."""
        # --- SILENCE WORKERS ---
        if self.rank != 0:
            import logging
            # Silence standard python logging
            logging.getLogger('xobjects').setLevel(logging.ERROR)
            logging.getLogger('xtrack').setLevel(logging.ERROR)
            # Some versions use a specific progress bar setting
            import xobjects as xo
            xo.context.progress_bar = False
        
        # --- Step 1: Load and Slice on Rank 0 ---
        line_dict = None
        if self.rank == 0:
            try:
                print(f'Rank 0: Loading and slicing lattice from {self.optics_file}...')
                line = xt.Line.from_json(self.optics_file)

                # v22: drive the lattice RF knobs from the run parameters so that lattice and
                # map origins share one RF system. The v26.1 lattice ships 50.1 MV at
                # harmonic_number * f_rev = 801.57 MHz (f_rev stale vs C), lag 180° (no U0
                # compensation), whereas the map uses the table (800 MHz, 64.25 MV).
                f_rev = line.particle_ref.beta0[0] * cons.c / self.C
                line.vars['f_rev'] = f_rev
                line.vars['harmonic_number'] = self.freq / f_rev
                line.vars['rf_voltage'] = self.Vtot / 1e6               # knob in MV
                line.vars['rf_lag'] = 0.5 - np.arcsin(min(self.U0 / self.Vtot, 1.0)) / (2 * np.pi)
                cav = line.get_elements_of_type(xt.Cavity)[1][0]
                print(f'   Lattice RF set from run parameters: f = {line[cav].frequency/1e6:.3f} MHz, '
                      f'V = {line[cav].voltage/1e6:.2f} MV, lag = {line[cav].lag:.3f}°')

                # Step 3 (Slicing) moved here inside Rank 0
                line.slice_thick_elements(slicing_strategies=[
                    xt.Strategy(slicing=xt.Teapot(2)),
                    xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Bend),
                    xt.Strategy(slicing=xt.Teapot(5), element_type=xt.Quadrupole),
                    xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Sextupole),
                ])

                line_dict = line.to_dict()
            except Exception as e:
                raise RuntimeError(f"❌ Failed to load/slice lattice on Rank 0: {e}")
            
        # --- Step 2: Broadcast Lattice to all ranks ---
        # line_dict = comm.bcast(line_dict, root=0)
        # self.line = xt.Line.from_dict(line_dict)
        # self.env = self.line.env
        
        # --- Step 2: Broadcast Lattice to all ranks ---
        line_dict = comm.bcast(line_dict, root=0)

        # To silence the internal Xsuite prints/progress bars on workers:
        if self.rank != 0:
            import os, sys
            # Temporarily hide worker output during the heavy dictionary loading
            _stdout = sys.stdout
            sys.stdout = open(os.devnull, 'w')

        try:
            # Wrap the noisy dictionary loading in the silencer
            with self.silence_worker():
                self.line = xt.Line.from_dict(line_dict)
                self.env = self.line.env
            if self.rank == 0:
                print(f"✓ Line successfully loaded on all {self.size} ranks.")   
        finally:
            if self.rank != 0:
                sys.stdout.close()
                sys.stdout = _stdout # Restore stdout for workers

        if self.rank == 0:
            print(f"✓ Done loading line from dict on all {self.size} ranks.")
        
        # --- Step 3: Reference Particle and Tracker (All Ranks) ---
        context = self.context2 if self.kernel != 'cpu' else self.context
        self.line.particle_ref = xp.Particles(mass0=self.mass, q0=self.q0, gamma0=self.gamma)
        self.line.build_tracker(_context=context)
        
        if self.rank == 0:
            print(f'✓ Tracker built successfully on {self.kernel.upper()}')

        # --- Step 4: Physics Analysis (Rank 0 ONLY) ---
        physics_params = {}
        if self.rank == 0:
            try:
                import xobjects as xo
                # FORCE a single-threaded CPU context for Twiss
                optics_context = xo.ContextCpu() # This avoids the OpenMP Twiss error
                
                # Temporary "clean" line for optics
                # We use the dict to ensure no multi-threaded context is attached yet
                line_for_twiss = xt.Line.from_dict(self.line.to_dict())
                line_for_twiss.particle_ref = self.line.particle_ref.copy()
                line_for_twiss.build_tracker(_context=optics_context)
                # Amplitude Detuning
                if self.detuning:
                    det_ = line_for_twiss.get_amplitude_detuning_coefficients(
                        nemitt_x=self.epsnx, nemitt_y=self.epsny, num_turns=500
                    )
                    physics_params.update({'det_xx': det_['det_xx'], 'det_yy': det_['det_yy'], 
                                         'det_xy': det_['det_xy'], 'det_yx': det_['det_yx']})
                
                # Radiation and Twiss
                line_for_twiss.configure_radiation(model='mean')
                tw = line_for_twiss.twiss(method="6d", eneloss_and_damping=True)
                
                # Extract basic twiss results
                physics_params.update({
                    'C': tw.s[-1], 'qx': tw.qx, 'qy': tw.qy, 'dqx': tw.dqx, 'dqy': tw.dqy,
                    'eneloss_turn': tw.eneloss_turn, 'bets0': tw.bets0
                })

                # Optimal Injection Point Logic
                df = tw.to_pandas()
                betax_0 = physics_params['C'] / (2 * np.pi * tw.qx)
                df['distance'] = abs(df.betx - betax_0)
                closest = df.nsmallest(10, 'distance')
                idx = closest.dx.idxmin()
                
                physics_params.update({
                    'index': idx, 'betax': closest.betx[idx], 'betay': closest.bety[idx],
                    'alphax': closest.alfx[idx], 'alphay': closest.alfy[idx],
                    'dx': closest.dx[idx] if self.dispersion else 0,
                    'dy': closest.dy[idx] if self.dispersion else 0,
                    'damping_constants': tw.damping_constants_turns,
                    'eq_gemitt': [tw.eq_gemitt_x, tw.eq_gemitt_y, tw.eq_gemitt_zeta]
                })

            except Exception as e:
                raise RuntimeError(f"❌ Physics analysis failed on Rank 0: {e}")

        # --- Step 5: Broadcast Physics Parameters to All Workers ---
        physics_params = comm.bcast(physics_params, root=0)

        # Assign values back to self for all ranks
        self.det_xx = physics_params.get('det_xx', 0)
        self.det_yy = physics_params.get('det_yy', 0)
        self.det_xy = physics_params.get('det_xy', 0)
        self.det_yx = physics_params.get('det_yx', 0)
        self.C, self.qx, self.qy = physics_params['C'], physics_params['qx'], physics_params['qy']
        self.dqx, self.dqy = physics_params['dqx'], physics_params['dqy']
        # Zero chromaticity override: dqx=dqy=0 for pure TMCI baseline without Landau damping
        if not self._inputs.get('chromaticity', 1):
            self.dqx, self.dqy = 0.0, 0.0
            if self.rank == 0:
                print(f"   Chromaticity zeroed (dqx=0, dqy=0) — pure TMCI baseline mode")
        self.eneloss_turn = physics_params['eneloss_turn']
        self.index = physics_params['index']
        self.betax, self.betay = physics_params['betax'], physics_params['betay']
        self.alphax, self.alphay = physics_params['alphax'], physics_params['alphay']
        self.dx, self.dy = physics_params['dx'], physics_params['dy']
        self.beta_s = physics_params['bets0']

        # Quantum Noise Configuration (All Ranks use shared params)
        dc = physics_params['damping_constants']
        eq = physics_params['eq_gemitt']
        self.damping_rate_emit_h, self.damping_rate_emit_v = 2*dc[0], 2*dc[1]
        self.damping_rate_emit_zeta = 2*dc[2]

        if self.gaussian_noise:
            # Re-calculate noise amplitudes locally using broadcasted twiss values
            self.gauss_noise_ampl_px = np.sqrt(2 * eq[0] * self.damping_rate_emit_h / self.betax)
            self.gauss_noise_ampl_py = np.sqrt(2 * eq[1] * self.damping_rate_emit_v / self.betay)
            self.gauss_noise_ampl_delta = np.sqrt(2 * eq[2] * self.damping_rate_emit_zeta / self.beta_s)
        else:
            self.gauss_noise_ampl_px = self.gauss_noise_ampl_py = self.gauss_noise_ampl_delta = 0

        if self.rank == 0:
            print('='*70)
            print(f'✅ Lattice parameter setup complete (Rank 0 Broadcasted to {self.size} ranks)')
            print(f'   Qx={self.qx:.4f}, Qy={self.qy:.4f}, C={self.C:.2f}m')
            print('='*70)
            
    # def _set_line_param(self):
    #     """Set up lattice parameters with comprehensive error handling"""

    #     # Step 1: Load lattice from JSON
    #     try:
    #         if self.rank == 0:
    #             print(f'Loading and slicing lattice on Rank 0...')
    #             line = xt.Line.from_json(self.optics_file)
    #             line.slice_thick_elements(slicing_strategies=[...]) # keep existing strategies
    #             line_dict = line.to_dict()
    #         else:
    #             line_dict = None
    #     except FileNotFoundError:
    #         raise RuntimeError(f"❌ Optics file not found: {self.optics_file}") from None
    #     except json.JSONDecodeError as e:
    #         raise RuntimeError(f"❌ Invalid JSON format in optics file: {self.optics_file}\n   Error: {e}") from e
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to load lattice from {self.optics_file}\n   Error: {e}") from e

    #     # Step 2: Create reference particle
    #     try:
    #         self.particle_ref = xp.Particles(mass0=self.mass, q0=self.q0, gamma0=self.gamma)
    #         self.line.particle_ref = self.particle_ref
    #         if self.rank == 0:
    #             print(f'✓ Reference particle created (gamma={self.gamma:.2f})')
    #     except ValueError as e:
    #         raise RuntimeError(f"❌ Invalid particle parameters: mass0={self.mass}, q0={self.q0}, gamma0={self.gamma}\n   Error: {e}") from e
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to create reference particle\n   Error: {e}") from e

    #     # Step 3: Slice thick elements
    #     try:
    #         if self.rank == 0:
    #             print('Slicing thick elements')
    #         self.line.slice_thick_elements(slicing_strategies=[
    #             xt.Strategy(slicing=xt.Teapot(2)),  # Default applied to all elements
    #             xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Bend),
    #             xt.Strategy(slicing=xt.Teapot(5), element_type=xt.Quadrupole),
    #             xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Sextupole),
    #         ])
    #         if self.rank == 0:
    #             print('✓ Element slicing complete')
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to slice lattice elements\n   Error: {e}") from e

    #     # Step 4: Build tracker
    #     try:
    #         if self.rank == 0:
    #             print('Building tracker')
    #         self.line.build_tracker()
    #         if self.rank == 0:
    #             print('✓ Tracker built successfully')
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to build tracker\n   Error: {e}") from e
    #     # Step 5: Get amplitude detuning coefficients
    #     if self.detuning == True:
    #         try:
    #             if self.rank == 0:
    #                 print('Extracting detuning coefficients')
    #             det_ = self.line.get_amplitude_detuning_coefficients(
    #                 nemitt_x=self.epsnx,
    #                 nemitt_y=self.epsny,
    #                 num_turns=500,
    #                 a0_sigmas=0.01,
    #                 a1_sigmas=0.1,
    #                 a2_sigmas=0.2
    #             )
    #             self.det_xx = det_['det_xx']
    #             self.det_yy = det_['det_yy']
    #             self.det_xy = det_['det_xy']
    #             self.det_yx = det_['det_yx']
    #             if self.rank == 0:
    #                 print(f'✓ Detuning coefficients: det_xx={self.det_xx:.2e}, det_yy={self.det_yy:.2e}')
    #         except KeyError as e:
    #             raise RuntimeError(f"❌ Missing key in detuning results: {e}") from e
    #         except Exception as e:
    #             raise RuntimeError(f"❌ Failed to calculate detuning coefficients\n   Error: {e}") from e
    #     else:
    #         self.det_xx = 0
    #         self.det_yy = 0
    #         self.det_xy = 0
    #         self.det_yx = 0

    #     # Step 6: Configure radiation
    #     try:
    #         if self.rank == 0:
    #             print('Configuring radiation')
    #         self.line.configure_radiation(model='mean')
    #         self.env = self.line.env
    #         if self.rank == 0:
    #             print('✓ Radiation configured (model=mean)')
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to configure radiation\n   Error: {e}") from e

    #     # Step 7: Calculate twiss parameters
    #     try:
    #         if self.rank == 0:
    #             print('Calculating twiss parameters')
    #         self.tw = self.line.twiss(method="6d", eneloss_and_damping=True)
    #         if self.rank == 0:
    #             print('✓ Twiss calculation complete')
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to calculate twiss parameters\n   Error: {e}\n   "
    #                          f"Check that the lattice is closed and stable") from e
    #     # Step 8: Process twiss results
    #     try:
    #         self.C = self.tw.s[-1]  # circumference
    #         self.qx = self.tw.qx  # horizontal tune
    #         self.qy = self.tw.qy  # vertical tune
    #         self.dqx = self.tw.dqx  # horizontal chromaticity
    #         self.dqy = self.tw.dqy  # vertical chromaticity
    #         self.eneloss_turn = self.tw.eneloss_turn
    #         if self.rank == 0:
    #             print(f'✓ Lattice parameters: C={self.C:.2f}m, Qx={self.qx:.4f}, Qy={self.qy:.4f}')
    #             print(f'  Energy loss/turn: {self.eneloss_turn:.3e} eV')
    #     except (AttributeError, IndexError) as e:
    #         raise RuntimeError(f"❌ Failed to extract basic twiss parameters\n   Error: {e}") from e

    #     # Step 9: Find optimal injection point
    #     try:
    #         df = self.tw.to_pandas()  # convert to pandas dataframe
    #         betax_0 = self.C / (2 * np.pi * self.tw.qx)  # betax from the tune

    #         # Find the 10 closest values to the betax_0
    #         df['distance'] = abs(df.betx - betax_0)
    #         closest = df.nsmallest(10, 'distance')
    #         closest = closest.drop('distance', axis=1)
    #         self.index = closest.dx.idxmin()

    #         self.betax = closest.betx[self.index]  # horizontal beta from the twiss
    #         self.betay = closest.bety[self.index]  # vertical beta from the twiss
    #         self.alphax = closest.alfx[self.index]  # horizontal alpha from the twiss
    #         self.alphay = closest.alfy[self.index]  # vertical alpha from the twiss
    #         self.gammax = (1.0 + self.alphax**2) / self.betax  # horizontal gamma from the twiss
    #         self.gammay = (1.0 + self.alphay**2) / self.betay  # vertical gamma from the twiss
    #         self.beta_s = self.tw.bets0

    #         if self.dispersion == True:
    #             self.dx = closest.dx[self.index]  # horizontal dispersion from the twiss
    #             self.dy = closest.dy[self.index]  # vertical dispersion from the twiss
    #         else:
    #             self.dx = 0
    #             self.dy = 0

    #         if self.rank == 0:
    #             print(f'✓ Injection point (index={self.index}): βx={self.betax:.2f}m, βy={self.betay:.2f}m')
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to process twiss data and find injection point\n   Error: {e}") from e

    #     # Step 10: Extract damping and quantum excitation parameters
    #     try:
    #         # Get synchrotron parameters
    #         self.damping_rate_emit_h = 2 * self.tw.damping_constants_turns[0]  # horizontal damping rate
    #         self.damping_rate_emit_v = 2 * self.tw.damping_constants_turns[1]  # vertical damping rate
    #         self.damping_rate_emit_zeta = 2 * self.tw.damping_constants_turns[2]  # longitudinal damping rate

    #         # Compute gaussian noise amplitudes to model quantum excitation
    #         if self.gaussian_noise == True:
    #             self.gauss_noise_ampl_px = 2 * np.sqrt(self.tw.eq_gemitt_x * self.damping_rate_emit_h / self.tw.betx[self.index])
    #             self.gauss_noise_ampl_x = 0
    #             self.gauss_noise_ampl_py = 2 * np.sqrt(self.tw.eq_gemitt_y * self.damping_rate_emit_h / self.tw.bety[self.index])
    #             self.gauss_noise_ampl_y = 0.
    #             self.gauss_noise_ampl_delta = 2 * np.sqrt(self.tw.eq_gemitt_zeta * self.damping_rate_emit_zeta / self.tw.bets0)
    #             if self.rank == 0:
    #                 print(f'✓ Gaussian noise configured for quantum excitation')

    #         if self.rank == 0:
    #             print(f'✓ Damping rates: τx={1/self.damping_rate_emit_h:.1f} turns, '
    #                   f'τy={1/self.damping_rate_emit_v:.1f} turns, '
    #                   f'τz={1/self.damping_rate_emit_zeta:.1f} turns')
    #     except (AttributeError, IndexError, KeyError) as e:
    #         raise RuntimeError(f"❌ Failed to extract damping/quantum excitation parameters\n   Error: {e}") from e
    #     except (ValueError, ZeroDivisionError) as e:
    #         raise RuntimeError(f"❌ Invalid values in damping/quantum excitation calculation\n   Error: {e}") from e

    #     if self.rank == 0:
    #         print('='*70)
    #         print('✅ Lattice parameter setup complete')
    #         print('='*70)
    
    #@timeit
    def _set_ramp(self):
        """
        Set up energy ramp with MPI synchronization.
        Ensures all ranks use the same energy and voltage program.
        """
        ramp_path = self.ramp_file
        ramp_data = None

        # Step 1 & 2: Load data on Rank 0 and Broadcast (or all read)
        # For small pickle files, all ranks reading is fine, but we'll use Rank 0 guards for prints.
        if not os.path.exists(ramp_path):
            raise RuntimeError(f"❌ Ramp file not found: {ramp_path}")

        try:
            if self.rank == 0:
                print(f'Loading energy ramp from {os.path.basename(ramp_path)}')
            
            with open(ramp_path, 'rb') as f:
                ramp_data = pickle.load(f)
            
            # Step 3: Extract and Validate (Data must be identical across ranks)
            t_s = list(ramp_data['turn']['time_ramp_s'])
            energy_ramp_eV = list(ramp_data['turn']['energy_ramp_eV'])
            V_ramp = list(ramp_data['turn']['voltage_ramp_V'])

            if self.rank == 0:
                print(f'✓ Ramp data loaded and validated ({len(t_s)} points)')
        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Failed to load/validate ramp: {e}")

        # Step 4: Create energy program on ALL ranks
        # The EnergyProgram handles the reference energy shift turn-by-turn
        try:
            self.energy_program = xt.EnergyProgram(
                t_s=t_s,
                kinetic_energy0=energy_ramp_eV
            )
        except Exception as e:
            raise RuntimeError(f"❌ Failed to create energy program: {e}")

        # Step 5: Apply ramp to lattice or map (ALL ranks must do this)
        try:
            active_line = self.line if self.origin == 'lattice' else self.line_map
            active_line.energy_program = self.energy_program
            
            # Setup the voltage function (PieceWiseLinear)
            active_line.functions['fun_v_rf'] = xt.FunctionPieceWiseLinear(x=t_s, y=V_ramp)
            
            # Link voltage to time
            # Using self.line.ref['t_turn_s'] ensures the voltage updates as turns progress
            voltage_expr = active_line.functions['fun_v_rf'](active_line.ref['t_turn_s'])

            if self.origin == 'lattice':
                # Get all cavity elements
                cavities_result = active_line.get_elements_of_type(xt.Cavity)[1]
                n_cavities = len(cavities_result)

                if n_cavities > 0:
                    for cavity in cavities_result:
                        active_line[cavity].voltage = voltage_expr / n_cavities
                active_line['t_turn_s'] = 0
                
                if self.rank == 0:
                    print(f'✓ RF ramp applied to {n_cavities} cavities')

            elif self.origin == 'map':
                # The values of _set_line_param are those of the injection energy.
                # Twiss with radiation of the V26.1 lattice, 20 to 45.6 GeV, gives to 1e-3:
                # energy loss E^4, damping per turn E^3, noise amplitudes E^2.5.
                ref = self.line.particle_ref
                energy = np.array(energy_ramp_eV) + ref.mass0
                scale = energy / float(ref.energy0[0])
                eneloss_arr = self.eneloss_turn * scale**4

                def follow(name, values):
                    active_line.functions[name] = xt.FunctionPieceWiseLinear(
                        x=t_s, y=list(values))
                    return active_line.functions[name](active_line.ref['t_turn_s'])

                # xtrack convention: energy_gain = V * sin(lag_rf * pi/180). The RF supplies
                # the energy loss and the energy gain of the turn.
                ratio = np.clip((eneloss_arr + np.gradient(energy)) / np.array(V_ramp), -1.0, 1.0)
                lag_rf_arr = 180.0 - np.rad2deg(np.arcsin(ratio))

                ring_map = self.env.elements['ring_map']
                ring_map.voltage_rf[0] = voltage_expr
                ring_map.lag_rf[0] = follow('fun_lag_rf', lag_rf_arr)
                ring_map.energy_increment = follow('fun_energy_increment', -eneloss_arr)
                for i, rate in ((0, self.damping_rate_emit_h),
                                (2, self.damping_rate_emit_v),
                                (5, self.damping_rate_emit_zeta)):
                    ring_map.damping_factors[i, i] = follow(f'fun_damping_{i}', 1 - rate * scale**3)
                for i, ampl in ((1, self.gauss_noise_ampl_px),
                                (3, self.gauss_noise_ampl_py),
                                (5, self.gauss_noise_ampl_delta)):
                    ring_map.gauss_noise_matrix[i, i] = follow(f'fun_noise_{i}', ampl * scale**2.5)
                active_line['t_turn_s'] = 0

                if self.rank == 0:
                    print(f'✓ RF, energy loss, damping and quantum noise follow the cycle on the map '
                          f'(V0={V_ramp[0]/1e6:.2f} MV, lag0={lag_rf_arr[0]:.4f}°)')

        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Error applying ramp to line: {e}")

        if self.rank == 0:
            print('='*70)
            print('✅ Energy ramp setup complete')
            print('='*70)
    # def _set_ramp(self):
    #     """Set up energy ramp with comprehensive error handling"""
    #     # Path to energy ramp file
    #     ramp_path = '_inputs/ramp_Z_overshoot_no_wigglers.pickle'

    #     # Step 1: Check file exists
    #     if not os.path.exists(ramp_path):
    #         raise RuntimeError(f"❌ Ramp file not found: {ramp_path}\n   "
    #                          f"Please ensure the ramp data file is in the _inputs directory")

    #     # Step 2: Load ramp data from pickle file
    #     try:
    #         if self.rank == 0:
    #             print(f'Loading energy ramp from {os.path.basename(ramp_path)}')
    #         with open(ramp_path, 'rb') as f:
    #             ramp_data = pickle.load(f)
    #         if self.rank == 0:
    #             print('✓ Ramp file loaded successfully')
    #     except pickle.UnpicklingError as e:
    #         raise RuntimeError(f"❌ Corrupted pickle file: {ramp_path}\n   Error: {e}") from e
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to load ramp file: {ramp_path}\n   Error: {e}") from e

    #     # Step 3: Validate ramp data structure
    #     try:
    #         if 'turn' not in ramp_data:
    #             raise KeyError("'turn' key not found in ramp data")

    #         required_keys = ['time_ramp_s', 'energy_ramp_eV', 'voltage_ramp_V']
    #         missing_keys = [key for key in required_keys if key not in ramp_data['turn']]
    #         if missing_keys:
    #             raise KeyError(f"Missing required keys in ramp data: {missing_keys}")

    #         t_s = list(ramp_data['turn']['time_ramp_s'])
    #         energy_ramp_eV = list(ramp_data['turn']['energy_ramp_eV'])
    #         V_ramp = list(ramp_data['turn']['voltage_ramp_V'])

    #         # Validate array lengths match
    #         if not (len(t_s) == len(energy_ramp_eV) == len(V_ramp)):
    #             raise ValueError(f"Ramp array lengths don't match: "
    #                            f"time={len(t_s)}, energy={len(energy_ramp_eV)}, voltage={len(V_ramp)}")

    #         if len(t_s) == 0:
    #             raise ValueError("Ramp data arrays are empty")

    #         if self.rank == 0:
    #             print(f'✓ Ramp data validated: {len(t_s)} time points')
    #     except KeyError as e:
    #         raise RuntimeError(f"❌ Invalid ramp data structure: {e}") from e
    #     except (TypeError, ValueError) as e:
    #         raise RuntimeError(f"❌ Invalid ramp data values: {e}") from e

    #     # Step 4: Create energy program
    #     try:
    #         self.energy_program = xt.EnergyProgram(
    #             t_s=t_s,
    #             kinetic_energy0=energy_ramp_eV
    #         )
    #         if self.rank == 0:
    #             print('✓ Energy program created')
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to create energy program\n   Error: {e}") from e
    #     # Step 5: Apply ramp to lattice or map
    #     try:
    #         if self.origin == 'lattice':
    #             self.line.energy_program = self.energy_program
    #             cavities_result = self.line.get_elements_of_type(xt.Cavity)[1]
    #             n_cavities = len(cavities_result)

    #             if n_cavities == 0:
    #                 if self.rank == 0:
    #                     print("⚠️  Warning: No cavity elements found in the lattice")
    #             else:
    #                 self.line.functions['fun_v_rf'] = xt.FunctionPieceWiseLinear(x=t_s, y=V_ramp)
    #                 voltage = self.line.functions['fun_v_rf'](self.line.ref['t_turn_s'])

    #                 for cavity in cavities_result:
    #                     self.line[cavity].voltage = voltage / n_cavities

    #                 if self.rank == 0:
    #                     print(f'✓ RF voltage ramp applied to {n_cavities} cavities')

    #             self.line['t_turn_s'] = 0

    #         elif self.origin == 'map':
    #             self.line_map.energy_program = self.energy_program
    #             self.line_map.functions['fun_v_rf'] = xt.FunctionPieceWiseLinear(x=t_s, y=V_ramp)
    #             voltage = self.line_map.functions['fun_v_rf'](self.line_map.ref['t_turn_s'])
    #             self.env.elements['ring_map'].voltage_rf[0] = voltage
    #             self.line_map['t_turn_s'] = 0

    #             if self.rank == 0:
    #                 print('✓ RF voltage ramp applied to map')

    #     except KeyError as e:
    #         raise RuntimeError(f"❌ Failed to access lattice element: {e}") from e
    #     except (AttributeError, IndexError) as e:
    #         raise RuntimeError(f"❌ Invalid lattice structure for ramp application\n   Error: {e}") from e
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to apply energy ramp\n   Error: {e}") from e

    #     if self.rank == 0:
    #         print('='*70)
    #         print('✅ Energy ramp setup complete')
    #         print('='*70)
    
    #@timeit
    def _set_map(self):
        """
        Modified for MPI: Every rank builds the LineSegmentMap locally.
        Since parameters (qx, betax, etc.) were already broadcasted in _set_line_param,
        all ranks will create identical maps.
        """
        if self.origin == 'map':
            if self.rank == 0:
                print("Constructing LineSegmentMap on all ranks...")

            try:
                # 1. Create the Map segment
                # All variables like self.C, self.qx, etc. are already synced!
                self.map = xt.LineSegmentMap(
                    length=self.C,
                    qx=self.qx,
                    qy=self.qy,
                    dqx=self.dqx,
                    dqy=self.dqy,
                    momentum_compaction_factor=self.alpha,
                    betx=self.betax,
                    bety=self.betay,
                    alfx=self.alphax,
                    alfy=self.alphay,
                    dx=self.dx,
                    dy=self.dy,
                    det_xx=self.det_xx,
                    det_xy=self.det_xy,
                    det_yx=self.det_yx,
                    det_yy=self.det_yy,
                    damping_rate_x=self.damping_rate_emit_h,
                    damping_rate_y=self.damping_rate_emit_v,
                    damping_rate_zeta=0,
                    # Note: We use dc[2] logic from _set_line_param 
                    damping_rate_pzeta=self.damping_rate_emit_zeta, 
                    gauss_noise_ampl_px=self.gauss_noise_ampl_px,
                    gauss_noise_ampl_py=self.gauss_noise_ampl_py,
                    gauss_noise_ampl_pzeta=self.gauss_noise_ampl_delta,
                    energy_increment=-1 * self.eneloss_turn,
                    longitudinal_mode='nonlinear',
                    voltage_rf=[self.Vtot],
                    frequency_rf=[self.freq],
                    lag_rf=[180 - np.rad2deg(np.arcsin(self.eneloss_turn/self.Vtot))],
                )

                # 2. Environment Management
                # Each rank manages its own local Environment/Line
                ring_map_no_excit = self.map.copy()
                self.env.elements['ring_map'] = self.map
                ring_map_no_excit.gauss_noise_matrix = 0
                
                self.lring = xt.Line(elements=[ring_map_no_excit])
                self.lring._needs_rng = True
                self.lring.particle_ref = self.line.particle_ref.copy()
                
                # Twiss and Trajectory Correction (Local to each rank)
                self.lring.correct_trajectory(twiss_table=self.lring.twiss4d())
                
                # 3. Final Line Definition
                self.line_map = self.env.new_line(name='line_map', components=['ring_map'])
                self.line_map.particle_ref = self.line.particle_ref.copy()

                # Build the tracker for the map on the appropriate hardware context
                context = self.context2 if self.kernel != 'cpu' else self.context
                self.line_map.build_tracker(_context=context)

                if self.rank == 0:
                    print("✓ LineSegmentMap created and tracker built successfully.")

            except Exception as e:
                print(f"❌ Error in _set_map on Rank {self.rank}: {e}")
                raise RuntimeError(f"Map construction failed: {e}")

        # Ensure all ranks finished building their map trackers before returning
        comm.Barrier()
        
    # def _set_map(self):
    #     if self.origin == 'map':
    #         self.map =  xt.LineSegmentMap(
    #                     length=self.C,
    #                     qx=self.qx,
    #                     qy=self.qy,
    #                     dqx=self.dqx,
    #                     dqy=self.dqy,
    #                     momentum_compaction_factor=self.alpha,
    #                     betx=self.betax,
    #                     bety=self.betay,
    #                     alfx=self.alphax,
    #                     alfy=self.alphay,
    #                     dx = self.dx,
    #                     dy = self.dy,
    #                     det_xx=self.det_xx,
    #                     det_xy=self.det_xy,
    #                     det_yx=self.det_yx,
    #                     det_yy=self.det_yy,  
    #                     damping_rate_x=  self.damping_rate_emit_h,
    #                     damping_rate_y=  self.damping_rate_emit_v,
    #                     # In longitudinal all damping goes on the momentum
    #                     damping_rate_zeta=0,
    #                     damping_rate_pzeta=2 * self.tw.damping_constants_turns[2],
    #                     gauss_noise_ampl_px=self.gauss_noise_ampl_px,
    #                     gauss_noise_ampl_py=self.gauss_noise_ampl_py,
    #                     gauss_noise_ampl_pzeta=self.gauss_noise_ampl_delta,
    #                     energy_increment           = -1 * self.eneloss_turn,#M.U0,
    #                     longitudinal_mode          = 'nonlinear', # needs to be commented for 4D tracking + uncomment betas/qs
    #                     voltage_rf                 = [self.Vtot], # needs to be commented for 4D tracking + uncomment betas/qs
    #                     frequency_rf               = [self.freq], # needs to be commented for 4D tracking + uncomment betas/qs
    #                     lag_rf                     = [180 - np.rad2deg(np.arcsin(self.eneloss_turn/self.Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
    #                 )
            
    #         ring_map_no_excit = self.map.copy()
    #         self.env.elements['ring_map'] = self.map
    #         ring_map_no_excit.gauss_noise_matrix = 0
    #         self.lring = xt.Line(elements=[ring_map_no_excit])
    #         self.lring._needs_rng = True
    #         self.lring.particle_ref = self.particle_ref.copy()
    #         tw_check = self.lring.twiss()
    #         self.lring.correct_trajectory(twiss_table=self.lring.twiss4d())
    #         self.line_map = self.env.new_line(name='line_map', components=['ring_map'])
    #         self.line_map.particle_ref = self.particle_ref
 
            
    #@timeit
    def _set_ibs(self):
        """
        Set up intrabeam scattering for MPI.
        Ensures the communicator is passed for rank-to-rank growth rate calculation.
        """
        if not self.ibs:
            if self.rank == 0:
                print('No intrabeam scattering')
            return

        # adapt if IBS calculations and MPI reductions require CPU context
        tracking_context = self.context2 

        try:
            # --- Step 1: Lattice Mode IBS ---
            self.line.build_tracker(_context=tracking_context)
            
            # Initialize the kick WITHOUT 'communicator' in the constructor
            ibs_kick = make_kick(self.ibs_formalism, self.n_slices_ibs)

            # FAITHFUL MPI ATTACHMENT: Set property after initialization
            if self.size > 1:
                ibs_kick.communicator = comm

            self.line.configure_radiation(model=None)
            self.line.configure_intrabeam_scattering(
                element=ibs_kick,
                name="ibskick",
                index=self.index,
                update_every=1
            )
            # Re-enable radiation
            self.line.configure_radiation(model='quantum')

            if self.rank == 0:
                print(f'✓ IBS configured with lattice (formalism: {self.ibs_formalism})')

            # --- Step 2: Map Mode IBS ---
            if self.origin == 'map':
                # The map holds the kick configured above: only that one has the lattice Twiss.
                self.line_map.discard_tracker()
                self.line_map.append('ibskick')

                self.line_map.particle_ref = self.line.particle_ref.copy()
                
                # Build map tracker
                self.line_map.build_tracker(_context=tracking_context)

                if self.rank == 0:
                    print(f'✓ IBS kick applied to map on {tracking_context.__class__.__name__}')

        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Failed to configure IBS: {e}")

        # --- Step 3: Finalize and RNG ---
        if self.origin == 'map':
            try:
                # Important: Collective elements often need RNG for the kicks
                self.line_map.configure_tracker(_context=tracking_context)
                if not hasattr(self.line_map, 'xt_rng'):
                    self.line_map.build_kernels() # Ensure RNG is initialized
            except Exception as e:
                if self.rank == 0: print(f"⚠️ Note on RNG: {e}")

    #@timeit
    def _set_space_charge(self):
        """
        Install frozen BiGaussian space charge on the lattice line (v62, new).
        Distributes num_spacecharge_interactions SpaceChargeBiGaussian elements
        around the ring using local Twiss optics. Requires origin='lattice'.
        MPI: all ranks install identical SC elements (each rank holds its own line replica).
        Must be called after _set_ibs() so the line is fully configured before the final
        tracker rebuild here.
        """
        if not self.space_charge:
            if self.rank == 0:
                print('No space charge')
            return

        if self.origin != 'lattice':
            raise ValueError(
                "space_charge=True requires origin='lattice'. "
                "Frozen SC elements need the full ring for kick distribution; "
                "LineSegmentMap (origin='map') is incompatible."
            )

        try:
            # install_spacecharge_frozen uses uniformly-spaced s positions and splits
            # drifts at those positions to insert SC elements. Some Teapot inter-slice
            # drifts are ~0 length; a split there produces a negative sub-drift and
            # raises AssertionError. Fix: place SC elements at midpoints of long drifts
            # (> 1 mm) only, using the s_spacecharge parameter.
            s_sc = self._safe_sc_positions(self.num_spacecharge_interactions,
                                           min_drift_length=1e-3)
            n_actual = len(s_sc)
            if self.rank == 0 and n_actual != self.num_spacecharge_interactions:
                print(f'  SC: requested {self.num_spacecharge_interactions} positions, '
                      f'using {n_actual} (limited by available long drifts)')

            lprofile = xf.LongitudinalProfileQGaussian(
                number_of_particles=self.Np,
                sigma_z=self.sigmaz,
                z0=0.,
                q_parameter=1.
            )

            # All ranks install identical SC elements; silence workers' internal Twiss output
            with self.silence_worker():
                xf.install_spacecharge_frozen(
                    line=self.line,
                    longitudinal_profile=lprofile,
                    nemitt_x=self.epsnx,
                    nemitt_y=self.epsny,
                    sigma_z=self.sigmaz,
                    s_spacecharge=s_sc
                )

            # Rebuild tracker with SC elements in place
            context = self.context2 if self.kernel != 'cpu' else self.context
            self.line.build_tracker(_context=context)

            comm.Barrier()

            if self.rank == 0:
                print(f'✓ Frozen BiGaussian space charge installed ({n_actual} interactions, safe positions)')

        except Exception as e:
            raise RuntimeError(f'❌ [Rank {self.rank}] Failed to configure space charge: {e}') from e

    def _safe_sc_positions(self, n_target, min_drift_length=1e-3):
        """
        Return n_target s-positions for SC element insertion, placed at midpoints
        of Drift elements with length >= min_drift_length. This avoids the
        AssertionError from install_spacecharge_frozen when it tries to split a
        near-zero-length Teapot inter-slice drift.
        Returns approximately n_target positions spaced uniformly among safe drifts.
        """
        s_starts = np.array(self.line.get_s_elements())
        safe_mids = []
        for i, (name, el) in enumerate(zip(self.line.element_names, self.line.elements)):
            if isinstance(el, xt.Drift) and el.length >= min_drift_length:
                safe_mids.append(float(s_starts[i] + el.length / 2.0))

        if len(safe_mids) == 0:
            raise RuntimeError('No drifts longer than min_drift_length found — cannot place SC elements')

        safe_mids = sorted(safe_mids)
        n_safe = len(safe_mids)

        # Exclude positions within 1m of ring end to avoid boundary indexing issues
        C = self.line.get_length()
        safe_mids = [s for s in safe_mids if s < C - 1.0]
        n_safe = len(safe_mids)

        if n_safe == 0:
            raise RuntimeError('No safe drift positions found after boundary filtering')

        if n_safe <= n_target:
            return np.array(safe_mids)  # use all available safe positions

        # Select n_target positions distributed uniformly across safe_mids
        indices = np.round(np.linspace(0, n_safe - 1, n_target)).astype(int)
        return np.array([safe_mids[i] for i in indices])

    # def _set_ibs(self):
    #     """
    #     Set up intrabeam scattering for MPI.
    #     Ensures the communicator is passed for rank-to-rank growth rate calculation.
    #     """
    #     if not self.ibs:
    #         if self.rank == 0:
    #             print('No intrabeam scattering')
    #         return

    #     # IBS calculations and MPI reductions require CPU context
    #     tracking_context = self.context 

    #     try:
    #         # --- Step 1: Lattice Mode IBS ---
    #         # We rebuild the tracker on CPU to ensure IBS/MPI safety
    #         self.line.build_tracker(_context=tracking_context)
            
    #         # Initialize the kick with the MPI communicator
    #         # xfields uses the communicator to synchronize bunch properties
    #         if self.ibs_formalism == 'kinetic':
    #             ibs_kick = xf.IBSKineticKick(
    #                 num_slices=self.n_slices_ibs,
    #                 communicator=comm  # <--- CRITICAL FOR MPI
    #             )
    #         else:
    #             ibs_kick = xf.IBSAnalyticalKick(
    #                 formalism=self.ibs_formalism,
    #                 num_slices=self.n_slices_ibs,
    #                 communicator=comm  # <--- CRITICAL FOR MPI
    #             )

    #         self.line.configure_radiation(model=None)
    #         self.line.configure_intrabeam_scattering(
    #             element=ibs_kick,
    #             name="ibskick",
    #             index=self.index,
    #             update_every=1
    #         )
    #         # Re-enable radiation (mean or quantum as per your setup)
    #         self.line.configure_radiation(model='quantum')

    #         if self.rank == 0:
    #             print(f'✓ IBS configured with lattice (formalism: {self.ibs_formalism})')

    #         # --- Step 2: Map Mode IBS ---
    #         if self.origin == 'map':
    #             # Re-initialize a fresh kick for the map to avoid state conflicts
    #             if self.ibs_formalism == 'kinetic':
    #                 ibs_kick_map = xf.IBSKineticKick(
    #                     num_slices=self.n_slices_ibs,
    #                     communicator=comm
    #                 )
    #             else:
    #                 ibs_kick_map = xf.IBSAnalyticalKick(
    #                     formalism=self.ibs_formalism,
    #                     num_slices=self.n_slices_ibs,
    #                     communicator=comm
    #                 )

    #             self.line_map.discard_tracker()
    #             self.line_map.append('ibskick_map', ibs_kick_map)
                
    #             # Ensure map has the reference particle from the main line
    #             self.line_map.particle_ref = self.line.particle_ref.copy()
                
    #             # Build map tracker on CPU
    #             self.line_map.build_tracker(_context=tracking_context)

    #             if self.rank == 0:
    #                 print(f'✓ IBS kick applied to map on {tracking_context.__class__.__name__}')

    #     except Exception as e:
    #         raise RuntimeError(f"❌ [Rank {self.rank}] Failed to configure IBS: {e}")

    #     # --- Step 3: Finalize and RNG ---
    #     if self.origin == 'map':
    #         try:
    #             # Use the reference particle already attached to the line
    #             self.line_map._needs_rng = True
    #         except Exception as e:
    #             raise RuntimeError(f"❌ Failed to finalize map configuration: {e}")
    # def _set_ibs(self):
    #     """Set up intrabeam scattering with error handling"""
    #     if self.ibs == True:
    #         try:
    #             # Step 1: Build tracker and disable radiation temporarily
    #             self.line.build_tracker()
    #             ibs_kick = xf.IBSKineticKick(num_slices=self.n_slices_ibs)
    #             self.line.configure_radiation(model=None)

    #             # Step 2: Configure IBS
    #             self.line.configure_intrabeam_scattering(
    #                 element=ibs_kick,
    #                 name="ibskick",
    #                 index=self.index,
    #                 update_every=1)
    #             self.line.configure_radiation(model='quantum')

    #             if self.rank == 0:
    #                 print(f'✓ IBS configured with lattice (formalism: {self.ibs_formalism})')

    #         except AttributeError as e:
    #             raise RuntimeError(f"❌ Failed to configure IBS: lattice not initialized\n   Error: {e}") from e
    #         except Exception as e:
    #             raise RuntimeError(f"❌ Failed to configure intrabeam scattering\n   Error: {e}") from e

    #         # Step 3: Apply IBS to map if needed
    #         try:
    #             if self.ibs_formalism == 'nagaitsev':
    #                 ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=self.n_slices_ibs)
    #             elif self.ibs_formalism == 'kinetic':
    #                 ibs_kick = xf.IBSKineticKick(num_slices=self.n_slices_ibs)

    #             if self.origin == 'map':
    #                 self.line_map.discard_tracker()
    #                 self.line_map.append('ibskick_map', ibs_kick)
    #                 self.line_map.build_tracker()

    #                 if self.rank == 0:
    #                     print('✓ IBS kick applied to map')

    #         except Exception as e:
    #             raise RuntimeError(f"❌ Failed to apply IBS kick to map\n   Error: {e}") from e

    #     else:
    #         if self.rank == 0:
    #             print('No intrabeam scattering')

    #     # Step 4: Finalize map configuration
    #     if self.origin == 'map':
    #         try:
    #             self.line_map.particle_ref = self.particle_ref.copy()
    #             self.line_map._needs_rng = True
    #         except Exception as e:
    #             raise RuntimeError(f"❌ Failed to finalize map configuration\n   Error: {e}") from e
    
    #@timeit
    def _set_bunch(self):
        """
        Modified for MPI: Rank 0 generates the full bunch and broadcasts it.
        This ensures all ranks start with an identical global distribution.
        """
        if self.rank == 0:
            print(f'Horizontal emittance: {self.epsnx} m')
            print(f'Vertical emittance: {self.epsny} m')

        # Step 1: Generate particles on Rank 0
        if self.rank == 0:
            try:
                # 1.1 Generate random distributions locally
                rng = np.random   # seeded in _initialize from the run seed
                x_norm = rng.randn(self.n_macroparticles)
                px_norm = rng.randn(self.n_macroparticles)
                y_norm = rng.randn(self.n_macroparticles)
                py_norm = rng.randn(self.n_macroparticles)
                zeta = self.sigmaz * (rng.randn(self.n_macroparticles))
                delta = self.sigmae * (rng.randn(self.n_macroparticles))

                # 1.2 Select line for generation
                gen_line = self.lring if (self.origin == 'map' and hasattr(self, 'lring')) else self.line
                
                # 1.3 Generate matched or unmatched bunch
                if self.bunch == 'matched':
                    self.particles = xp.generate_matched_gaussian_bunch(
                        num_particles=self.n_macroparticles,
                        nemitt_x=self.epsnx,
                        nemitt_y=self.epsny,
                        sigma_z=self.sigmaz,
                        total_intensity_particles=self.Np,
                        line=gen_line,
                        _context=self.context, # Always generate on CPU for broadcasting
                    )
                else:
                    self.particles = gen_line.build_particles(
                        _context=self.context,
                        particle_ref=gen_line.particle_ref,
                        zeta=zeta, delta=delta,
                        x_norm=x_norm, px_norm=px_norm,
                        y_norm=y_norm, py_norm=py_norm,
                        nemitt_x=self.epsnx, nemitt_y=self.epsny,
                        weight=self.Np / self.n_macroparticles
                    )

                # 1.4 Longitudinal jitter: coherent zeta offset = A * sigma_z
                if self.jitter_l or self.jitter:
                    amp = self.jitter_l_amplitude if self.jitter_l_amplitude else self.jitter_amplitude
                    self.particles.zeta += amp * np.std(self.particles.zeta)
                # 1.5 Transverse jitter (v62): coherent x/y offset = A * sigma_x/y
                if self.jitter_t:
                    self.particles.x += self.jitter_t_amplitude * np.std(self.particles.x)
                    self.particles.y += self.jitter_t_amplitude * np.std(self.particles.y)

            except Exception as e:
                raise RuntimeError(f"❌ Failed to generate bunch on Rank 0: {e}")
        else:
            self.particles = None

        # --- STEP 2: Broadcast the Bunch ---
        # Note: We broadcast the particle dictionary/state
        if self.rank == 0:
            part_dict = self.particles.to_dict()
        else:
            part_dict = None

        part_dict = comm.bcast(part_dict, root=0)

        # Workers rebuild the full bunch object
        if self.rank != 0:
            self.particles = xp.Particles.from_dict(part_dict, _context=self.context)

        # --- STEP 3: Initial Visualization (Rank 0 ONLY) ---
        if self.rank == 0:
            try:
                os.makedirs(os.path.join(self.fig_directory, "phase_space"), exist_ok=True)
                plot = xplt.PhaseSpacePlot(self.particles)
                plot.fig.suptitle("Initial Particle Distribution")
                plot_file = os.path.join(self.fig_directory, "phase_space/initial_distribution.png")
                plt.tight_layout()
                plt.savefig(plot_file, dpi=300, bbox_inches='tight')
                plt.close()
                print(f'✓ Initial bunch synchronized and plot saved.')
            except Exception as e:
                print(f"⚠️ Warning: Plotting failed: {e}")

        comm.Barrier()
    # def _set_bunch(self):
    #     """Generate particle bunch with error handling"""
    #     if self.rank == 0:
    #         print(f'horizontal emittance: {self.epsnx} m')
    #         print(f'vertical emittance: {self.epsny} m')

    #     # Step 1: Generate random distributions
    #     try:
    #         rng = np.random.RandomState(42)
    #         x_norm = rng.randn(self.n_macroparticles)
    #         px_norm = rng.randn(self.n_macroparticles)
    #         y_norm = rng.randn(self.n_macroparticles)
    #         py_norm = rng.randn(self.n_macroparticles)
    #         zeta = self.sigmaz * (rng.randn(self.n_macroparticles))
    #         delta = self.sigmae * (rng.randn(self.n_macroparticles))
    #     except (ValueError, MemoryError) as e:
    #         raise RuntimeError(f"❌ Failed to generate random particle distributions\n   "
    #                          f"n_macroparticles={self.n_macroparticles}\n   Error: {e}") from e

    #     # Step 2: Generate particles (matched or unmatched)
    #     try:
    #         if self.bunch == 'matched':
    #             if self.origin == 'map':
    #                 self.particles = xp.generate_matched_gaussian_bunch(
    #                     num_particles=self.n_macroparticles,
    #                     nemitt_x=self.epsnx,
    #                     nemitt_y=self.epsny,
    #                     sigma_z=self.sigmaz,
    #                     total_intensity_particles=self.Np,
    #                     line=self.lring,
    #                     _context=self.context,
    #                 )
    #             elif self.origin == 'lattice':
    #                 self.particles = xp.generate_matched_gaussian_bunch(
    #                     num_particles=self.n_macroparticles,
    #                     nemitt_x=self.epsnx,
    #                     nemitt_y=self.epsny,
    #                     sigma_z=self.sigmaz,
    #                     total_intensity_particles=self.Np,
    #                     line=self.line,
    #                     _context=self.context,
    #                 )
    #             if self.rank == 0:
    #                 print('✓ Matched Gaussian bunch generated')
    #         else:
    #             if self.origin == 'map':
    #                 self.particles = self.lring.build_particles(
    #                     _context=self.context,
    #                     _buffer=None,
    #                     _offset=None,
    #                     particle_ref=self.particle_ref,
    #                     zeta=zeta,
    #                     delta=delta,
    #                     x_norm=x_norm,
    #                     px_norm=px_norm,
    #                     y_norm=y_norm,
    #                     py_norm=py_norm,
    #                     nemitt_x=self.epsnx,
    #                     nemitt_y=self.epsny,
    #                     weight=self.Np / self.n_macroparticles)
    #             elif self.origin == 'lattice':
    #                 self.particles = self.line.build_particles(
    #                     _context=self.context,
    #                     _buffer=None,
    #                     _offset=None,
    #                     particle_ref=self.particle_ref,
    #                     zeta=zeta,
    #                     delta=delta,
    #                     x_norm=x_norm,
    #                     px_norm=px_norm,
    #                     y_norm=y_norm,
    #                     py_norm=py_norm,
    #                     nemitt_x=self.epsnx,
    #                     nemitt_y=self.epsny,
    #                     weight=self.Np / self.n_macroparticles)
    #             if self.rank == 0:
    #                 print('✓ Unmatched bunch generated')
    #     except AttributeError as e:
    #         raise RuntimeError(f"❌ Failed to generate bunch: lattice not properly initialized\n   Error: {e}") from e
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to generate particle bunch\n   Error: {e}") from e

    #     # Step 3: Apply jitter if requested
    #     if self.jitter == True:
    #         try:
    #             self.particles.x += np.std(self.particles.x)
    #             self.particles.y += np.std(self.particles.y)
    #             if self.rank == 0:
    #                 print('✓ Jitter applied to particle coordinates')
    #         except Exception as e:
    #             raise RuntimeError(f"❌ Failed to apply jitter\n   Error: {e}") from e

    #     # Step 4: Create phase space plot
    #     try:
    #         plot = xplt.PhaseSpacePlot(self.particles)
    #         plot.fig.suptitle("initial particles distribution")
    #         plot_file = f"{self.fig_directory}phase_space/initial distribution.png"
    #         os.makedirs(os.path.dirname(plot_file), exist_ok=True)
    #         plt.tight_layout()
    #         plt.savefig(plot_file, dpi=300, bbox_inches='tight')
    #         plt.close()
    #         if self.rank == 0:
    #             print(f'✓ Phase space plot saved: {os.path.basename(plot_file)}')
    #     except Exception as e:
    #         # Non-critical error - just warn
    #         if self.rank == 0:
    #             print(f"⚠️  Warning: Failed to create phase space plot: {e}")
        
    #@timeit
    def _set_wake(self):
        """Set up wake field with MPI-aware collective communication"""
        # Step 1: Calculate slicing strategy (Must be identical on all ranks)
        # We find the global min/max by reducing across all ranks
        local_min_z = np.min(self.particles.zeta) if self.particles._num_active_particles > 0 else 999
        local_max_z = np.max(self.particles.zeta) if self.particles._num_active_particles > 0 else -999
        
        # Physics requirement: Slicing must cover the ENTIRE bunch across all ranks
        global_min_z = comm.allreduce(local_min_z, op=MPI.MIN)
        global_max_z = comm.allreduce(local_max_z, op=MPI.MAX)

        if self.slicing_mode == 'from_first_to_last_particles':
            self.initial_cut_tail_z = global_min_z
            self.initial_cut_head_z = global_max_z
        elif self.slicing_mode == 'fixed_cuts':
            z_range = global_max_z - global_min_z
            self.initial_cut_tail_z = global_min_z - 0.5 * z_range
            self.initial_cut_head_z = global_max_z + 0.5 * z_range

        if self.wake:
            temp_file = None
            try:
                # Rank 0 handles the file I/O
                if self.rank == 0:
                    if not os.path.exists(self.wakefile):
                        raise FileNotFoundError(f"Wake file not found: {self.wakefile}")
                    print(f'Loading wake field from {os.path.basename(self.wakefile)}')
                    T = ascii.read(self.wakefile)
                    
                    # Unique temp file per process: a fixed name in the shared code/ directory
                    # let concurrent jobs delete or overwrite each other's wake (v22 fix).
                    fd, temp_file = tempfile.mkstemp(prefix='temp_wake_', suffix='.txt')
                    with os.fdopen(fd, 'w') as fh:   # write through the exclusive fd (no reopen by name)
                        np.savetxt(fh, np.transpose(np.array(T)))
                    wake_df = xw.read_headtail_file(temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"])
                    # File is in V/pC/m; read_headtail_file assumes V/pC/mm (×1e15).
                    # Correct the 1000× overestimate on transverse columns only.
                    wake_df["dipole_x"] *= 1e-3
                    wake_df["dipole_y"] *= 1e-3
                else:
                    wake_df = None

                # Broadcast the wake data table
                wake_df = comm.bcast(wake_df, root=0)

                # Step 5: Create the Collective Wake object
                # We pass the communicator here if the constructor supports it, 
                # or attach it to the component.
                wf_xw = xw.WakeFromTable(wake_df, ["longitudinal", "dipole_x", "dipole_y"])
                
                # --- FAITHFUL MPI ATTACHMENT ---
                # Newer Xsuite/Xfields uses a component-based approach for MPI.
                # We set the communicator on the component before configuring.
                if self.size > 1:
                    wf_xw.communicator = comm 

                wf_xw.configure_for_tracking(
                    zeta_range=(self.initial_cut_tail_z, self.initial_cut_head_z),
                    num_slices=self.n_slices_wake
                )

                # Step 6: Apply to active lines
                target_lines = []
                if self.origin == 'map': target_lines.append(self.line_map)
                elif self.origin == 'lattice': target_lines.append(self.line)

                for l in target_lines:
                    l.discard_tracker()
                    l.append_element(wf_xw, 'wake_field')
                    # Build tracker with the correct context
                    context = self.context2 if self.kernel != 'cpu' else self.context
                    
                    # IMPORTANT: For collective elements in MPI, the tracker must know 
                    # it is collective to trigger the MPI buffers.
                    l.build_tracker(_context=context)
                    # l.iscollective = True 

                if self.rank == 0:
                    print(f'✓ Wake field configured with MPI ({self.n_slices_wake} slices)')

            finally:
                if self.rank == 0 and temp_file and os.path.exists(temp_file):
                    os.remove(temp_file)
        else:
            if self.rank == 0: print('No wake field')
    # def _set_wake(self):
    #     """Set up wake field with MPI-aware collective communication"""
    #     # Step 1: Calculate slicing strategy (Must be identical on all ranks)
    #     try:
    #         # self.particles is already synchronized across all ranks from _set_bunch
    #         if self.slicing_mode == 'from_first_to_last_particles':
    #             self.initial_cut_tail_z = np.min(self.particles.zeta)
    #             self.initial_cut_head_z = np.max(self.particles.zeta)
    #         elif self.slicing_mode == 'fixed_cuts':
    #             z_range = np.max(self.particles.zeta) - np.min(self.particles.zeta)
    #             self.initial_cut_tail_z = np.min(self.particles.zeta) - 0.5 * z_range
    #             self.initial_cut_head_z = np.max(self.particles.zeta) + 0.5 * z_range
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Slicing range error: {e}")

    #     if self.wake:
    #         temp_file = None
    #         try:
    #             # Rank 0 handles the file I/O
    #             if self.rank == 0:
    #                 if not os.path.exists(self.wakefile):
    #                     raise FileNotFoundError(f"Wake file not found: {self.wakefile}")
    #                 print(f'Loading wake field from {os.path.basename(self.wakefile)}')
    #                 T = ascii.read(self.wakefile)
                    
    #                 # Process wake data into the format xwakes needs
    #                 temp_file = 'temp_wake_rank0.txt'
    #                 np.savetxt(temp_file, np.transpose(np.array(T)))
    #                 wake_df = xw.read_headtail_file(temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"])
    #             else:
    #                 wake_df = None

    #             # Broadcast the wake data table to all ranks
    #             wake_df = comm.bcast(wake_df, root=0)

    #             # Step 5: Create the Collective Wake object
    #             wf_xw = xw.WakeFromTable(wake_df, ["longitudinal", "dipole_x", "dipole_y"])
                
    #             # IMPORTANT: Add the MPI communicator here!
    #             wf_xw.configure_for_tracking(
    #                 zeta_range=(self.initial_cut_tail_z, self.initial_cut_head_z),
    #                 num_slices=self.n_slices_wake,
    #                 communicator=comm  # <--- Essential for MPI collective effects
    #             )

    #             # Step 6: Apply to active lines
    #             target_lines = []
    #             if self.origin == 'map': target_lines.append(self.line_map)
    #             elif self.origin == 'lattice': target_lines.append(self.line)

    #             for l in target_lines:
    #                 l.discard_tracker()
    #                 l.append_element(wf_xw, 'wake_field')
    #                 # Build tracker with the correct context
    #                 context = self.context2 if self.kernel != 'cpu' else self.context
    #                 l.build_tracker(_context=context)

    #             if self.rank == 0:
    #                 print(f'✓ Wake field configured with MPI Communicator ({self.n_slices_wake} slices)')

    #         finally:
    #             if self.rank == 0 and temp_file and os.path.exists(temp_file):
    #                 os.remove(temp_file)
    #     else:
    #         if self.rank == 0: print('No wake field')
    # def _set_wake(self):
    #     """Set up wake field with comprehensive error handling"""
    #     # Step 1: Calculate slicing strategy
    #     try:
    #         if self.slicing_mode == 'from_first_to_last_particles':
    #             self.initial_cut_tail_z = np.min(self.particles.zeta)
    #             self.initial_cut_head_z = np.max(self.particles.zeta)
    #         elif self.slicing_mode == 'fixed_cuts':
    #             self.initial_cut_tail_z = np.min(self.particles.zeta) - 0.5 * (np.max(self.particles.zeta) - np.min(self.particles.zeta))
    #             self.initial_cut_head_z = np.max(self.particles.zeta) + 0.5 * (np.max(self.particles.zeta) - np.min(self.particles.zeta))
    #     except (AttributeError, ValueError) as e:
    #         raise RuntimeError(f"❌ Failed to calculate slicing range from particles\n   Error: {e}") from e

    #     if self.wake == True:
    #         temp_file = None
    #         try:
    #             # Step 2: Check wake file exists
    #             if not os.path.exists(self.wakefile):
    #                 raise RuntimeError(f"❌ Wake file not found: {self.wakefile}\n   "
    #                                  f"Please ensure the wake file is in the correct location")

    #             # Step 3: Load wake file
    #             if self.rank == 0:
    #                 print(f'Loading wake field from {os.path.basename(self.wakefile)}')

    #             try:
    #                 T = ascii.read(self.wakefile)
    #             except Exception as e:
    #                 raise RuntimeError(f"❌ Failed to read wake file: {self.wakefile}\n   "
    #                                  f"File may be corrupted or in wrong format\n   Error: {e}") from e

    #             # Step 4: Process wake data
    #             try:
    #                 temp_file = make_unique('temp.txt')
    #                 np.savetxt(temp_file, np.transpose(np.array(T)))
    #                 wake_df = xw.read_headtail_file(
    #                     temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"])

    #                 if self.rank == 0:
    #                     print('✓ Wake data loaded and processed')
    #             except Exception as e:
    #                 raise RuntimeError(f"❌ Failed to process wake data\n   Error: {e}") from e

    #             # Step 5: Create wake object
    #             try:
    #                 wf_xw = xw.WakeFromTable(wake_df,
    #                     ["longitudinal", "dipole_x", "dipole_y"])
    #                 wf_xw.configure_for_tracking(
    #                     zeta_range=(self.initial_cut_tail_z, self.initial_cut_head_z),
    #                     num_slices=self.n_slices_wake)

    #                 if self.rank == 0:
    #                     print(f'✓ Wake field configured: {self.n_slices_wake} slices')
    #             except Exception as e:
    #                 raise RuntimeError(f"❌ Failed to configure wake field\n   Error: {e}") from e

    #             # Step 6: Apply to lattice or map
    #             try:
    #                 if self.origin == 'map':
    #                     self.line_map.append('wake_field', wf_xw)
    #                 elif self.origin == 'lattice':
    #                     self.line.discard_tracker()
    #                     self.line.append('wake_field', wf_xw)
    #                     self.line.build_tracker()

    #                 if self.rank == 0:
    #                     print('✓ Wake field applied to lattice')
    #             except Exception as e:
    #                 raise RuntimeError(f"❌ Failed to apply wake field to lattice\n   Error: {e}") from e

    #         finally:
    #             # Always cleanup temp file
    #             if temp_file and os.path.exists(temp_file):
    #                 try:
    #                     os.remove(temp_file)
    #                 except:
    #                     pass  # Ignore cleanup errors

    #     else:
    #         if self.rank == 0:
    #             print('No wake field')
    
    #@timeit
    def _set_transverse_damper(self):
        """
        Modified for MPI: Configures a collective transverse damper.
        Uses the MPI communicator to synchronize centroids across ranks.
        """
        if not self.transverse_damper:
            if self.rank == 0:
                print('No transverse damper')
            return

        try:
            # Step 1: Create collective damper element
            # We must pass the communicator so all ranks contribute to the centroid
            t_damper = xw.TransverseDamper(
                gain_x=self.damping_time,
                gain_y=self.damping_time,
                zeta_range=[self.initial_cut_tail_z, self.initial_cut_head_z],
                num_slices=self.n_slices_wake,
                communicator=comm  # <--- CRITICAL for MPI
            )

            # Step 2: Determine which line to update
            active_line = self.line_map if self.origin == 'map' else self.line

            # Step 3: Apply to the tracker
            # We discard the existing tracker to inject the new collective element
            active_line.discard_tracker()
            active_line.append_element(t_damper, 'transverse_damper')
            
            # Step 4: Rebuild on the correct hardware (CPU/GPU)
            context = self.context2 if self.kernel != 'cpu' else self.context
            active_line.build_tracker(_context=context)

            if self.rank == 0:
                print(f'✓ MPI-aware Transverse damper configured ({self.n_slices_wake} slices)')

        except Exception as e:
            raise RuntimeError(f"❌ Failed to configure transverse damper on Rank {self.rank}\n   Error: {e}")
    # def _set_transverse_damper(self):
    #     """Set up transverse damper with error handling"""
    #     if not self.transverse_damper:
    #         if self.rank == 0:
    #             print('No transverse damper')
    #         return

    #     try:
    #         # Step 1: Create damper element
    #         t_damper = xw.TransverseDamper(
    #             gain_x=self.damping_time,
    #             gain_y=self.damping_time,
    #             zeta_range=[self.initial_cut_tail_z, self.initial_cut_head_z],
    #             num_slices=self.n_slices_wake)

    #         # Step 2: Apply to lattice or map
    #         if self.origin == 'map':
    #             self.line_map.append('transverse_damper', t_damper)
    #         elif self.origin == 'lattice':
    #             self.line.discard_tracker()
    #             self.line.append('transverse_damper', t_damper)
    #             self.line.build_tracker()

    #         if self.rank == 0:
    #             print('✓ Transverse damper configured')

    #     except AttributeError as e:
    #         raise RuntimeError(f"❌ Failed to configure transverse damper: lattice not initialized\n   Error: {e}") from e
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to configure transverse damper\n   Error: {e}") from e

    #@timeit
    def _set_radiation(self):
        """
        Modified for MPI: Configures quantum radiation on all ranks.
        Ensures trackers are built on the correct context before application.
        """
        try:
            # Step 1: Identify the active line based on origin
            active_line = self.line_map if self.origin == 'map' else self.line

            # Step 2: Ensure the tracker is built on the correct MPI-rank context
            # (Context was defined during class initialization: self.context or self.context2)
            context = self.context2 if self.kernel != 'cpu' else self.context
            
            if not active_line.tracker:
                if self.rank == 0:
                    print(f"Building tracker for radiation on {self.kernel.upper()}...")
                active_line.build_tracker(_context=context)

            # Step 3: Configure Radiation
            # This must happen on ALL ranks so every particle experiences quantum fluctuations
            active_line.configure_radiation(model='quantum')

            if self.rank == 0:
                print(f'✓ Radiation configured (model=quantum) for {self.origin} origin')

        except AttributeError as e:
            raise RuntimeError(f"❌ Failed to configure radiation: {self.origin} line not initialized\n Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Radiation configuration error: {e}") from e
    # def _set_radiation(self):
    #     """Configure radiation with error handling"""
    #     try:
    #         if self.origin == 'map':
    #             self.line_map.build_tracker()
    #             self.line_map.configure_radiation(model='quantum')
    #         elif self.origin == 'lattice':
    #             self.line.build_tracker()
    #             self.line.configure_radiation(model='quantum')

    #         if self.rank == 0:
    #             print('✓ Radiation configured (model=quantum)')

    #     except AttributeError as e:
    #         raise RuntimeError(f"❌ Failed to configure radiation: lattice not initialized\n   Error: {e}") from e
    #     except Exception as e:
    #         raise RuntimeError(f"❌ Failed to configure radiation\n   Error: {e}") from e
   
    #@timeit
    def _compute_statistics(self, monitor, chunk_size):
        """
        Computes statistics for the current chunk, including tunes.
        """
        n_part = monitor.x.shape[0]  # Number of particles
        # Slice to chunk_size — the pre-allocated monitor may be larger than the actual tracked
        # turns (last chunk when n_turns % chunk_size != 0), so only use the valid portion.
        # np.asarray keeps these as VIEWS into the monitor buffer (no copy on CPU context).
        mx  = np.asarray(monitor.x[:,  :chunk_size])
        mpx = np.asarray(monitor.px[:, :chunk_size])
        my  = np.asarray(monitor.y[:,  :chunk_size])
        mpy = np.asarray(monitor.py[:, :chunk_size])
        mz  = np.asarray(monitor.zeta[:, :chunk_size])
        md  = np.asarray(monitor.delta[:, :chunk_size])

        # Raw per-turn moment sums computed with einsum, which performs a FUSED reduction:
        # it never materializes the (n_part x chunk) product arrays. This is the critical
        # memory fix — building mx*mx, mx*mpx, (mx-mean)**2 (np.std), mz**2 (emit_s) etc.
        # as full arrays spikes memory by O(n_part x chunk) on top of the ~38-field monitor
        # and OOMs the node at chunk>=100 with wake+IBS. All per-rank stats below are derived
        # from these length-chunk sums; the MPI combine re-pools the same sums exactly.
        n = float(n_part)
        ein = lambda a, b: np.einsum('ij,ij->j', a, b)
        S1x, S1px = mx.sum(axis=0), mpx.sum(axis=0)
        S1y, S1py = my.sum(axis=0), mpy.sum(axis=0)
        S1z, S1d  = mz.sum(axis=0), md.sum(axis=0)
        S2x, S2px, Sxpx = ein(mx, mx), ein(mpx, mpx), ein(mx, mpx)
        S2y, S2py, Sypy = ein(my, my), ein(mpy, mpy), ein(my, mpy)
        S2z, S2d        = ein(mz, mz), ein(md, md)

        mean_x, mean_px = S1x / n, S1px / n
        mean_y, mean_py = S1y / n, S1py / n
        mean_z, mean_d  = S1z / n, S1d / n
        cov_xx, cov_pp, cov_xp = S2x / n - mean_x**2, S2px / n - mean_px**2, Sxpx / n - mean_x * mean_px
        cov_yy, cov_qq, cov_yq = S2y / n - mean_y**2, S2py / n - mean_py**2, Sypy / n - mean_y * mean_py
        cov_zz, cov_dd  = S2z / n - mean_z**2, S2d / n - mean_d**2
        clip = lambda a: np.sqrt(np.clip(a, 0.0, None))
        emit_x = clip(cov_xx * cov_pp - cov_xp**2)
        emit_y = clip(cov_yy * cov_qq - cov_yq**2)
        # beta gamma of each turn, from a particle alive at the end of the chunk: the reference energy changes
        # during a ramp (EnergyProgram), so the normalised emittance needs it turn by turn. NaN when none is alive.
        alive = np.flatnonzero(np.asarray(monitor.state[:, chunk_size - 1]) > 0) if n_part else []
        bg = (np.asarray(monitor.beta0[alive[0], :chunk_size]) * np.asarray(monitor.gamma0[alive[0], :chunk_size])
              if len(alive) else np.full(chunk_size, np.nan))
        stats = {
            "mean_x": mean_x, "mean_px": mean_px,
            "mean_y": mean_y, "mean_py": mean_py, "mean_z": mean_z,
            "sigma_x": clip(cov_xx), "sigma_y": clip(cov_yy),
            "sigma_z": clip(cov_zz), "sigma_e": clip(cov_dd),
            "emit_x": emit_x, "emit_y": emit_y,
            "emit_nx": emit_x * np.where(np.isnan(bg), self.gamma, bg),
            "emit_ny": emit_y * np.where(np.isnan(bg), self.gamma, bg),
            "_bg": bg,
            "emit_s": 0.5 * (S2z / n / self.beta_s + self.beta_s * S2d / n),
        }

        # Per-particle tunes (NAFF) — optional and expensive: one get_tune() call per
        # sampled particle per plane per chunk. Disable with compute_tunes=False (the
        # qx/qy keys are then simply absent and all downstream code skips them). Tunes are
        # only meaningful when chunk_size spans enough turns to resolve the frequency.
        if getattr(self, 'compute_tunes', True):
            self.n_sample = min(1000, n_part)  # cap the tune sample
            # Same particles in every chunk: a run-fixed sample (42 for runs created before v22.17, unseeded)
            rng = np.random.default_rng(seed=self.seed if self.seed is not None else 42)
            selected_indices = rng.choice(n_part, size=self.n_sample, replace=False)
            x_sample = np.array(mx[selected_indices, :])  # small: n_sample x chunk
            y_sample = np.array(my[selected_indices, :])
            _qx = np.zeros((self.n_sample, chunk_size))
            _qy = np.zeros((self.n_sample, chunk_size))
            for ii in range(self.n_sample):
                _qx[ii] = np.abs(nl.get_tune(x_sample[ii, :]))
                _qy[ii] = np.abs(nl.get_tune(y_sample[ii, :]))
            stats["qx"] = _qx
            stats["qy"] = _qy

        # MPI pooling accumulators: the raw per-turn moment sums above. _combine_statistics
        # sums these across ranks to reconstruct the EXACT global sigmas/emittances/means,
        # instead of averaging per-rank RMS values (only approximate; collapses to
        # raw/num_ranks if any rank is empty). _acc_n is a scalar (constant across chunks ->
        # kept by _merge_chunk_stats); the Σ arrays are 1-D per-turn series.
        stats.update({
            '_acc_n':    n,
            '_acc_S1x':  S1x,  '_acc_S2x':  S2x,
            '_acc_S1px': S1px, '_acc_S2px': S2px, '_acc_Sxpx': Sxpx,
            '_acc_S1y':  S1y,  '_acc_S2y':  S2y,
            '_acc_S1py': S1py, '_acc_S2py': S2py, '_acc_Sypy': Sypy,
            '_acc_S1z':  S1z,  '_acc_S2z':  S2z,
            '_acc_S1d':  S1d,  '_acc_S2d':  S2d,
        })

        # v61: transverse cross-moments for TMCI analysis
        # mom_x[t, 0] = <x>(t),  mom_x[t, ii] = <x * (z-<z>)^ii>(t)
        if self.compute_moments:
            max_order = self.max_mom_order
            mom_x_chunk = np.zeros((chunk_size, max_order + 1))
            mom_y_chunk = np.zeros((chunk_size, max_order + 1))
            for t in range(chunk_size):
                x_t = mx[:, t]
                y_t = my[:, t]
                z_t = mz[:, t]
                z_c = z_t - np.mean(z_t)
                mom_x_chunk[t, 0] = np.mean(x_t)
                mom_y_chunk[t, 0] = np.mean(y_t)
                z_pow = z_c.copy()
                for ii in range(1, max_order + 1):
                    mom_x_chunk[t, ii] = np.mean(x_t * z_pow)
                    mom_y_chunk[t, ii] = np.mean(y_t * z_pow)
                    z_pow *= z_c
            stats['mom_x'] = mom_x_chunk  # shape (n_turns_chunk, max_order+1)
            stats['mom_y'] = mom_y_chunk

        return stats

    def _write_phase_space(self):
        """
        Write phase space snapshots (first n_phasespace_turns turns, n_phasespace_sample particles)
        to the phase_space HDF5 group. Called from _track() before _write_statistics2().
        Stored as (n_ps_turns, n_ps_sample) float32 arrays for each coordinate.
        """
        if self.rank != 0 or self.output_data is None:
            return
        try:
            grp = self._phase_space
            for key in ('x', 'px', 'y', 'py', 'zeta', 'delta'):
                chunks = self._ps_acc.get(key, [])
                if not chunks:
                    continue
                # Each chunk: (n_sub, t_keep) → concatenate along time axis, then transpose
                data = np.concatenate(chunks, axis=1).T  # → (n_ps_turns, n_sub)
                if key in grp:
                    del grp[key]
                grp.create_dataset(key, data=data, dtype='f4',
                                   compression='gzip', compression_opts=4)
            n_turns_saved = grp['x'].shape[0] if 'x' in grp else 0
            n_part_saved  = grp['x'].shape[1] if 'x' in grp else 0
            self.output_data.flush()
            print(f"✓ Phase space snapshots: {n_turns_saved} turns × {n_part_saved} particles saved.")
        except Exception as e:
            print(f"⚠️ Phase space write error: {e}")

    #@timeit
    def _write_statistics2(self, stats):
        """
        Writes combined MPI statistics to HDF5.
        Only Rank 0 performs the writing.
        When resuming (start_turn > 0), prepends existing data so the file
        accumulates all turns across multiple job runs.
        """
        # --- Safety Guard ---
        if self.rank != 0 or self.output_data is None:
            return

        # Use the internal group handles set up in _set_path
        bunch_group = self._bunch
        tunes_group = self._tunes

        # If resuming, load existing data to prepend to new stats
        start_turn = getattr(self, '_start_turn', 0)
        existing_bunch = {}
        existing_tunes = {}
        if start_turn > 0:
            try:
                for key in bunch_group.keys():
                    existing_bunch[key] = bunch_group[key][:]
                for key in tunes_group.keys():
                    existing_tunes[key] = tunes_group[key][:]
                print(f"Resume: loaded existing data ({list(existing_bunch.keys())[0] if existing_bunch else 'none'}: "
                      f"{next(iter(existing_bunch.values())).shape[0] if existing_bunch else 0} turns)")
            except Exception as e:
                print(f"⚠️ Could not load existing H5 data for merge: {e}")

        try:
            # 1. Write standard statistics (means, sigmas, etc.) - prepend existing if resuming
            for stat_name, stat_data in stats.items():
                if stat_name in ['qx', 'qy', 'mom_x', 'mom_y']:
                    continue

                new_data = np.atleast_1d(stat_data)

                # Prepend existing data from previous runs
                if stat_name in existing_bunch:
                    data_to_write = np.concatenate([existing_bunch[stat_name], new_data])
                else:
                    data_to_write = new_data

                # Delete if exists to allow overwriting
                if stat_name in bunch_group:
                    del bunch_group[stat_name]

                dset = bunch_group.create_dataset(
                    stat_name,
                    data=data_to_write,
                    dtype='f',
                    compression="gzip",
                    compression_opts=4
                )
                units = '[m]' if any(x in stat_name for x in ["mean", "sigma", "eps", "delta"]) else 'N/A'
                dset.attrs['Units'] = units
                dset.attrs['Description'] = f"{stat_name.replace('_', ' ').capitalize()}"

            # 2. Handle Tunes (qx, qy) - prepend existing if resuming
            for q_key in ['qx', 'qy']:
                if q_key in stats:
                    q_data = np.atleast_2d(stats[q_key])
                    mask = ~np.all(q_data == 0, axis=0)
                    new_q = q_data[:, mask]

                    # Prepend existing tune data from previous runs
                    if q_key in existing_tunes:
                        data_to_write = np.concatenate([existing_tunes[q_key], new_q], axis=1)
                    else:
                        data_to_write = new_q

                    if q_key in tunes_group:
                        del tunes_group[q_key]
                    tunes_group.create_dataset(
                        q_key,
                        data=data_to_write,
                        dtype='f',
                        compression="gzip"
                    )

            # 3. v61: Write transverse moments (mom_x, mom_y) to moments group
            moments_group = self._moments_group
            existing_mx = moments_group['mom_x'][:] if 'mom_x' in moments_group else None
            existing_my = moments_group['mom_y'][:] if 'mom_y' in moments_group else None
            for mom_key, existing in [('mom_x', existing_mx), ('mom_y', existing_my)]:
                if mom_key not in stats:
                    continue
                new_mom = np.asarray(stats[mom_key])  # (n_turns, max_order+1)
                data_to_write = np.concatenate([existing, new_mom], axis=0) if existing is not None else new_mom
                if mom_key in moments_group:
                    del moments_group[mom_key]
                moments_group.create_dataset(mom_key, data=data_to_write, dtype='f',
                                             compression="gzip", compression_opts=4)

            # --- Finalize ---
            self.output_data.flush()
            # Use a 1-D per-turn key for the turn count (qx/qy are 2-D: particles x turns).
            _tk = 'sigma_z' if 'sigma_z' in stats else next(iter(stats))
            total_turns = np.atleast_1d(stats[_tk]).shape[-1] if stats else 0
            prev_turns = (existing_bunch['sigma_z'].shape[0]
                          if 'sigma_z' in existing_bunch else 0)
            print(f"✓ Statistics written: {prev_turns} (previous) + {total_turns} (new) = {prev_turns + total_turns} total turns")

        except Exception as e:
            print(f"❌ Error writing to HDF5 on Rank 0: {e}")
        
        finally:
            # Close the file handle safely
            if self.output_data:
                self.output_data.close()
                self.output_data = None
                print("[Rank 0] HDF5 file closed.")

    def _write_statistics_incremental(self, stats, current_turn):
        """
        Writes statistics to LIVE H5 file during checkpoint.
        Uses open/write/close pattern - file is always safe to read.

        This ensures H5 has valid data even if the job is killed after checkpoint.
        """
        # --- Safety Guard ---
        if self.rank != 0:
            return

        try:
            print(f"Writing live statistics to {os.path.basename(self.output_live_file)} (turn {current_turn})...")

            # Load existing data via open file handle to prepend (resume accumulation)
            start_turn = getattr(self, '_start_turn', 0)
            existing_bunch = {}
            existing_tunes = {}
            if start_turn > 0 and self.output_data is not None:
                try:
                    if 'bunch' in self.output_data:
                        for key in self.output_data['bunch'].keys():
                            existing_bunch[key] = self.output_data['bunch'][key][:]
                    if 'tunes' in self.output_data:
                        for key in self.output_data['tunes'].keys():
                            existing_tunes[key] = self.output_data['tunes'][key][:]
                except Exception:
                    pass  # If we can't load existing, write new only

            # Open fresh file, write everything, close immediately
            with h5py.File(self.output_live_file, "w", libver="latest") as live_file:
                bunch_group = live_file.create_group("bunch")
                tunes_group = live_file.create_group("tunes")
                metadata_group = live_file.create_group("metadata")
                inputs_group = live_file.create_group("inputs")

                # Copy inputs from main file if available
                if self.output_data is not None and "inputs" in self.output_data:
                    for key in self.output_data["inputs"]:
                        inputs_group.create_dataset(key, data=self.output_data["inputs"][key][()])

                # Write progress metadata
                metadata_group.create_dataset("current_turn", data=current_turn)
                metadata_group.create_dataset("total_turns", data=self.n_turns)
                metadata_group.create_dataset("timestamp", data=str(datetime.datetime.now()))

                # 1. Write standard statistics - prepend previous runs' data
                for stat_name, stat_data in stats.items():
                    if stat_name in ['qx', 'qy', 'mom_x', 'mom_y']:
                        continue

                    new_data = np.atleast_1d(stat_data)
                    if stat_name in existing_bunch:
                        data_to_write = np.concatenate([existing_bunch[stat_name], new_data])
                    else:
                        data_to_write = new_data

                    dset = bunch_group.create_dataset(
                        stat_name,
                        data=data_to_write,
                        dtype='f',
                        compression="gzip",
                        compression_opts=4
                    )
                    units = '[m]' if any(x in stat_name for x in ["mean", "sigma", "eps", "delta"]) else 'N/A'
                    dset.attrs['Units'] = units
                    dset.attrs['Description'] = f"{stat_name.replace('_', ' ').capitalize()}"

                # 2. Handle Tunes (qx, qy) - prepend previous runs' data
                for q_key in ['qx', 'qy']:
                    if q_key in stats:
                        q_data = np.atleast_2d(stats[q_key])
                        mask = ~np.all(q_data == 0, axis=0)
                        new_q = q_data[:, mask]
                        if q_key in existing_tunes:
                            data_to_write = np.concatenate([existing_tunes[q_key], new_q], axis=1)
                        else:
                            data_to_write = new_q
                        if data_to_write.shape[1] > 0:
                            tunes_group.create_dataset(
                                q_key,
                                data=data_to_write,
                                dtype='f',
                                compression="gzip"
                            )

                # 3. v61: Write transverse moments to live file moments group
                moments_live = live_file.create_group("moments")
                # Copy Q_s/Q_x/Q_y from main file if available
                if self.output_data is not None and "moments" in self.output_data:
                    for qk in ['Q_s', 'Q_x', 'Q_y']:
                        if qk in self.output_data['moments']:
                            moments_live.create_dataset(qk, data=self.output_data['moments'][qk][()])
                # Load existing moments from main file for prepending
                existing_mx = self.output_data['moments']['mom_x'][:] \
                    if (self.output_data is not None and 'moments' in self.output_data
                        and 'mom_x' in self.output_data['moments']) else None
                existing_my = self.output_data['moments']['mom_y'][:] \
                    if (self.output_data is not None and 'moments' in self.output_data
                        and 'mom_y' in self.output_data['moments']) else None
                for mom_key, existing in [('mom_x', existing_mx), ('mom_y', existing_my)]:
                    if mom_key not in stats:
                        continue
                    new_mom = np.asarray(stats[mom_key])
                    data_to_write = np.concatenate([existing, new_mom], axis=0) if existing is not None else new_mom
                    moments_live.create_dataset(mom_key, data=data_to_write, dtype='f',
                                                compression="gzip", compression_opts=4)

            prev_n = (existing_bunch['sigma_z'].shape[0]
                      if 'sigma_z' in existing_bunch else 0)
            _tk = 'sigma_z' if 'sigma_z' in stats else next(iter(stats))
            new_n = np.atleast_1d(stats[_tk]).shape[-1] if stats else 0
            print(f"✓ Live statistics written (turn {current_turn}/{self.n_turns}, total: {prev_n + new_n} turns)")

        except Exception as e:
            print(f"⚠️ Error writing live H5: {e}")

    # def _write_statistics2(self, stats, _bunch):
    #     """
    #     Rewrites statistics, including tunes, to the HDF5 file.
    #     If a dataset already exists, it is deleted and replaced with the new data.
    #     """
    #     for stat_name, stat_data in stats.items():
    #         stat_data = stat_data[stat_data!=0]  # Remove zeros from the data
    #         # Check if the dataset already exists in the HDF5 file
    #         if stat_name in _bunch:
    #             del _bunch[stat_name]  # Delete the existing dataset

    #         # Create the dataset with the new data
    #         # print(stat_name, stat_data)
    #         dset = _bunch.create_dataset(
    #             stat_name,
    #             data = stat_data,
    #             dtype='f',
    #             compression="gzip",
    #             compression_opts=9
    #         )

    #     # Add metadata attributes
    #     dset.attrs['Units'] = '[m]' if "mean" in stat_name or "sigma" in stat_name else 'N/A'
    #     dset.attrs['Description'] = f"{stat_name.replace('_', ' ').capitalize()}"
    #     if "qx" in stats and "qy" in stats:
    #         # Handle qx
    #         if "qx" in self._tunes:
    #             del self._tunes["qx"]  # Delete the existing dataset
    #         qx = stats['qx']
    #         self._tunes.create_dataset(
    #             "qx",
    #             data=qx[:, ~np.all(qx == 0, axis=0)],  # Write the full _qx array
    #             dtype='f',
    #             compression="gzip",
    #             compression_opts=9
    #         )

    #         # Handle qy
    #         if "qy" in self._tunes:
    #             del self._tunes["qy"]  # Delete the existing dataset
    #         qy = stats['qy']
    #         self._tunes.create_dataset(
    #             "qy",
    #             data=qy[:, ~np.all(qy == 0, axis=0)],  # Write the full _qy array
    #             dtype='f',
    #             compression="gzip",
    #             compression_opts=9
    #         )
    #     self.output_data.close()
        
    # def _write_statistics2(self, stats, _bunch):
    #     """
    #     Rewrites statistics, including tunes, to the HDF5 file.
    #     If a dataset already exists, it is deleted and replaced with the new data.
    #     """
    #     for stat_name, stat_data in stats.items():
    #         stat_data = stat_data[stat_data!=0]  # Remove zeros from the data
    #         # Check if the dataset already exists in the HDF5 file
    #         if stat_name in _bunch:
    #             del _bunch[stat_name]  # Delete the existing dataset

    #         # Create the dataset with the new data
    #         # print(stat_name, stat_data)
    #         dset = _bunch.create_dataset(
    #             stat_name,
    #             data = stat_data,
    #             dtype='f',
    #             compression="gzip",
    #             compression_opts=9
    #         )

    #     # Add metadata attributes
    #     dset.attrs['Units'] = '[m]' if "mean" in stat_name or "sigma" in stat_name else 'N/A'
    #     dset.attrs['Description'] = f"{stat_name.replace('_', ' ').capitalize()}"
    #     if "qx" in stats and "qy" in stats:
    #         # Handle qx
    #         if "qx" in self._tunes:
    #             del self._tunes["qx"]  # Delete the existing dataset
    #         qx = stats['qx']
    #         self._tunes.create_dataset(
    #             "qx",
    #             data=qx[:, ~np.all(qx == 0, axis=0)],  # Write the full _qx array
    #             dtype='f',
    #             compression="gzip",
    #             compression_opts=9
    #         )

    #         # Handle qy
    #         if "qy" in self._tunes:
    #             del self._tunes["qy"]  # Delete the existing dataset
    #         qy = stats['qy']
    #         self._tunes.create_dataset(
    #             "qy",
    #             data=qy[:, ~np.all(qy == 0, axis=0)],  # Write the full _qy array
    #             dtype='f',
    #             compression="gzip",
    #             compression_opts=9
    #         )
    #     self.output_data.close()
    
    #@timeit
    def _compute_moments(self, bunch, max_x_mom_order, max_y_mom_order):
        """
        Computes transverse moments (mom_x and mom_y) for the given bunch.
        """
        # Initialize moment arrays
        mom_x = np.zeros((max_x_mom_order + 1,))
        mom_y = np.zeros((max_y_mom_order + 1,))

        # Compute z-centered values
        z_centred = bunch.zeta - np.mean(bunch.zeta)

        # Compute x moments
        z_centred_powered = z_centred
        mom_x[0] = np.mean(bunch.x)
        for ii in range(1, max_x_mom_order + 1):
            mom_x[ii] = np.mean(bunch.x * z_centred_powered)
            z_centred_powered *= z_centred

        # Compute y moments
        z_centred_powered = z_centred
        mom_y[0] = np.mean(bunch.y)
        for ii in range(1, max_y_mom_order + 1):
            mom_y[ii] = np.mean(bunch.y * z_centred_powered)
            z_centred_powered *= z_centred

        return mom_x, mom_y
    
    #@timeit
    def _save_moments_to_hdf5(self, all_mom_x, all_mom_y):
        """
        Saves the computed moments (mom_x and mom_y) to the HDF5 file.
        Supports appending data if datasets already exist.
        """
        if not hasattr(self, "output_data") or self.output_data is None:
            raise RuntimeError("HDF5 file is not initialized. Call _set_path first.")

        if not hasattr(self, "_moments_group") or self._moments_group is None:
            self._moments_group = self.output_data.require_group("moments")

        # Convert to numpy arrays once for reuse
        mom_x = np.asarray(all_mom_x) # this should not be flattened
        mom_y = np.asarray(all_mom_y)

        # Save or append mom_x
        if "mom_x" not in self._moments_group:
            self._moments_group.create_dataset(
                "mom_x", data=mom_x, maxshape=(None, mom_x.shape[1]), chunks=True
            )
        else:
            dset = self._moments_group["mom_x"]
            old_size = dset.shape[0]
            dset.resize((old_size + mom_x.shape[0], mom_x.shape[1]))
            dset[old_size:, :] = mom_x

        # Save or append mom_y
        if "mom_y" not in self._moments_group:
            self._moments_group.create_dataset(
                "mom_y", data=mom_y, maxshape=(None, mom_y.shape[1]), chunks=True
            )
        else:
            dset = self._moments_group["mom_y"]
            old_size = dset.shape[0]
            dset.resize((old_size + mom_y.shape[0], mom_y.shape[1]))
            dset[old_size:, :] = mom_y

        print("Moments saved to HDF5 file.")

    
    def copy_bunch_file(self):
        self.output_data.close()
        shutil.copy2(self.output_statistics_file, self.output_statistics_file.replace('.h5', '_temp.h5'))
        if MPI.COMM_WORLD:
                self.output_data = h5py.File(self.output_statistics_file, "a", driver='mpio', comm=comm)
        else:
                self.output_data = h5py.File(self.output_statistics_file, "a", libver="latest", swmr=True)
        self._metadata = self.output_data["metadata"]
        self._inputs_group = self.output_data["inputs"]
        self._bunch = self.output_data["bunch"]
        self._slices = self.output_data["slices"]
        self._tunes = self.output_data["tunes"]
        self._moments_group = self.output_data["moments"]
          
    def plot_phase_space(self, i2):
        plot = xplt.PhaseSpacePlot(
            self.monitor,
            mask=(slice(None), 1 if i2==0 else -1),  # select all particles and turn i1
            mean=(1, 1, 0),
            std=(1, 1, 0),
            projections=True,
        )
        plot.fig.suptitle("Particle distribution for turn %d" % i2);
        plot_file = f"{self.fig_directory}phase_space/phase_space_turn_{i2}.png"
        os.makedirs(os.path.dirname(plot_file), exist_ok=True)
        plt.tight_layout()
        plt.savefig(plot_file, dpi=300, bbox_inches = 'tight')
        plt.close()
    
    #@timeit
    # def _track(self):
    #     """
    #     Tracks particles and writes statistics to the HDF5 file.
    #     Divides workload by particles across MPI ranks.
    #     With comprehensive error handling and particle loss detection.
    #     """
    #     # Step 1: Setup tracking context (CPU/GPU/OMP)
    #     try:
    #         if self.kernel != 'cpu':
    #             context = self.context2
    #             self.particles2 = self.particles.copy(_context=context)
    #             particles = self.particles2
    #             if self.origin == 'map':
    #                 self.line_map.discard_tracker()
    #                 self.line_map.build_tracker(_context=context)
    #             elif self.origin == 'lattice':
    #                 self.line.discard_tracker()
    #                 self.line.build_tracker(_context=context)
    #             print(f'Rank {self.rank}: Running on {self.kernel.upper()}')
    #         else:
    #             context = self.context
    #             particles = self.particles
    #             print(f'Rank {self.rank}: Running on CPU')
    #     except Exception as e:
    #         raise RuntimeError(f"❌ [Rank {self.rank}] Failed to setup tracking context\n   Error: {e}") from e

    #     # Step 2: Divide particles among MPI ranks
    #     try:
    #         total_particles = self.n_macroparticles
    #         particles_per_rank = total_particles // self.size
    #         start_particle = self.rank * particles_per_rank
    #         end_particle = start_particle + particles_per_rank
    #         if self.rank == self.size - 1:  # Handle remainder for the last rank
    #             end_particle = total_particles

    #         print(f"Rank {self.rank}: Tracking particles {start_particle} to {end_particle}")
    #     except (AttributeError, ZeroDivisionError) as e:
    #         raise RuntimeError(f"❌ [Rank {self.rank}] Failed to divide particles among ranks\n   Error: {e}") from e

    #     # Step 3: Filter particles for this rank
    #     try:
    #         mask = (particles.particle_id >= start_particle) & (particles.particle_id < end_particle)
    #         particles_local = particles.filter(mask)

    #         if particles_local._num_active_particles == 0:
    #             raise RuntimeError(f"❌ [Rank {self.rank}] No particles assigned to this rank after filtering")

    #         print(f"Rank {self.rank}: {particles_local._num_active_particles} particles filtered")
    #     except AttributeError as e:
    #         raise RuntimeError(f"❌ [Rank {self.rank}] Invalid particle object\n   Error: {e}") from e
    #     except Exception as e:
    #         raise RuntimeError(f"❌ [Rank {self.rank}] Failed to filter particles\n   Error: {e}") from e

    #     # Step 4: Initialize monitor for this rank
    #     try:
    #         self.monitor = xt.ParticlesMonitor(
    #             _context=context,
    #             start_at_turn=0,
    #             stop_at_turn=self.n_turns,
    #             num_particles=particles_local._num_active_particles
    #         )
    #         print(f"Rank {self.rank}: Monitor initialized for {particles_local._num_active_particles} particles")
    #     except Exception as e:
    #         raise RuntimeError(f"❌ [Rank {self.rank}] Failed to initialize particle monitor\n   Error: {e}") from e

    #     # Step 5: Track particles for all turns
    #     initial_particles = particles_local._num_active_particles
    #     try:
    #         if self.origin == 'map':
    #             self.line_map.enable_time_dependent_vars = True
    #             self.line_map.track(
    #                 particles_local,
    #                 num_turns=self.n_turns,
    #                 turn_by_turn_monitor=self.monitor,
    #                 with_progress=True
    #             )
    #         elif self.origin == 'lattice':
    #             self.line.enable_time_dependent_vars = True
    #             self.line.track(
    #                 particles_local,
    #                 num_turns=self.n_turns,
    #                 turn_by_turn_monitor=self.monitor,
    #                 with_progress=True
    #             )

    #         # Check for particle losses
    #         final_particles = particles_local._num_active_particles
    #         if final_particles < initial_particles:
    #             lost = initial_particles - final_particles
    #             loss_pct = 100 * lost / initial_particles
    #             print(f"⚠️  [Rank {self.rank}] Warning: {lost} particles lost ({loss_pct:.2f}%)")

    #         # Check for NaN/Inf in particle coordinates
    #         if np.any(~np.isfinite(particles_local.x)) or np.any(~np.isfinite(particles_local.px)):
    #             raise RuntimeError(f"❌ [Rank {self.rank}] NaN or Inf detected in particle coordinates after tracking")

    #         print(f"Rank {self.rank}: Tracking complete ({final_particles}/{initial_particles} particles survived)")

    #     except KeyboardInterrupt:
    #         print(f"\n⚠️  [Rank {self.rank}] Tracking interrupted by user")
    #         raise RuntimeError(f"Tracking interrupted by user at rank {self.rank}") from None
    #     except RuntimeError as e:
    #         # Re-raise RuntimeErrors (like NaN detection)
    #         raise
    #     except Exception as e:
    #         raise RuntimeError(f"❌ [Rank {self.rank}] Tracking failed\n   Error: {e}") from e

    #     # Step 6: Compute statistics for this rank
    #     try:
    #         stats = self._compute_statistics(self.monitor, self.n_turns)
    #         print(f"Rank {self.rank}: Statistics computed")
    #     except Exception as e:
    #         raise RuntimeError(f"❌ [Rank {self.rank}] Failed to compute statistics\n   Error: {e}") from e

    #     # Step 7: Gather statistics from all ranks (MPI collective operation)
    #     try:
    #         all_stats = MPI.COMM_WORLD.gather(stats, root=0)
    #     except Exception as e:
    #         raise RuntimeError(f"❌ [Rank {self.rank}] MPI gather operation failed\n   "
    #                          f"This may indicate a failure on another rank\n   Error: {e}") from e

    #     # Step 8: Combine and write statistics on rank 0
    #     if self.rank == 0:
    #         try:
    #             combined_stats = self._combine_statistics(all_stats)
    #             self._write_statistics2(combined_stats, self._bunch)
    #             print(f"[Rank 0] ✓ Statistics written to HDF5 file")
    #         except Exception as e:
    #             raise RuntimeError(f"❌ [Rank 0] Failed to combine/write statistics\n   Error: {e}") from e

    #     # Step 9: Synchronize all ranks
    #     try:
    #         MPI.COMM_WORLD.Barrier()
    #     except Exception as e:
    #         raise RuntimeError(f"❌ [Rank {self.rank}] MPI barrier failed\n   Error: {e}") from e
    
    # def _track(self): # v2
    #     """
    #     Refined tracking function handling both lattice and map origins.
    #     Includes chunked turn tracking, MPI support, and HDF5 safety.
    #     """
    #     try:
    #         # --- Step 1: Context & Tracker Setup ---
    #         # Choose context based on kernel
    #         context = self.context2 if self.kernel != 'cpu' else self.context
            
    #         # Move particles to the correct context
    #         if self.kernel != 'cpu':
    #             self.particles2 = self.particles.copy(_context=context)
    #             particles_to_track = self.particles2
    #         else:
    #             particles_to_track = self.particles

    #         # IMPORTANT: Define which line we are using
    #         if self.origin == 'map':
    #             active_line = self.line_map
    #         else: # origin == 'lattice'
    #             active_line = self.line

    #         # Rebuild tracker on the chosen context
    #         active_line.discard_tracker()
    #         active_line.build_tracker(_context=context)
            
    #         if self.rank == 0:
    #             print(f"Rank {self.rank}: Tracking via {self.origin} on {self.kernel.upper()}")

    #         # --- Step 2 & 3: MPI Particle Distribution ---
    #         total_p = self.n_macroparticles
    #         p_per_rank = total_p // self.size
    #         i_start = self.rank * p_per_rank
    #         i_end = total_p if self.rank == self.size - 1 else (self.rank + 1) * p_per_rank

    #         mask = (particles_to_track.particle_id >= i_start) & (particles_to_track.particle_id < i_end)
    #         particles_local = particles_to_track.filter(mask)

    #         if particles_local._num_active_particles == 0:
    #             raise RuntimeError(f"Rank {self.rank} has no particles to track.")

    #         # --- Step 4 & 5: Chunked Tracking ---
    #         show_pbar = (self.rank == 0)
    #         pbar = tqdm(range(self.n_chunk), desc="Tracking", disable=not show_pbar)
            
    #         # To store stats turn-by-turn for the final gather
    #         rank_stats_accumulator = []

    #         for i_chunk in pbar:
    #             t1 = i_chunk * self.chunk_size
    #             t2 = min((i_chunk + 1) * self.chunk_size, self.n_turns)
    #             n_turns_chunk = t2 - t1

    #             if show_pbar:
    #                 pbar.set_description(f"Turns {t1}-{t2}")

    #             # Initialize Monitor for this chunk
    #             # Note: We monitor ALL local particles to compute means/sigmas correctly
    #             self.monitor = xt.ParticlesMonitor(
    #                 _context=context,
    #                 start_at_turn=t1,
    #                 stop_at_turn=t2,
    #                 num_particles=particles_local._num_active_particles
    #             )

    #             # Execution
    #             active_line.enable_time_dependent_vars = True
    #             active_line.track(
    #                 particles_local,
    #                 num_turns=n_turns_chunk,
    #                 turn_by_turn_monitor=self.monitor,
    #                 with_progress=False # Use our tqdm instead
    #             )   
    #             if self.rank == 0:
    #                 print("--- Detailed Timing Report ---")
    #                 active_line.tracker.time_report()

    #             # Check for stability
    #             if not np.all(np.isfinite(particles_local.x)):
    #                 raise RuntimeError(f"NaN detected on Rank {self.rank} at turn {t2}")

    #             # Extract stats for this chunk
    #             stats_chunk = self._compute_statistics(self.monitor, n_turns_chunk)
    #             rank_stats_accumulator.append(stats_chunk)

    #         # Merge all chunks for this rank into one dictionary
    #         final_rank_stats = self._merge_chunk_stats(rank_stats_accumulator)

    #     except KeyboardInterrupt:
    #         if self.rank == 0: print("\nStopping manually... saving data.")
    #     except Exception as e:
    #         print(f"❌ [Rank {self.rank}] Error: {e}")
    #         raise
    #     finally:
    #         # --- Finalization & File Safety ---
    #         try:
    #             # Gather results from all MPI ranks
    #             all_rank_data = MPI.COMM_WORLD.gather(final_rank_stats, root=0)

    #             if self.rank == 0 and all_rank_data is not None:
    #                 combined = self._combine_statistics(all_rank_data)
    #                 self._write_statistics2(combined, self._bunch)
                    
    #                 # Specifically close the file mentioned earlier
    #                 if hasattr(self, 'output_data') and self.output_data:
    #                     self.output_data.close()
    #                     print(f"✓ File closed: {self.output_statistics_file}")

    #             MPI.COMM_WORLD.Barrier()
    #         except Exception as final_err:
    #             if self.rank == 0: print(f"Finalization error: {final_err}")|
    
    # def _track(self):
    #     """
    #     Finalized tracking function:
    #     1. Combines the 9-step structure for MPI safety and error handling.
    #     2. Uses chunked tracking to prevent memory overflow on Mac/Cores.
    #     3. Handles 'lattice' and 'map' origins with pre-built trackers.
    #     """
    #     try:
    #         # --- Step 1: Context & Tracker Setup ---
    #         context = self.context2 if self.kernel != 'cpu' else self.context
            
    #         # Determine active line and rebuild tracker BEFORE the loop (Efficiency)
    #         active_line = self.line_map if self.origin == 'map' else self.line
    #         active_line.discard_tracker()
    #         active_line.build_tracker(_context=context)
            
    #         # Move particles to the correct context
    #         if self.kernel != 'cpu':
    #             self.particles2 = self.particles.copy(_context=context)
    #             particles_to_track = self.particles2
    #         else:
    #             particles_to_track = self.particles

    #         if self.rank == 0:
    #             print(f"Rank {self.rank}: Starting {self.origin} tracking on {self.kernel.upper()}")

    #         # --- Step 2 & 3: MPI Particle Distribution & Filtering ---
    #         total_p = self.n_macroparticles
    #         p_per_rank = total_p // self.size
    #         i_start = self.rank * p_per_rank
    #         i_end = total_p if self.rank == self.size - 1 else (self.rank + 1) * p_per_rank

    #         mask = (particles_to_track.particle_id >= i_start) & (particles_to_track.particle_id < i_end)
    #         particles_local = particles_to_track.filter(mask)

    #         if particles_local._num_active_particles == 0:
    #             raise RuntimeError(f"Rank {self.rank} has no particles assigned.")

    #         # --- Step 4 & 5: Chunked Tracking Loop ---
    #         initial_particles = particles_local._num_active_particles
    #         show_pbar = (self.rank == 0)
    #         pbar = tqdm(range(self.n_chunk), desc="Tracking", disable=not show_pbar)
            
    #         rank_stats_accumulator = []

    #         for i_chunk in pbar:
    #             t1 = i_chunk * self.chunk_size
    #             t2 = min((i_chunk + 1) * self.chunk_size, self.n_turns)
    #             n_turns_chunk = t2 - t1

    #             if show_pbar:
    #                 pbar.set_description(f"Turns {t1}-{t2}")

    #             # Initialize Monitor for this specific chunk
    #             self.monitor = xt.ParticlesMonitor(
    #                 _context=context,
    #                 start_at_turn=t1,
    #                 stop_at_turn=t2,
    #                 num_particles=particles_local._num_active_particles
    #             )

    #             # Execution
    #             active_line.enable_time_dependent_vars = True
    #             active_line.track(
    #                 particles_local,
    #                 num_turns=n_turns_chunk,
    #                 turn_by_turn_monitor=self.monitor,
    #                 with_progress=False
    #             )

    #             # --- Step 6: Compute Statistics for the Chunk ---
    #             # Check for NaN/Inf stability inside the loop
    #             if not np.all(np.isfinite(particles_local.x)):
    #                 raise RuntimeError(f"NaN detected on Rank {self.rank} at turn {t2}")

    #             stats_chunk = self._compute_statistics(self.monitor, n_turns_chunk)
    #             rank_stats_accumulator.append(stats_chunk)

    #         # --- Step 7: Local Merge (Merge Chunks for this Rank) ---
    #         final_rank_stats = self._merge_chunk_stats(rank_stats_accumulator)
            
    #         # Check survival
    #         final_particles = particles_local._num_active_particles
    #         if self.rank == 0:
    #             print(f"Tracking complete. Survival: {final_particles}/{initial_particles}")

    #     except KeyboardInterrupt:
    #         if self.rank == 0: print("\n⚠️ Tracking interrupted manually.")
    #     except Exception as e:
    #         print(f"❌ [Rank {self.rank}] Error: {e}")
    #         raise
    #     finally:
    #         # --- Step 8 & 9: MPI Gather, Combine, and Write ---
    #         try:
    #             # Synchronize before gathering
    #             MPI.COMM_WORLD.Barrier()
    #             all_rank_data = MPI.COMM_WORLD.gather(final_rank_stats, root=0)

    #             if self.rank == 0 and all_rank_data is not None:
    #                 combined = self._combine_statistics(all_rank_data)
    #                 self._write_statistics2(combined, self._bunch)
                    
    #                 # Safe closure of HDF5
    #                 if hasattr(self, 'output_data') and self.output_data:
    #                     self.output_data.close()
    #                     print(f"✓ Statistics saved and file closed.")

    #             MPI.COMM_WORLD.Barrier()
    #         except Exception as final_err:
    #             if self.rank == 0: print(f"Finalization error: {final_err}")

    # def _track(self):
    #     """
    #     Finalized MPI tracking function.
    #     Optimized for stability across chunks and consistent monitor sizing.
    #     """
    #     try:
    #         # --- Step 1: Context Setup ---
    #         context = self.context2 if self.kernel != 'cpu' else self.context
    #         active_line = self.line_map if self.origin == 'map' else self.line
            
    #         # Use existing particles (already synced in _set_bunch)
    #         # Move to correct hardware context if necessary
    #         if self.kernel != 'cpu' and not hasattr(self, 'particles2'):
    #             self.particles2 = self.particles.copy(_context=context)
    #             particles_to_track = self.particles2
    #         else:
    #             particles_to_track = self.particles if self.kernel == 'cpu' else self.particles2

    #         if self.rank == 0:
    #             print(f"Rank 0: Starting {self.origin} tracking on {self.kernel.upper()}")

    #         # --- Step 2 & 3: MPI Particle Distribution ---
    #         total_p = self.n_macroparticles
    #         p_per_rank = total_p // self.size
    #         i_start = self.rank * p_per_rank
    #         i_end = total_p if self.rank == self.size - 1 else (self.rank + 1) * p_per_rank

    #         mask = (particles_to_track.particle_id >= i_start) & (particles_to_track.particle_id < i_end)
    #         particles_local = particles_to_track.filter(mask)
            
    #         initial_particles = particles_local._num_active_particles
    #         if initial_particles == 0:
    #             raise RuntimeError(f"Rank {self.rank} has no particles assigned.")

    #         # --- Step 4 & 5: Chunked Tracking Loop ---
    #         show_pbar = (self.rank == 0)
    #         pbar = tqdm(range(self.n_chunk), desc="Tracking", disable=not show_pbar)
    #         rank_stats_accumulator = []

    #         for i_chunk in pbar:
    #             t1 = i_chunk * self.chunk_size
    #             t2 = min((i_chunk + 1) * self.chunk_size, self.n_turns)
    #             n_turns_chunk = t2 - t1

    #             if show_pbar:
    #                 pbar.set_description(f"Turns {t1}-{t2}")

    #             # IMPORTANT: Monitor must have fixed size (initial_particles) 
    #             # to ensure array shapes match during the final gather.
    #             self.monitor = xt.ParticlesMonitor(
    #                 _context=context,
    #                 start_at_turn=t1,
    #                 stop_at_turn=t2,
    #                 num_particles=initial_particles
    #             )

    #             # Execution
    #             active_line.enable_time_dependent_vars = True
    #             active_line.track(
    #                 particles_local,
    #                 num_turns=n_turns_chunk,
    #                 turn_by_turn_monitor=self.monitor,
    #                 with_progress=False
    #             )

    #             # --- Step 6: Stability Check (Only for active particles) ---
    #             if not np.all(np.isfinite(particles_local.x[particles_local.state > 0])):
    #                 raise RuntimeError(f"NaN detected on Rank {self.rank} at turn {t2}")

    #             stats_chunk = self._compute_statistics(self.monitor, n_turns_chunk)
    #             rank_stats_accumulator.append(stats_chunk)

    #         # --- Step 7: Local Merge (Rank-level) ---
    #         final_rank_stats = self._merge_chunk_stats(rank_stats_accumulator)
            
    #         if self.rank == 0:
    #             print(f"Tracking complete. Survival: {particles_local._num_active_particles}/{initial_particles}")

    #     except Exception as e:
    #         print(f"❌ [Rank {self.rank}] Error: {e}")
    #         final_rank_stats = None # Signal failure to other ranks
    #         raise
    #     finally:
    #         # --- Step 8 & 9: MPI Gather & Rank 0 Writing ---
    #         try:
    #             MPI.COMM_WORLD.Barrier()
    #             all_rank_data = MPI.COMM_WORLD.gather(final_rank_stats, root=0)

    #             if self.rank == 0 and all_rank_data is not None:
    #                 # Filter out None in case a rank crashed
    #                 valid_data = [d for d in all_rank_data if d is not None]
    #                 if valid_data:
    #                     combined = self._combine_statistics(valid_data)
    #                     self._write_statistics2(combined)
                    
    #                 # Close HDF5 properly
    #                 if hasattr(self, 'output_data') and self.output_data:
    #                     self.output_data.close()
    #                     print(f"✓ HDF5 closed on Rank 0.")

    #             MPI.COMM_WORLD.Barrier()
    #         except Exception as final_err:
    #             if self.rank == 0: print(f"Finalization error: {final_err}")
    def _gather_stats_safe(self, rank_stats, what="stats gather"):
        """Gather per-rank stats dicts on rank 0 without deadlocking.

        MPI collectives must be entered by every rank in the same order. The
        naive pattern `if my_data: comm.gather(...)`, or a root-side exception
        on an oversized payload (pickled gathers >2GB raise MPI_ERR_ARG), leaves
        the other ranks blocked in gather forever and the next Barrier deadlocks
        the whole job (2026-07-03: compute_tunes=1 tune arrays grew the payload
        past 2GB → all interplay jobs hung in finalization with data-less H5).

        All ranks therefore (1) agree on the max payload size via allreduce,
        then (2) all gather, or all fall back to pickle files in the output dir
        (no MPI size limit) so the data still reaches rank 0.
        Returns the gathered list on rank 0, None on workers (gather semantics).
        """
        import pickle
        payload = rank_stats if rank_stats else None
        try:
            blob = pickle.dumps(payload, protocol=pickle.HIGHEST_PROTOCOL)
        except Exception as e:
            print(f"⚠️ [Rank {self.rank}] {what}: payload unpicklable ({e})", flush=True)
            payload, blob = None, pickle.dumps(None)
        max_sz = MPI.COMM_WORLD.allreduce(len(blob), op=MPI.MAX)
        if max_sz < 1_500_000_000:
            return MPI.COMM_WORLD.gather(payload, root=0)

        # File fallback for oversized payloads
        base = os.path.dirname(self.filename) if getattr(self, 'filename', None) else '.'
        if self.rank == 0:
            print(f"⚠️ {what}: {max_sz/1e9:.1f}GB payload exceeds MPI gather limit — "
                  f"using file fallback in {base}", flush=True)
        path = os.path.join(base, f"_rankstats_{self.rank}.pkl")
        try:
            with open(path, 'wb') as f:
                f.write(blob)
        except Exception as e:
            print(f"⚠️ [Rank {self.rank}] {what}: file fallback write failed ({e})", flush=True)
        MPI.COMM_WORLD.Barrier()
        result = None
        if self.rank == 0:
            result = []
            for r in range(self.size):
                p = os.path.join(base, f"_rankstats_{r}.pkl")
                try:
                    with open(p, 'rb') as f:
                        result.append(pickle.load(f))
                except Exception as e:
                    print(f"⚠️ {what}: could not read rank {r} fallback ({e})", flush=True)
                    result.append(None)
        MPI.COMM_WORLD.Barrier()
        try:
            os.remove(path)
        except OSError:
            pass
        return result

    def _track(self, exp_manager=None, start_turn=0, enable_checkpoint=True):
        """
        Finalized MPI tracking function with checkpointing support.

        Args:
            exp_manager: ExperimentManager instance for checkpointing (optional)
            start_turn: Turn to start/resume from (default 0)
            enable_checkpoint: Whether to save checkpoints (default True)

        Features:
        - Handles Hardware/Context selection (CPU for collective effects).
        - Ensures stable monitor sizing for MPI gathers.
        - Manages GPU-to-CPU data migration for statistics.
        - Periodic checkpointing with experiment manager.
        - Graceful shutdown on timeout signal.
        """
        # Store start_turn so _write_statistics2 knows whether to merge with existing data
        self._start_turn = start_turn

        try:
            # --- Step 1: Context Selection (Collective Safety) ---
            # Wakes, IBS, and Dampers currently require CPU context for MPI communication.
            # if self.wake or self.transverse_damper:
            # tracking_context = self.context # update when testing gpu implementation
                # if self.rank == 0:
                    # print("⚠️ Collective effects detected: Using CPU context for MPI stability.")
            # else:
            tracking_context = self.context2 if self.kernel != 'cpu' else self.context

            active_line = self.line_map if self.origin == 'map' else self.line
            
            # Ensure particles are on the same context as the tracker
            if not hasattr(self, '_particles_on_tracker_context'):
                self._particles_on_tracker_context = self.particles.copy(_context=tracking_context)
            
            particles_to_track = self._particles_on_tracker_context

            if self.rank == 0:
                ctx_name = tracking_context.__class__.__name__
                print(f"Rank 0: Starting {self.origin} tracking on {ctx_name}")

            # --- Step 2 & 3: MPI Particle Distribution ---
            total_p = self.n_macroparticles
            p_per_rank = total_p // self.size
            i_start = self.rank * p_per_rank
            i_end = total_p if self.rank == self.size - 1 else (self.rank + 1) * p_per_rank

            mask = (particles_to_track.particle_id >= i_start) & (particles_to_track.particle_id < i_end)
            particles_local = particles_to_track.filter(mask)
            
            initial_particles = particles_local._num_active_particles
            if initial_particles == 0:
                raise RuntimeError(f"Rank {self.rank} has no particles assigned.")

            # --- Step 4 & 5: Chunked Tracking Loop ---
            # show_pbar = (self.rank == 0)
            # pbar = tqdm(range(self.n_chunk), desc="Tracking", disable=not show_pbar)
            # rank_stats_accumulator = []

            # for i_chunk in pbar:
            #     t1 = i_chunk * self.chunk_size
            #     t2 = min((i_chunk + 1) * self.chunk_size, self.n_turns)
            #     n_turns_chunk = t2 - t1

            #     if show_pbar:
            #         pbar.set_description(f"Turns {t1}-{t2}")

            #     # Fixed size monitor for MPI array consistency
            #     self.monitor = xt.ParticlesMonitor(
            #         _context=tracking_context,
            #         start_at_turn=t1,
            #         stop_at_turn=t2,
            #         num_particles=initial_particles
            #     )

            #     # Execution
            #     active_line.enable_time_dependent_vars = True
            #     active_line.track(
            #         particles_local,
            #         num_turns=n_turns_chunk,
            #         turn_by_turn_monitor=self.monitor,
            #         with_progress=False
            #     )
            # --- Step 4 & 5: Chunked Tracking Loop ---
            # Calculate starting chunk if resuming
            start_chunk = start_turn // self.chunk_size if start_turn > 0 else 0
            chunks = range(start_chunk, self.n_chunk)

            if self.rank == 0 and start_chunk > 0:
                print(f"Resuming from chunk {start_chunk} (turn {start_turn})")

            pbar = None
            if self.rank == 0:
                # Only Rank 0 creates and manages the tqdm instance
                pbar = tqdm(chunks, desc="Tracking", mininterval=1, maxinterval=5)
                loop_iterator = pbar
            else:
                # Workers use a standard range object (totally silent)
                loop_iterator = chunks

            rank_stats_accumulator = []
            current_turn = start_turn  # Track current turn for checkpointing

            # Phase space snapshot accumulator — first n_phasespace_turns turns, Rank 0 only
            self._ps_acc = {k: [] for k in ('x', 'px', 'y', 'py', 'zeta', 'delta')}
            _ps_n_chunks = int(np.ceil(self.n_phasespace_turns / self.chunk_size))
            _ps_idx = None  # subsampling index, built once

            # Create monitor once — reusing the same object avoids per-chunk kernel recompilation.
            # Update start_at_turn / stop_at_turn as in-place XObject field assignments each chunk.
            #
            # MPI BUG FIX: a ParticlesMonitor built with `num_particles=N` only records
            # particles whose particle_id is in [0, N). Worker ranks track particle_ids in
            # [i_start, i_end) with i_start >= p_per_rank, so NONE of their particles fell in
            # that window and every worker monitor recorded all-zeros. After tracking,
            # _combine_statistics averaged the (real) rank-0 monitor with the (empty) worker
            # monitors, yielding every sigma_*/emit_*/mean_* = raw / num_ranks (the 4x-too-small
            # emittances). Recording this rank's actual id slice fixes it.
            self.monitor = xt.ParticlesMonitor(
                _context=tracking_context,
                start_at_turn=0,
                stop_at_turn=self.chunk_size,
                particle_id_range=(i_start, i_end)
            )

            for i_chunk in loop_iterator:
                # --- PRE-CHUNK TIMEOUT CHECK ---
                # Check before starting chunk to avoid starting a 15-min chunk when close to timeout
                if exp_manager is not None and enable_checkpoint:
                    # Rank 0 checks timeout and broadcasts decision to all ranks
                    timeout_flag = exp_manager.timeout_received() if self.rank == 0 else False
                    timeout_flag = MPI.COMM_WORLD.bcast(timeout_flag, root=0)

                    if timeout_flag:
                        if self.rank == 0:
                            print(f"\nTimeout detected before chunk {i_chunk}, saving checkpoint...")

                        # Gather particles from all ranks for checkpoint
                        local_dict = particles_local.to_dict()
                        all_particles = MPI.COMM_WORLD.gather(local_dict, root=0)

                        if self.rank == 0:
                            merged_dict = self._merge_particle_dicts(all_particles)
                            exp_manager.save_checkpoint(merged_dict, current_turn, force=True)
                            exp_manager.update_status("interrupted", current_turn)

                        # --- INCREMENTAL H5 WRITE: Save statistics to H5 during checkpoint ---
                        # This ensures H5 has valid data even if job is killed after checkpoint
                        # ALL ranks must enter the gather (it is a collective);
                        # only the payload is conditional. An `if accumulator:`
                        # around the gather, or a root-only failure inside it,
                        # desyncs the collective order → permanent deadlock at
                        # the next Barrier (seen 2026-07-03). _gather_stats_safe
                        # also handles >2GB payloads (MPI_ERR_ARG) via files.
                        try:
                            rank_stats = (self._merge_chunk_stats(rank_stats_accumulator)
                                          if rank_stats_accumulator else None)
                        except Exception:
                            rank_stats = None
                        try:
                            all_rank_stats = self._gather_stats_safe(rank_stats, "live H5 write")
                            if self.rank == 0 and all_rank_stats:
                                valid_stats = [s for s in all_rank_stats if s]
                                if valid_stats:
                                    combined = self._combine_statistics(valid_stats)
                                    self._write_statistics_incremental(combined, current_turn)
                        except Exception as e:
                            if self.rank == 0:
                                print(f"⚠️ Live H5 write skipped: {e}")

                        MPI.COMM_WORLD.Barrier()
                        break  # Exit the tracking loop

                t1 = i_chunk * self.chunk_size
                t2 = min((i_chunk + 1) * self.chunk_size, self.n_turns)
                n_turns_chunk = t2 - t1

                # Only Rank 0 updates the description
                if self.rank == 0:
                    pbar.set_description(f"Turns {t1}-{t2}")
                    sys.stdout.flush()
                    # print(f"\r🚀 Tracking: Turn {t2}/{self.n_turns} [{(t2/self.n_turns)*100:.1f}%]", end="", flush=True)
                # Select the monitor for this chunk. Full chunks reuse self.monitor
                # (same object = same kernel hash = no recompilation), updating its window
                # in place. The FINAL PARTIAL chunk (n_turns_chunk < chunk_size, when
                # n_turns is not a multiple of chunk_size) needs a correctly-sized monitor:
                # reusing the chunk_size-wide one with a shorter span makes ParticlesMonitor
                # reshape its flat buffer from (n_part, chunk_size) to
                # (n_part*chunk_size/n_turns_chunk, n_turns_chunk), scrambling the
                # particle/turn layout and corrupting that chunk's stats (sigma_z -> 0,
                # mean_z -> garbage). Build a fresh monitor for it (one extra compile, once).
                if n_turns_chunk == self.chunk_size:
                    mon = self.monitor
                    mon.start_at_turn = t1
                    mon.stop_at_turn = t2
                else:
                    mon = xt.ParticlesMonitor(
                        _context=tracking_context,
                        start_at_turn=t1,
                        stop_at_turn=t2,
                        particle_id_range=(i_start, i_end),
                    )

                # Execution
                # Time-dependent vars are only needed for the energy RAMP (the
                # EnergyProgram shifts the reference energy turn-by-turn). For
                # fixed-energy runs (interplay/TMCI, self.ramp=False) there are no
                # time-dependent elements, so enabling this is not only unnecessary
                # but HARMFUL: toggling it changes the tracker config and forces a
                # kernel rebuild on the first chunk. With MPI, all ranks then compile
                # the same kernel into the shared build dir simultaneously and clobber
                # each other's artefacts → gcc/ld deadlocks and the job hangs at
                # "Turns 0-100" for the whole wall time. Only enable it for the ramp.
                if self.ramp:
                    active_line.enable_time_dependent_vars = True

                # --- IMPORTANT: Silence Xsuite internal progress bars on workers ---
                with self.silence_worker():
                    active_line.track(
                        particles_local,
                        num_turns=n_turns_chunk,
                        turn_by_turn_monitor=mon,
                        with_progress=False
                    )
                if self.rank == 0:
                    pbar.update(1)
                    sys.stdout.flush()
                # --- Step 6: Stability Check & Stats ---
                if not np.all(np.isfinite(particles_local.x[particles_local.state > 0])):
                    raise RuntimeError(f"NaN detected on Rank {self.rank} at turn {t2}")

                # Data Migration: If we tracked on GPU, move monitor to CPU for statistics
                if tracking_context != self.context:
                    mon.move(_context=self.context)

                stats_chunk = self._compute_statistics(mon, n_turns_chunk)
                rank_stats_accumulator.append(stats_chunk)

                # Phase space snapshots: accumulate from Rank 0 for first n_phasespace_turns turns
                if self.rank == 0 and i_chunk < _ps_n_chunks and start_turn == 0:
                    if _ps_idx is None:
                        n_sub = min(self.n_phasespace_sample, initial_particles)
                        _ps_idx = np.round(np.linspace(0, initial_particles - 1, n_sub)).astype(int)
                    t_keep = min(n_turns_chunk, self.n_phasespace_turns - t1)
                    if t_keep > 0:
                        for _k in ('x', 'px', 'y', 'py', 'zeta', 'delta'):
                            arr = np.array(getattr(mon, _k)[_ps_idx, :t_keep], dtype='f4')
                            self._ps_acc[_k].append(arr)  # shape (n_sub, t_keep)

                # Update current turn
                current_turn = t2

                # --- Checkpointing Logic ---
                if exp_manager is not None and enable_checkpoint:
                    # Check for timeout signal - must broadcast to all ranks
                    timeout_flag = exp_manager.timeout_received() if self.rank == 0 else False
                    timeout_flag = MPI.COMM_WORLD.bcast(timeout_flag, root=0)

                    if timeout_flag:
                        if self.rank == 0:
                            print(f"\nTimeout signal received at turn {current_turn}")

                        # Gather particles from all ranks for checkpoint
                        local_dict = particles_local.to_dict()
                        all_particles = MPI.COMM_WORLD.gather(local_dict, root=0)

                        if self.rank == 0:
                            # Merge particles from all ranks
                            merged_dict = self._merge_particle_dicts(all_particles)
                            exp_manager.save_checkpoint(merged_dict, current_turn, force=True)
                            exp_manager.update_status("interrupted", current_turn)

                        # --- INCREMENTAL H5 WRITE: Save statistics to H5 during checkpoint ---
                        # This ensures H5 has valid data even if job is killed after checkpoint
                        # ALL ranks must enter the gather (it is a collective);
                        # only the payload is conditional. An `if accumulator:`
                        # around the gather, or a root-only failure inside it,
                        # desyncs the collective order → permanent deadlock at
                        # the next Barrier (seen 2026-07-03). _gather_stats_safe
                        # also handles >2GB payloads (MPI_ERR_ARG) via files.
                        try:
                            rank_stats = (self._merge_chunk_stats(rank_stats_accumulator)
                                          if rank_stats_accumulator else None)
                        except Exception:
                            rank_stats = None
                        try:
                            all_rank_stats = self._gather_stats_safe(rank_stats, "live H5 write")
                            if self.rank == 0 and all_rank_stats:
                                valid_stats = [s for s in all_rank_stats if s]
                                if valid_stats:
                                    combined = self._combine_statistics(valid_stats)
                                    self._write_statistics_incremental(combined, current_turn)
                        except Exception as e:
                            if self.rank == 0:
                                print(f"⚠️ Live H5 write skipped: {e}")

                        # Sync all ranks before exiting
                        MPI.COMM_WORLD.Barrier()
                        break  # Exit the tracking loop

                    # Regular checkpoint (time-based) - must broadcast to all ranks
                    checkpoint_flag = exp_manager.should_checkpoint() if self.rank == 0 else False
                    checkpoint_flag = MPI.COMM_WORLD.bcast(checkpoint_flag, root=0)

                    if checkpoint_flag:
                        # Gather particles from all ranks
                        local_dict = particles_local.to_dict()
                        all_particles = MPI.COMM_WORLD.gather(local_dict, root=0)

                        if self.rank == 0:
                            merged_dict = self._merge_particle_dicts(all_particles)
                            exp_manager.save_checkpoint(merged_dict, current_turn)
                            exp_manager.update_status("running", current_turn)

                        # --- INCREMENTAL H5 WRITE: Save statistics to H5 during checkpoint ---
                        # This ensures H5 has valid data even if job is killed after checkpoint
                        # ALL ranks must enter the gather (it is a collective);
                        # only the payload is conditional. An `if accumulator:`
                        # around the gather, or a root-only failure inside it,
                        # desyncs the collective order → permanent deadlock at
                        # the next Barrier (seen 2026-07-03). _gather_stats_safe
                        # also handles >2GB payloads (MPI_ERR_ARG) via files.
                        try:
                            rank_stats = (self._merge_chunk_stats(rank_stats_accumulator)
                                          if rank_stats_accumulator else None)
                        except Exception:
                            rank_stats = None
                        try:
                            all_rank_stats = self._gather_stats_safe(rank_stats, "live H5 write")
                            if self.rank == 0 and all_rank_stats:
                                valid_stats = [s for s in all_rank_stats if s]
                                if valid_stats:
                                    combined = self._combine_statistics(valid_stats)
                                    self._write_statistics_incremental(combined, current_turn)
                        except Exception as e:
                            if self.rank == 0:
                                print(f"⚠️ Live H5 write skipped: {e}")

            # --- Step 7: Local Merge (Rank-level) ---
            final_rank_stats = self._merge_chunk_stats(rank_stats_accumulator)
            
            if self.rank == 0:
                survived = particles_local._num_active_particles
                print(f"Tracking complete. Survival: {survived}/{initial_particles}")

            # Close the progress bar only on Rank 0
            if self.rank == 0:
                pbar.close()
                survived = particles_local._num_active_particles
                print(f"Tracking complete. Survival: {survived}/{initial_particles}")
                
        except Exception as e:
            print(f"❌ [Rank {self.rank}] Error: {e}", flush=True)
            final_rank_stats = None
            raise
        finally:
            # --- Step 8 & 9: MPI Gather & Writing ---
            try:
                # Diagnostic: log each rank entering finalization
                print(f"[Rank {self.rank}] Entering finalization...", flush=True)
                sys.stdout.flush()

                # Use a short barrier timeout to detect deadlocks
                MPI.COMM_WORLD.Barrier()
                print(f"[Rank {self.rank}] Passed barrier 1", flush=True)

                all_rank_data = self._gather_stats_safe(final_rank_stats, "final stats gather")
                print(f"[Rank {self.rank}] Gathered stats", flush=True)

                if self.rank == 0 and all_rank_data is not None:
                    valid_data = [d for d in all_rank_data if d is not None]
                    if valid_data:
                        try:
                            combined = self._combine_statistics(valid_data)
                            # Write phase space snapshots before closing the file
                            if hasattr(self, '_ps_acc') and self._ps_acc.get('x') and self.output_data:
                                self._write_phase_space()
                            self._write_statistics2(combined)
                            print(f"[Rank 0] Statistics written", flush=True)
                        except Exception as write_err:
                            print(f"⚠️ Statistics write error: {write_err}", flush=True)

                    if hasattr(self, 'output_data') and self.output_data:
                        self.output_data.close()
                        print(f"✓ Statistics saved and HDF5 closed.")

                MPI.COMM_WORLD.Barrier()
                print(f"[Rank {self.rank}] Finalization complete", flush=True)
            except Exception as final_err:
                print(f"[Rank {self.rank}] Finalization error: {final_err}", flush=True)
    def _merge_chunk_stats(self, chunk_list):
        """
        Helper to concatenate chunked statistics for a single rank.
        Fixes the 'AttributeError' from the previous run.
        """
        if not chunk_list: return {}
        merged = {}
        for key in chunk_list[0].keys():
            if isinstance(chunk_list[0][key], np.ndarray):
                if key in ('mom_x', 'mom_y'):
                    # shape (n_turns_chunk, max_order+1): concatenate along turns axis
                    axis = 0
                elif chunk_list[0][key].ndim > 1:
                    # qx, qy shape (n_sample, n_turns_chunk): concatenate along turns axis
                    axis = 1
                else:
                    axis = 0
                merged[key] = np.concatenate([c[key] for c in chunk_list], axis=axis)
            else:
                merged[key] = chunk_list[0][key]
        return merged

    def _merge_particle_dicts(self, all_particle_dicts):
        """
        Merge particle dictionaries from all MPI ranks into a single dictionary.

        Used during checkpointing to gather particles from all ranks and save
        them as a single checkpoint that can be restored later.

        Args:
            all_particle_dicts: List of particle dictionaries, one per rank.
                               Each dict contains arrays like 'x', 'px', 'y', 'py', etc.

        Returns:
            Merged dictionary with concatenated arrays.
        """
        if not all_particle_dicts:
            return {}

        # Filter out None entries (in case some ranks had issues)
        valid_dicts = [d for d in all_particle_dicts if d is not None]
        if not valid_dicts:
            return {}

        merged = {}
        for key in valid_dicts[0].keys():
            values = [d[key] for d in valid_dicts if key in d]
            if not values:
                continue

            first_val = values[0]

            # Handle numpy arrays - concatenate along axis 0 (particle axis)
            if isinstance(first_val, np.ndarray):
                merged[key] = np.concatenate(values, axis=0)
            # Handle scalars or other types - keep first value (should be same across ranks)
            else:
                merged[key] = first_val

        return merged

    # def _combine_statistics(self, all_stats):
    #     """
    #     Combines statistics from all ranks.
    #     """
    #     combined_stats = {}
    #     for stat_name in all_stats[0].keys():
    #         if isinstance(all_stats[0][stat_name], np.ndarray):
    #             combined_stats[stat_name] = np.concatenate([stats[stat_name] for stats in all_stats], axis=0)
    #         else:
    #             combined_stats[stat_name] = sum(stats[stat_name] for stats in all_stats)
    #     return combined_stats
    def _combine_statistics(self, all_stats):
        """
        Combine per-rank statistics into global bunch statistics.

        Sigmas, emittances and means are POOLED from the raw per-rank moment sums
        (_acc_* keys from _compute_statistics): the global covariance matrix is rebuilt
        from Σu / Σu² / Σu·u' summed over all ranks, which is exact regardless of how
        particles are split. The previous implementation averaged per-rank RMS values,
        which (a) is only approximate even when every rank is populated and (b) collapsed
        to raw/num_ranks when worker monitors were empty (see the ParticlesMonitor
        particle_id_range fix). Tunes (qx, qy) are concatenated along the particle axis;
        transverse cross-moments are averaged across the equal-size rank sub-samples.
        """
        combined = {}

        # Tunes -> concatenate over the per-rank particle samples
        for q in ('qx', 'qy'):
            if q in all_stats[0]:
                combined[q] = np.concatenate([s[q] for s in all_stats], axis=0)

        # Transverse cross-moments -> average across equal-N rank sub-samples
        for m in ('mom_x', 'mom_y'):
            if m in all_stats[0]:
                combined[m] = np.mean([s[m] for s in all_stats], axis=0)

        if '_acc_n' in all_stats[0]:
            # --- Exact pooling from raw moment sums ---
            N = sum(float(s['_acc_n']) for s in all_stats)
            S = lambda key: sum(s[key] for s in all_stats)  # per-turn sum over ranks

            mean_x  = S('_acc_S1x')  / N
            mean_px = S('_acc_S1px') / N
            mean_y  = S('_acc_S1y')  / N
            mean_py = S('_acc_S1py') / N
            mean_z  = S('_acc_S1z')  / N
            mean_d  = S('_acc_S1d')  / N

            cov_xx = S('_acc_S2x')  / N - mean_x * mean_x
            cov_pp = S('_acc_S2px') / N - mean_px * mean_px
            cov_xp = S('_acc_Sxpx') / N - mean_x * mean_px
            cov_yy = S('_acc_S2y')  / N - mean_y * mean_y
            cov_qq = S('_acc_S2py') / N - mean_py * mean_py
            cov_yq = S('_acc_Sypy') / N - mean_y * mean_py
            cov_zz = S('_acc_S2z')  / N - mean_z * mean_z
            cov_dd = S('_acc_S2d')  / N - mean_d * mean_d

            m2_z = S('_acc_S2z') / N   # <z^2> about zero (matches original emit_s definition)
            m2_d = S('_acc_S2d') / N   # <delta^2> about zero

            clip = lambda a: np.sqrt(np.clip(a, 0.0, None))
            emit_x = clip(cov_xx * cov_pp - cov_xp * cov_xp)
            emit_y = clip(cov_yy * cov_qq - cov_yq * cov_yq)
            bgs = [s['_bg'] for s in all_stats if '_bg' in s]   # same on every rank with live particles
            bg = np.fmax.reduce(bgs) if bgs else np.full_like(emit_x, np.nan)
            bg = np.where(np.isnan(bg), self.gamma, bg)

            combined.update({
                'mean_x':  mean_x,  'mean_px': mean_px,
                'mean_y':  mean_y,  'mean_py': mean_py,
                'mean_z':  mean_z,
                'sigma_x': clip(cov_xx), 'sigma_y': clip(cov_yy),
                'sigma_z': clip(cov_zz), 'sigma_e': clip(cov_dd),
                'emit_x':  emit_x,            'emit_y':  emit_y,
                'emit_nx': emit_x * bg, 'emit_ny': emit_y * bg,
                'emit_s':  0.5 * (m2_z / self.beta_s + self.beta_s * m2_d),
            })
        else:
            # Fallback for legacy stats without accumulators: average per-rank values.
            num_ranks = len(all_stats)
            for stat_name in all_stats[0]:
                if stat_name in ('qx', 'qy', 'mom_x', 'mom_y') or stat_name.startswith('_'):
                    continue
                if stat_name.startswith(('mean_', 'sigma_', 'emit_')):
                    combined[stat_name] = np.mean([s[stat_name] for s in all_stats], axis=0)
                elif isinstance(all_stats[0][stat_name], np.ndarray):
                    combined[stat_name] = np.concatenate([s[stat_name] for s in all_stats], axis=0)
                else:
                    combined[stat_name] = sum(s[stat_name] for s in all_stats) / num_ranks
        return combined