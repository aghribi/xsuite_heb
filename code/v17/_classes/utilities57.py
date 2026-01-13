'''
Author: Adnan Ghribi
Date: 2023-10-03
Description: This file contains utility functions for the v11 classes. 
- Version for adding energy ramp
'''

## Import the necessary packages
from copyreg import pickle
import pickle
import json, sys, os, warnings, random, string, shutil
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
from datetime import date
from time import time
import matplotlib.pyplot as plt
import xplt
xplt.apply_style()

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
    
    @timeit
    def __init__(self, mode, **kw):
        if mode == None:
            print('No mode entered -> default = z')
            mode = 'z'
        self.filename()
        self.read_param(mode)
        self.set_param()
    
    @timeit
    def filename(self):
        # parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
        input_dir = '_inputs/'#parent_dir + '/input_data/'
        self.filename = input_dir + 'Booster_parameter_table.json'
    
    @timeit
    def read_param(self, mode):
        """Load beam parameters from JSON file with error handling"""
        # Step 1: Check file exists
        if not os.path.exists(self.filename):
            raise RuntimeError(f"❌ Beam parameter file not found: {self.filename}\n   "
                             f"Please ensure the parameter file is in the _inputs directory")

        # Step 2: Load JSON file
        try:
            with open(self.filename, 'r') as f:
                inputs_tab = json.load(f)
        except json.JSONDecodeError as e:
            raise RuntimeError(f"❌ Invalid JSON format in parameter file: {self.filename}\n   Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ Failed to load parameter file: {self.filename}\n   Error: {e}") from e

        # Step 3: Extract parameters with validation
        try:
            # define variables
            self.C = inputs_tab['C']['value']  # circumference [m]
            self.Np = inputs_tab['Np'][mode]  # number of particles per bunch
            self.Nb = inputs_tab['Nb'][mode]  # number of bunches
            self.Etot = inputs_tab['E']['injection']  # energy at injection [eV]
            self.epsnx = inputs_tab['bunch']['epsnx']['value']  # normalised horizontal emittance [m]
            self.epsny = inputs_tab['bunch']['epsny']['value']  # normalised horizontal emittance [m]
            self.sigmaz = inputs_tab['bunch']['sigmaz']['value']  # bunch length at injection [m]
            self.sigmae = inputs_tab['bunch']['sigmae']['value']  # energy spread at injection
            self.Qx = inputs_tab['optics']['Qx'][mode]  # horizontal tune
            self.Qy = inputs_tab['optics']['Qy'][mode]  # vertical tune
            self.chix = inputs_tab['optics']['chix'][mode]  # horizontal chromaticity
            self.chiy = inputs_tab['optics']['chiy'][mode]  # horizontal chromaticity
            self.alpha = inputs_tab['optics']['alpha'][mode]  # momentum compaction
            self.I2 = inputs_tab['optics']['I2'][mode]  # 2nd synchrotron integral
            self.I3 = inputs_tab['optics']['I3'][mode]  # 3rd synchrotron integral
            self.I5 = inputs_tab['optics']['I5'][mode]  # 5th synchrotron integral
            self.I6 = 0  # 6th synchrotron integral
            self.dpt = inputs_tab['optics']['dpt'][mode]  # maximum energy acceptance at injection
            self.damp_xy = inputs_tab['optics']['damp_xy'][mode]  # transverse damping time at injection energy
            self.damp_s = inputs_tab['optics']['damp_s'][mode]  # longitudinal damping time at injection energy
            self.coupling = inputs_tab['optics']['coupling'][mode]  # horizontal vertical coupling
            self.Cq = 3.8319e-13
            self.Cgamma = 8.846e-05
            self.Erest = 510998.9499961642  # rest energy [eV]
            self.Egain = 0  # energy gain [eV]
            self.freq = inputs_tab['RF']['RF_freq'][mode]  # RF frequency [Hz]
            self.Vtot = inputs_tab['RF']['Vtot'][mode]  # total cavities voltage [eV]
            self.Qs = inputs_tab['RF']['Qs_inj'][mode]  # synchronous tune at injection
            self.phi_s = inputs_tab['RF']['phis_inj'][mode]  # synchronous phase at injection
        except KeyError as e:
            raise RuntimeError(f"❌ Missing required parameter in {self.filename}\n   "
                             f"Key not found: {e}\n   "
                             f"Mode: '{mode}'") from e
        except (TypeError, ValueError) as e:
            raise RuntimeError(f"❌ Invalid parameter value in {self.filename}\n   Error: {e}") from e
    
    @timeit
    def set_param(self):
        self.lambdaRF = cons.c/self.freq # RF wavelength
        self.frev = cons.c/self.C # revolution frequency
        self.h = self.freq/self.frev # Schottky number
        self.U0 = self.Cgamma*(self.Etot*1e-9)**4/2/np.pi*self.I2*1e9 # Synchrotron energy loss per turn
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
        'ramp' : False, # boolean for energy ramp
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
        self.rank = 0
        self.size = 1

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
                print(f"[Rank {self.rank}] Warning: Error closing HDF5 file: {e}")
            finally:
                self.output_data = None

    @timeit
    def _initialize(self):
        """Main initialization logic (replaces old __init__)."""
        print('== loading inputs ==\n')
        if self._inputs is not None:
            for key, value in self._inputs.items():
                setattr(self, key, value)
        else:
            raise ValueError('Input parameters are missing')

        self._set_defaults()
        print('== validating inputs ==\n')
        self._validate_inputs()  # Validate inputs before creating resources
        self._set_path()  # Initialize paths and HDF5 file before setting parameters
        print('\n== setting parameters ==')
        self._set_params()
        print('\n== setting line ==\n')
        self._set_line_param()
        print('\n== calculating one turn map ==')
        self._set_map()
        print('\n== creating bunch ==')
        if self.ramp == True:
            print('\n== setting energy ramp ==')
            self._set_ramp()
        self._set_bunch()
        print('\n== setting wake ==')
        self._set_wake()
        if self.transverse_damper:
            print('\n== setting transverse damper ==')
            self._set_transverse_damper()
        print('\n== setting radiation ==\n')
        self._set_radiation()
        print('\n== setting IBS ==\n')
        self._set_ibs()
        print('\n== Initialization complete ==\n')

    def track(self):
        """
        Public method to run tracking. Should be called after initialization.
        Use within context manager to ensure proper cleanup.
        """
        if not self._is_initialized:
            raise RuntimeError("Cannot track: simulation not initialized. Use context manager: with _collective_(...) as func:")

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

        # Validate bunch type
        if hasattr(self, 'bunch'):
            valid_bunch = ['matched', 'unmatched']
            if self.bunch not in valid_bunch:
                errors.append(f"bunch must be one of {valid_bunch}, got '{self.bunch}'")

        # Validate comp (computation platform)
        if hasattr(self, 'comp'):
            valid_comp = ['bench', 'ccin2p3', 'lxplus', 'criann', 'feynman', 'local']
            if self.comp not in valid_comp:
                errors.append(f"comp must be one of {valid_comp}, got '{self.comp}'")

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

    @timeit
    def _set_defaults(self):
        # Only set defaults if not already provided by user
        if not hasattr(self, 'input_dir'):
            self.input_dir = '_inputs/'
        if not hasattr(self, 'optics_file'):
            self.optics_file = self.input_dir + 'heb_ring_z_v24.1_fodo.json' # optics file
        if not hasattr(self, 'mass'):
            self.mass = xp.ELECTRON_MASS_EV # mass of the particle
        if not hasattr(self, 'q0'):
            self.q0 = -1 # charge of the particle
        if not hasattr(self, 'wakefile'):
            self.wakefile = self.input_dir + 'heb_wake_round_cu_30.0mm.csv' # wake file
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
            self.chunk_size = 10 # sets the chunk size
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
            self.bunch = 'matched' # can be 'matched' or 'unmatched'
        if not hasattr(self, 'damping_time'):
            self.damping_time = 1/310 # damping time for the transverse damper in 1/Turns
    
    @timeit
    def _set_params(self, **kw):
        """
        Sets up parameters and writes inputs to the HDF5 file.
        """
        self.param = beam_param(self.mode)
        for key, value in self.param.__dict__.items():
            setattr(self, key, value)
            self._inputs[key] = value  # Store the parameter in the _inputs dictionary
        self.limit_z = 3 * self.sigmaz
        if self.kernel == 'gpu':
            import cupy
            cupy.cuda.Device().use()
            self.context2 = xo.ContextCupy()
            print('Running in GPU mode')
        elif self.kernel == 'omp':
            self.context2 = xo.ContextCpu(omp_num_threads="auto")
            print('Running in OMP mode')
        else:
            self.context2 = xo.ContextCpu()
            print('Running in single CPU mode')
        self.context = xo.ContextCpu()
        self.lag_rf = 180

        # Write inputs to the HDF5 file
        if hasattr(self, '_inputs') and self._inputs:
            for key, value in self._inputs.items():
                self._inputs_group.create_dataset(key, data=value)  # Store simple types
        if hasattr(self, '_inputs') and self._inputs:
            for key, value in self._inputs.items():
                try:
                    # Convert string values to fixed-length bytes
                    if isinstance(value, str):
                        value = np.bytes_(value)
                    # Convert lists of strings to fixed-size NumPy arrays
                    elif isinstance(value, list) and all(isinstance(v, str) for v in value):
                        value = np.array(value, dtype='S')
                except Exception as e:
                    print(f"[HDF5 WARNING] Skipping key '{key}' (type: {type(value)}): {e}")
        metadata = {
            'author': 'Adnan Ghribi',
            'date': date.today().strftime("%Y-%m-%d"),
            'project': 'FCC-ee High Energy Booster',
            'simulation_software': 'XSuite',
        }
        
        # Write metadata to the HDF5 file
        for key, value in metadata.items():
            self._metadata.create_dataset(key, data=value)
        # self.output_data.close()
    
    @timeit
    def _set_path(self):
        """
        Sets up the directory structure and initializes the HDF5 file and groups.
        """
        parent_dir = os.getcwd()
        self.input_dir = parent_dir + '/_inputs'
        if self.dir_name is not None:
            self.dir_ = self.dir_name + '/'
        else:
            self.dir_ = 'part' + str(int(self.Np / 1e10)) + 'e10_freq' + str(int(self.freq * 1e-6)) + '_sz' + str(self.sigmaz) + '_mode_' + self.mode + '/'
        if self.comp == 'feynman':
            self.res_directory = parent_dir + '/_results/results_feynman/' + self.dir_
        elif self.comp == 'ccin2p3':
            self.res_directory = '/sps/m4cast/FCCee/results_ccin2p3/' + self.dir_
        elif self.comp == 'lxplus':
            self.res_directory = '/eos/project-f/fcc-ee-ce/Adnan/_dev_collective_effects/fccee_collective_effects/pyhdt_heb/heb_single_bunch/_results/results_lxplus/' + self.dir_
        elif self.comp == 'bench':
            self.res_directory = parent_dir + '/_results/results_bench/' + self.dir_
        elif self.comp == 'criann':
            self.res_directory = parent_dir + '/_results/results_criann/' + self.dir_
        self.fig_directory = self.res_directory + 'figures/'
        self.data_directory = self.res_directory + 'data/'

        # Create necessary directories
        os.makedirs(self.res_directory, exist_ok=True)
        os.makedirs(self.fig_directory, exist_ok=True)
        os.makedirs(self.data_directory, exist_ok=True)
        # os.makedirs(self.data_directory + 'moments', exist_ok=True)
        
            
        # Initialize the HDF5 file and groups
        if MPI.COMM_WORLD:
            comm = MPI.COMM_WORLD
            self.rank = comm.Get_rank()
            self.size = comm.Get_size()
            # self.output_data = h5py.File(self.output_statistics_file, "w", driver='mpio', comm=comm)
        else:
            self.rank = 0
            self.size = 1
        
        self.output_statistics_file = self.data_directory + f"output_{self.rank}.h5"

        # Safe file handling: Check if file already exists and handle it
        if os.path.exists(self.output_statistics_file):
            # Check if file is accessible (not locked by another process)
            try:
                with h5py.File(self.output_statistics_file, "r") as test_file:
                    pass  # File is accessible

                # File exists and is accessible - backup before overwriting
                backup_file = self.output_statistics_file.replace('.h5', '_backup.h5')
                if os.path.exists(backup_file):
                    # Remove old backup
                    os.remove(backup_file)
                shutil.move(self.output_statistics_file, backup_file)
                if self.rank == 0:
                    print(f"✓ Existing output file backed up to {os.path.basename(backup_file)}")

            except (OSError, IOError) as e:
                # File might be locked or corrupted
                error_str = str(e)
                if "errno = 11" in error_str or "Resource temporarily unavailable" in error_str:
                    # File is locked - try to remove it
                    if self.rank == 0:
                        print(f"⚠️  Warning: Existing output file appears to be locked")
                        print(f"   Attempting to remove: {os.path.basename(self.output_statistics_file)}")
                    try:
                        os.remove(self.output_statistics_file)
                        if self.rank == 0:
                            print(f"✓ Successfully removed locked file")
                    except Exception as remove_error:
                        raise RuntimeError(
                            f"Cannot access or remove existing output file: {self.output_statistics_file}. "
                            f"Please manually delete this file or choose a different output directory."
                        ) from remove_error
                else:
                    # Some other file access error
                    raise RuntimeError(
                        f"Cannot access existing output file: {self.output_statistics_file}. "
                        f"Error: {e}"
                    ) from e

        # Now safely open the file
        try:
            self.output_data = h5py.File(
                self.output_statistics_file,
                "w",  # Write mode (file should not exist now or we've handled it)
                libver="latest",
                swmr=True
            )
            if self.rank == 0:
                print(f"✓ HDF5 file opened: {os.path.basename(self.output_statistics_file)}")
        except Exception as e:
            raise RuntimeError(
                f"Failed to create HDF5 output file: {self.output_statistics_file}"
            ) from e

        # Create groups in the HDF5 file with error handling
        try:
            self._metadata = self.output_data.create_group("metadata")
            self._inputs_group = self.output_data.create_group("inputs")
            self._bunch = self.output_data.create_group("bunch")
            self._slices = self.output_data.create_group("slices")
            self._tunes = self.output_data.create_group("tunes")
            self._moments_group = self.output_data.create_group("moments")
            if self.rank == 0:
                print(f"✓ HDF5 groups created successfully")
        except Exception as e:
            # Cleanup on failure
            try:
                self.output_data.close()
            except:
                pass
            raise RuntimeError("Failed to create HDF5 groups") from e
    
    @timeit
    def _set_line_param(self):
        """Set up lattice parameters with comprehensive error handling"""

        # Step 1: Load lattice from JSON
        try:
            if self.rank == 0:
                print(f'Loading lattice from {os.path.basename(self.optics_file)}')
            self.line = xt.Line.from_json(self.optics_file)
        except FileNotFoundError:
            raise RuntimeError(f"❌ Optics file not found: {self.optics_file}") from None
        except json.JSONDecodeError as e:
            raise RuntimeError(f"❌ Invalid JSON format in optics file: {self.optics_file}\n   Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ Failed to load lattice from {self.optics_file}\n   Error: {e}") from e

        # Step 2: Create reference particle
        try:
            self.particle_ref = xp.Particles(mass0=self.mass, q0=self.q0, gamma0=self.gamma)
            self.line.particle_ref = self.particle_ref
            if self.rank == 0:
                print(f'✓ Reference particle created (gamma={self.gamma:.2f})')
        except ValueError as e:
            raise RuntimeError(f"❌ Invalid particle parameters: mass0={self.mass}, q0={self.q0}, gamma0={self.gamma}\n   Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ Failed to create reference particle\n   Error: {e}") from e

        # Step 3: Slice thick elements
        try:
            if self.rank == 0:
                print('Slicing thick elements')
            self.line.slice_thick_elements(slicing_strategies=[
                xt.Strategy(slicing=xt.Teapot(2)),  # Default applied to all elements
                xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Bend),
                xt.Strategy(slicing=xt.Teapot(5), element_type=xt.Quadrupole),
                xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Sextupole),
            ])
            if self.rank == 0:
                print('✓ Element slicing complete')
        except Exception as e:
            raise RuntimeError(f"❌ Failed to slice lattice elements\n   Error: {e}") from e

        # Step 4: Build tracker
        try:
            if self.rank == 0:
                print('Building tracker')
            self.line.build_tracker()
            if self.rank == 0:
                print('✓ Tracker built successfully')
        except Exception as e:
            raise RuntimeError(f"❌ Failed to build tracker\n   Error: {e}") from e
        # Step 5: Get amplitude detuning coefficients
        if self.detuning == True:
            try:
                if self.rank == 0:
                    print('Extracting detuning coefficients')
                det_ = self.line.get_amplitude_detuning_coefficients(
                    nemitt_x=self.epsnx,
                    nemitt_y=self.epsny,
                    num_turns=500,
                    a0_sigmas=0.01,
                    a1_sigmas=0.1,
                    a2_sigmas=0.2
                )
                self.det_xx = det_['det_xx']
                self.det_yy = det_['det_yy']
                self.det_xy = det_['det_xy']
                self.det_yx = det_['det_yx']
                if self.rank == 0:
                    print(f'✓ Detuning coefficients: det_xx={self.det_xx:.2e}, det_yy={self.det_yy:.2e}')
            except KeyError as e:
                raise RuntimeError(f"❌ Missing key in detuning results: {e}") from e
            except Exception as e:
                raise RuntimeError(f"❌ Failed to calculate detuning coefficients\n   Error: {e}") from e
        else:
            self.det_xx = 0
            self.det_yy = 0
            self.det_xy = 0
            self.det_yx = 0

        # Step 6: Configure radiation
        try:
            if self.rank == 0:
                print('Configuring radiation')
            self.line.configure_radiation(model='mean')
            self.env = self.line.env
            if self.rank == 0:
                print('✓ Radiation configured (model=mean)')
        except Exception as e:
            raise RuntimeError(f"❌ Failed to configure radiation\n   Error: {e}") from e

        # Step 7: Calculate twiss parameters
        try:
            if self.rank == 0:
                print('Calculating twiss parameters')
            self.tw = self.line.twiss(method="6d", eneloss_and_damping=True)
            if self.rank == 0:
                print('✓ Twiss calculation complete')
        except Exception as e:
            raise RuntimeError(f"❌ Failed to calculate twiss parameters\n   Error: {e}\n   "
                             f"Check that the lattice is closed and stable") from e
        # Step 8: Process twiss results
        try:
            self.C = self.tw.s[-1]  # circumference
            self.qx = self.tw.qx  # horizontal tune
            self.qy = self.tw.qy  # vertical tune
            self.dqx = self.tw.dqx  # horizontal chromaticity
            self.dqy = self.tw.dqy  # vertical chromaticity
            self.eneloss_turn = self.tw.eneloss_turn
            if self.rank == 0:
                print(f'✓ Lattice parameters: C={self.C:.2f}m, Qx={self.qx:.4f}, Qy={self.qy:.4f}')
                print(f'  Energy loss/turn: {self.eneloss_turn:.3e} eV')
        except (AttributeError, IndexError) as e:
            raise RuntimeError(f"❌ Failed to extract basic twiss parameters\n   Error: {e}") from e

        # Step 9: Find optimal injection point
        try:
            df = self.tw.to_pandas()  # convert to pandas dataframe
            betax_0 = self.C / (2 * np.pi * self.tw.qx)  # betax from the tune

            # Find the 10 closest values to the betax_0
            df['distance'] = abs(df.betx - betax_0)
            closest = df.nsmallest(10, 'distance')
            closest = closest.drop('distance', axis=1)
            self.index = closest.dx.idxmin()

            self.betax = closest.betx[self.index]  # horizontal beta from the twiss
            self.betay = closest.bety[self.index]  # vertical beta from the twiss
            self.alphax = closest.alfx[self.index]  # horizontal alpha from the twiss
            self.alphay = closest.alfy[self.index]  # vertical alpha from the twiss
            self.gammax = (1.0 + self.alphax**2) / self.betax  # horizontal gamma from the twiss
            self.gammay = (1.0 + self.alphay**2) / self.betay  # vertical gamma from the twiss
            self.beta_s = self.tw.bets0

            if self.dispersion == True:
                self.dx = closest.dx[self.index]  # horizontal dispersion from the twiss
                self.dy = closest.dy[self.index]  # vertical dispersion from the twiss
            else:
                self.dx = 0
                self.dy = 0

            if self.rank == 0:
                print(f'✓ Injection point (index={self.index}): βx={self.betax:.2f}m, βy={self.betay:.2f}m')
        except Exception as e:
            raise RuntimeError(f"❌ Failed to process twiss data and find injection point\n   Error: {e}") from e

        # Step 10: Extract damping and quantum excitation parameters
        try:
            # Get synchrotron parameters
            self.damping_rate_emit_h = 2 * self.tw.damping_constants_turns[0]  # horizontal damping rate
            self.damping_rate_emit_v = 2 * self.tw.damping_constants_turns[1]  # vertical damping rate
            self.damping_rate_emit_zeta = 2 * self.tw.damping_constants_turns[2]  # longitudinal damping rate

            # Compute gaussian noise amplitudes to model quantum excitation
            if self.gaussian_noise == True:
                self.gauss_noise_ampl_px = 2 * np.sqrt(self.tw.eq_gemitt_x * self.damping_rate_emit_h / self.tw.betx[self.index])
                self.gauss_noise_ampl_x = 0
                self.gauss_noise_ampl_py = 2 * np.sqrt(self.tw.eq_gemitt_y * self.damping_rate_emit_h / self.tw.bety[self.index])
                self.gauss_noise_ampl_y = 0.
                self.gauss_noise_ampl_delta = 2 * np.sqrt(self.tw.eq_gemitt_zeta * self.damping_rate_emit_zeta / self.tw.bets0)
                if self.rank == 0:
                    print(f'✓ Gaussian noise configured for quantum excitation')

            if self.rank == 0:
                print(f'✓ Damping rates: τx={1/self.damping_rate_emit_h:.1f} turns, '
                      f'τy={1/self.damping_rate_emit_v:.1f} turns, '
                      f'τz={1/self.damping_rate_emit_zeta:.1f} turns')
        except (AttributeError, IndexError, KeyError) as e:
            raise RuntimeError(f"❌ Failed to extract damping/quantum excitation parameters\n   Error: {e}") from e
        except (ValueError, ZeroDivisionError) as e:
            raise RuntimeError(f"❌ Invalid values in damping/quantum excitation calculation\n   Error: {e}") from e

        if self.rank == 0:
            print('='*70)
            print('✅ Lattice parameter setup complete')
            print('='*70)
    
    @timeit
    def _set_ramp(self):
        """Set up energy ramp with comprehensive error handling"""
        # Path to energy ramp file
        ramp_path = '_inputs/ramp_Z_overshoot_no_wigglers.pickle'

        # Step 1: Check file exists
        if not os.path.exists(ramp_path):
            raise RuntimeError(f"❌ Ramp file not found: {ramp_path}\n   "
                             f"Please ensure the ramp data file is in the _inputs directory")

        # Step 2: Load ramp data from pickle file
        try:
            if self.rank == 0:
                print(f'Loading energy ramp from {os.path.basename(ramp_path)}')
            with open(ramp_path, 'rb') as f:
                ramp_data = pickle.load(f)
            if self.rank == 0:
                print('✓ Ramp file loaded successfully')
        except pickle.UnpicklingError as e:
            raise RuntimeError(f"❌ Corrupted pickle file: {ramp_path}\n   Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ Failed to load ramp file: {ramp_path}\n   Error: {e}") from e

        # Step 3: Validate ramp data structure
        try:
            if 'turn' not in ramp_data:
                raise KeyError("'turn' key not found in ramp data")

            required_keys = ['time_ramp_s', 'energy_ramp_eV', 'voltage_ramp_V']
            missing_keys = [key for key in required_keys if key not in ramp_data['turn']]
            if missing_keys:
                raise KeyError(f"Missing required keys in ramp data: {missing_keys}")

            t_s = list(ramp_data['turn']['time_ramp_s'])
            energy_ramp_eV = list(ramp_data['turn']['energy_ramp_eV'])
            V_ramp = list(ramp_data['turn']['voltage_ramp_V'])

            # Validate array lengths match
            if not (len(t_s) == len(energy_ramp_eV) == len(V_ramp)):
                raise ValueError(f"Ramp array lengths don't match: "
                               f"time={len(t_s)}, energy={len(energy_ramp_eV)}, voltage={len(V_ramp)}")

            if len(t_s) == 0:
                raise ValueError("Ramp data arrays are empty")

            if self.rank == 0:
                print(f'✓ Ramp data validated: {len(t_s)} time points')
        except KeyError as e:
            raise RuntimeError(f"❌ Invalid ramp data structure: {e}") from e
        except (TypeError, ValueError) as e:
            raise RuntimeError(f"❌ Invalid ramp data values: {e}") from e

        # Step 4: Create energy program
        try:
            self.energy_program = xt.EnergyProgram(
                t_s=t_s,
                kinetic_energy0=energy_ramp_eV
            )
            if self.rank == 0:
                print('✓ Energy program created')
        except Exception as e:
            raise RuntimeError(f"❌ Failed to create energy program\n   Error: {e}") from e
        # Step 5: Apply ramp to lattice or map
        try:
            if self.origin == 'lattice':
                self.line.energy_program = self.energy_program
                cavities_result = self.line.get_elements_of_type(xt.Cavity)[1]
                n_cavities = len(cavities_result)

                if n_cavities == 0:
                    if self.rank == 0:
                        print("⚠️  Warning: No cavity elements found in the lattice")
                else:
                    self.line.functions['fun_v_rf'] = xt.FunctionPieceWiseLinear(x=t_s, y=V_ramp)
                    voltage = self.line.functions['fun_v_rf'](self.line.ref['t_turn_s'])

                    for cavity in cavities_result:
                        self.line[cavity].voltage = voltage / n_cavities

                    if self.rank == 0:
                        print(f'✓ RF voltage ramp applied to {n_cavities} cavities')

                self.line['t_turn_s'] = 0

            elif self.origin == 'map':
                self.line_map.energy_program = self.energy_program
                self.line_map.functions['fun_v_rf'] = xt.FunctionPieceWiseLinear(x=t_s, y=V_ramp)
                voltage = self.line_map.functions['fun_v_rf'](self.line_map.ref['t_turn_s'])
                self.env.elements['ring_map'].voltage_rf[0] = voltage
                self.line_map['t_turn_s'] = 0

                if self.rank == 0:
                    print('✓ RF voltage ramp applied to map')

        except KeyError as e:
            raise RuntimeError(f"❌ Failed to access lattice element: {e}") from e
        except (AttributeError, IndexError) as e:
            raise RuntimeError(f"❌ Invalid lattice structure for ramp application\n   Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ Failed to apply energy ramp\n   Error: {e}") from e

        if self.rank == 0:
            print('='*70)
            print('✅ Energy ramp setup complete')
            print('='*70)
    @timeit
    def _set_map(self):
        if self.origin == 'map':
            self.map =  xt.LineSegmentMap(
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
                        dx = self.dx,
                        dy = self.dy,
                        det_xx=self.det_xx,
                        det_xy=self.det_xy,
                        det_yx=self.det_yx,
                        det_yy=self.det_yy,  
                        damping_rate_x=  self.damping_rate_emit_h,
                        damping_rate_y=  self.damping_rate_emit_v,
                        # In longitudinal all damping goes on the momentum
                        damping_rate_zeta=0,
                        damping_rate_pzeta=2 * self.tw.damping_constants_turns[2],
                        gauss_noise_ampl_px=self.gauss_noise_ampl_px,
                        gauss_noise_ampl_py=self.gauss_noise_ampl_py,
                        gauss_noise_ampl_pzeta=self.gauss_noise_ampl_delta,
                        energy_increment           = -1 * self.eneloss_turn,#M.U0,
                        longitudinal_mode          = 'nonlinear', # needs to be commented for 4D tracking + uncomment betas/qs
                        voltage_rf                 = [self.Vtot], # needs to be commented for 4D tracking + uncomment betas/qs
                        frequency_rf               = [self.freq], # needs to be commented for 4D tracking + uncomment betas/qs
                        lag_rf                     = [180 - np.rad2deg(np.arcsin(self.eneloss_turn/self.Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
                    )
            
            ring_map_no_excit = self.map.copy()
            self.env.elements['ring_map'] = self.map
            ring_map_no_excit.gauss_noise_matrix = 0
            self.lring = xt.Line(elements=[ring_map_no_excit])
            self.lring._needs_rng = True
            self.lring.particle_ref = self.particle_ref.copy()
            tw_check = self.lring.twiss()
            self.lring.correct_trajectory(twiss_table=self.lring.twiss4d())
            self.line_map = self.env.new_line(name='line_map', components=['ring_map'])
            self.line_map.particle_ref = self.particle_ref
 
            
    @timeit
    def _set_ibs(self):
        """Set up intrabeam scattering with error handling"""
        if self.ibs == True:
            try:
                # Step 1: Build tracker and disable radiation temporarily
                self.line.build_tracker()
                ibs_kick = xf.IBSKineticKick(num_slices=self.n_slices_ibs)
                self.line.configure_radiation(model=None)

                # Step 2: Configure IBS
                self.line.configure_intrabeam_scattering(
                    element=ibs_kick,
                    name="ibskick",
                    index=self.index,
                    update_every=1)
                self.line.configure_radiation(model='quantum')

                if self.rank == 0:
                    print(f'✓ IBS configured with lattice (formalism: {self.ibs_formalism})')

            except AttributeError as e:
                raise RuntimeError(f"❌ Failed to configure IBS: lattice not initialized\n   Error: {e}") from e
            except Exception as e:
                raise RuntimeError(f"❌ Failed to configure intrabeam scattering\n   Error: {e}") from e

            # Step 3: Apply IBS to map if needed
            try:
                if self.ibs_formalism == 'nagaitsev':
                    ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=self.n_slices_ibs)
                elif self.ibs_formalism == 'kinetic':
                    ibs_kick = xf.IBSKineticKick(num_slices=self.n_slices_ibs)

                if self.origin == 'map':
                    self.line_map.discard_tracker()
                    self.line_map.append('ibskick_map', ibs_kick)
                    self.line_map.build_tracker()

                    if self.rank == 0:
                        print('✓ IBS kick applied to map')

            except Exception as e:
                raise RuntimeError(f"❌ Failed to apply IBS kick to map\n   Error: {e}") from e

        else:
            if self.rank == 0:
                print('No intrabeam scattering')

        # Step 4: Finalize map configuration
        if self.origin == 'map':
            try:
                self.line_map.particle_ref = self.particle_ref.copy()
                self.line_map._needs_rng = True
            except Exception as e:
                raise RuntimeError(f"❌ Failed to finalize map configuration\n   Error: {e}") from e
    
    @timeit
    def _set_bunch(self):
        """Generate particle bunch with error handling"""
        if self.rank == 0:
            print(f'horizontal emittance: {self.epsnx} m')
            print(f'vertical emittance: {self.epsny} m')

        # Step 1: Generate random distributions
        try:
            rng = np.random.RandomState(42)
            x_norm = rng.randn(self.n_macroparticles)
            px_norm = rng.randn(self.n_macroparticles)
            y_norm = rng.randn(self.n_macroparticles)
            py_norm = rng.randn(self.n_macroparticles)
            zeta = self.sigmaz * (rng.randn(self.n_macroparticles))
            delta = self.sigmae * (rng.randn(self.n_macroparticles))
        except (ValueError, MemoryError) as e:
            raise RuntimeError(f"❌ Failed to generate random particle distributions\n   "
                             f"n_macroparticles={self.n_macroparticles}\n   Error: {e}") from e

        # Step 2: Generate particles (matched or unmatched)
        try:
            if self.bunch == 'matched':
                if self.origin == 'map':
                    self.particles = xp.generate_matched_gaussian_bunch(
                        num_particles=self.n_macroparticles,
                        nemitt_x=self.epsnx,
                        nemitt_y=self.epsny,
                        sigma_z=self.sigmaz,
                        total_intensity_particles=self.Np,
                        line=self.lring,
                        _context=self.context,
                    )
                elif self.origin == 'lattice':
                    self.particles = xp.generate_matched_gaussian_bunch(
                        num_particles=self.n_macroparticles,
                        nemitt_x=self.epsnx,
                        nemitt_y=self.epsny,
                        sigma_z=self.sigmaz,
                        total_intensity_particles=self.Np,
                        line=self.line,
                        _context=self.context,
                    )
                if self.rank == 0:
                    print('✓ Matched Gaussian bunch generated')
            else:
                if self.origin == 'map':
                    self.particles = self.lring.build_particles(
                        _context=self.context,
                        _buffer=None,
                        _offset=None,
                        particle_ref=self.particle_ref,
                        zeta=zeta,
                        delta=delta,
                        x_norm=x_norm,
                        px_norm=px_norm,
                        y_norm=y_norm,
                        py_norm=py_norm,
                        nemitt_x=self.epsnx,
                        nemitt_y=self.epsny,
                        weight=self.Np / self.n_macroparticles)
                elif self.origin == 'lattice':
                    self.particles = self.line.build_particles(
                        _context=self.context,
                        _buffer=None,
                        _offset=None,
                        particle_ref=self.particle_ref,
                        zeta=zeta,
                        delta=delta,
                        x_norm=x_norm,
                        px_norm=px_norm,
                        y_norm=y_norm,
                        py_norm=py_norm,
                        nemitt_x=self.epsnx,
                        nemitt_y=self.epsny,
                        weight=self.Np / self.n_macroparticles)
                if self.rank == 0:
                    print('✓ Unmatched bunch generated')
        except AttributeError as e:
            raise RuntimeError(f"❌ Failed to generate bunch: lattice not properly initialized\n   Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ Failed to generate particle bunch\n   Error: {e}") from e

        # Step 3: Apply jitter if requested
        if self.jitter == True:
            try:
                self.particles.x += np.std(self.particles.x)
                self.particles.y += np.std(self.particles.y)
                if self.rank == 0:
                    print('✓ Jitter applied to particle coordinates')
            except Exception as e:
                raise RuntimeError(f"❌ Failed to apply jitter\n   Error: {e}") from e

        # Step 4: Create phase space plot
        try:
            plot = xplt.PhaseSpacePlot(self.particles)
            plot.fig.suptitle("initial particles distribution")
            plot_file = f"{self.fig_directory}phase_space/initial distribution.png"
            os.makedirs(os.path.dirname(plot_file), exist_ok=True)
            plt.tight_layout()
            plt.savefig(plot_file, dpi=300, bbox_inches='tight')
            plt.close()
            if self.rank == 0:
                print(f'✓ Phase space plot saved: {os.path.basename(plot_file)}')
        except Exception as e:
            # Non-critical error - just warn
            if self.rank == 0:
                print(f"⚠️  Warning: Failed to create phase space plot: {e}")
        
    @timeit
    def _set_wake(self):
        """Set up wake field with comprehensive error handling"""
        # Step 1: Calculate slicing strategy
        try:
            if self.slicing_mode == 'from_first_to_last_particles':
                self.initial_cut_tail_z = np.min(self.particles.zeta)
                self.initial_cut_head_z = np.max(self.particles.zeta)
            elif self.slicing_mode == 'fixed_cuts':
                self.initial_cut_tail_z = np.min(self.particles.zeta) - 0.5 * (np.max(self.particles.zeta) - np.min(self.particles.zeta))
                self.initial_cut_head_z = np.max(self.particles.zeta) + 0.5 * (np.max(self.particles.zeta) - np.min(self.particles.zeta))
        except (AttributeError, ValueError) as e:
            raise RuntimeError(f"❌ Failed to calculate slicing range from particles\n   Error: {e}") from e

        if self.wake == True:
            temp_file = None
            try:
                # Step 2: Check wake file exists
                if not os.path.exists(self.wakefile):
                    raise RuntimeError(f"❌ Wake file not found: {self.wakefile}\n   "
                                     f"Please ensure the wake file is in the correct location")

                # Step 3: Load wake file
                if self.rank == 0:
                    print(f'Loading wake field from {os.path.basename(self.wakefile)}')

                try:
                    T = ascii.read(self.wakefile)
                except Exception as e:
                    raise RuntimeError(f"❌ Failed to read wake file: {self.wakefile}\n   "
                                     f"File may be corrupted or in wrong format\n   Error: {e}") from e

                # Step 4: Process wake data
                try:
                    temp_file = make_unique('temp.txt')
                    np.savetxt(temp_file, np.transpose(np.array(T)))
                    wake_df = xw.read_headtail_file(
                        temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"])

                    if self.rank == 0:
                        print('✓ Wake data loaded and processed')
                except Exception as e:
                    raise RuntimeError(f"❌ Failed to process wake data\n   Error: {e}") from e

                # Step 5: Create wake object
                try:
                    wf_xw = xw.WakeFromTable(wake_df,
                        ["longitudinal", "dipole_x", "dipole_y"])
                    wf_xw.configure_for_tracking(
                        zeta_range=(self.initial_cut_tail_z, self.initial_cut_head_z),
                        num_slices=self.n_slices_wake)

                    if self.rank == 0:
                        print(f'✓ Wake field configured: {self.n_slices_wake} slices')
                except Exception as e:
                    raise RuntimeError(f"❌ Failed to configure wake field\n   Error: {e}") from e

                # Step 6: Apply to lattice or map
                try:
                    if self.origin == 'map':
                        self.line_map.append('wake_field', wf_xw)
                    elif self.origin == 'lattice':
                        self.line.discard_tracker()
                        self.line.append('wake_field', wf_xw)
                        self.line.build_tracker()

                    if self.rank == 0:
                        print('✓ Wake field applied to lattice')
                except Exception as e:
                    raise RuntimeError(f"❌ Failed to apply wake field to lattice\n   Error: {e}") from e

            finally:
                # Always cleanup temp file
                if temp_file and os.path.exists(temp_file):
                    try:
                        os.remove(temp_file)
                    except:
                        pass  # Ignore cleanup errors

        else:
            if self.rank == 0:
                print('No wake field')
    
    @timeit
    def _set_transverse_damper(self):
        """Set up transverse damper with error handling"""
        if not self.transverse_damper:
            if self.rank == 0:
                print('No transverse damper')
            return

        try:
            # Step 1: Create damper element
            t_damper = xw.TransverseDamper(
                gain_x=self.damping_time,
                gain_y=self.damping_time,
                zeta_range=[self.initial_cut_tail_z, self.initial_cut_head_z],
                num_slices=self.n_slices_wake)

            # Step 2: Apply to lattice or map
            if self.origin == 'map':
                self.line_map.append('transverse_damper', t_damper)
            elif self.origin == 'lattice':
                self.line.discard_tracker()
                self.line.append('transverse_damper', t_damper)
                self.line.build_tracker()

            if self.rank == 0:
                print('✓ Transverse damper configured')

        except AttributeError as e:
            raise RuntimeError(f"❌ Failed to configure transverse damper: lattice not initialized\n   Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ Failed to configure transverse damper\n   Error: {e}") from e

    @timeit
    def _set_radiation(self):
        """Configure radiation with error handling"""
        try:
            if self.origin == 'map':
                self.line_map.build_tracker()
                self.line_map.configure_radiation(model='quantum')
            elif self.origin == 'lattice':
                self.line.build_tracker()
                self.line.configure_radiation(model='quantum')

            if self.rank == 0:
                print('✓ Radiation configured (model=quantum)')

        except AttributeError as e:
            raise RuntimeError(f"❌ Failed to configure radiation: lattice not initialized\n   Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ Failed to configure radiation\n   Error: {e}") from e
   
    @timeit
    def _compute_statistics(self, monitor, chunk_size):
        """
        Computes statistics for the current chunk, including tunes.
        """
        n_part = monitor.x.shape[0]  # Number of particles
        self.n_sample = min(1000, n_part)  # Limit to 1000 particles or fewer if n_part < 1000
        # Randomly select 1000 particles
        rng = np.random.default_rng(seed=42)  # Use a fixed seed for reproducibility
        print(n_part, self.n_sample)
        selected_indices = rng.choice(n_part, size=self.n_sample, replace=False) # keep this to choose a different sampling for tune calculation
        # Extract data for the selected particles
        x_sample = monitor.x[selected_indices, :]
        y_sample = monitor.y[selected_indices, :]
        _qx = np.zeros((self.n_sample, chunk_size))  # Initialize arrays for tunes
        _qy = np.zeros((self.n_sample, chunk_size))
        for ii in range(self.n_sample):
            _qx[ii] = np.abs(nl.get_tune(x_sample[ii, :]))
            _qy[ii] = np.abs(nl.get_tune(y_sample[ii, :]))
        stats = {
            "mean_x": np.average(monitor.x, axis=0), # mean horizontal position
            "mean_px": np.average(monitor.px, axis=0), # mean horizontal momentum
            "mean_y": np.average(monitor.y, axis=0), # mean vertical position
            "mean_py": np.average(monitor.py, axis=0), # mean horizontal momentum
            "mean_z": np.average(monitor.zeta, axis=0), # mean longitudinal position
            "sigma_x": np.std(monitor.x, axis=0), # horizontal beam size
            "sigma_y": np.std(monitor.y, axis=0), # vertical beam size
            "sigma_z": np.std(monitor.zeta, axis=0), # bunch length
            "sigma_e": np.std(monitor.delta, axis=0), # energy spread
            "emit_x": emittance(monitor.x, monitor.px, dp=None), # different with emittance function
            "emit_y": emittance(monitor.y, monitor.py, dp=None), # different with emittance function
            "emit_nx": emittance(monitor.x, monitor.px, dp=None) * self.gamma, # different with emittance function
            "emit_ny": emittance(monitor.y, monitor.py, dp=None) * self.gamma, # different with emittance function
            "emit_s": 0.5 * (
                monitor.zeta ** 2 / self.beta_s +
                self.beta_s * monitor.delta ** 2
            ).mean(axis=0), # longitudinal emittance
            "qx": _qx,  # horizontal tune
            "qy": _qy, # vertical tune
        }
        return stats

    @timeit
    def _write_statistics2(self, stats, _bunch):
        """
        Rewrites statistics, including tunes, to the HDF5 file.
        If a dataset already exists, it is deleted and replaced with the new data.
        """
        for stat_name, stat_data in stats.items():
            stat_data = stat_data[stat_data!=0]  # Remove zeros from the data
            # Check if the dataset already exists in the HDF5 file
            if stat_name in _bunch:
                del _bunch[stat_name]  # Delete the existing dataset

            # Create the dataset with the new data
            # print(stat_name, stat_data)
            dset = _bunch.create_dataset(
                stat_name,
                data = stat_data,
                dtype='f',
                compression="gzip",
                compression_opts=9
            )

        # Add metadata attributes
        dset.attrs['Units'] = '[m]' if "mean" in stat_name or "sigma" in stat_name else 'N/A'
        dset.attrs['Description'] = f"{stat_name.replace('_', ' ').capitalize()}"
        if "qx" in stats and "qy" in stats:
            # Handle qx
            if "qx" in self._tunes:
                del self._tunes["qx"]  # Delete the existing dataset
            qx = stats['qx']
            self._tunes.create_dataset(
                "qx",
                data=qx[:, ~np.all(qx == 0, axis=0)],  # Write the full _qx array
                dtype='f',
                compression="gzip",
                compression_opts=9
            )

            # Handle qy
            if "qy" in self._tunes:
                del self._tunes["qy"]  # Delete the existing dataset
            qy = stats['qy']
            self._tunes.create_dataset(
                "qy",
                data=qy[:, ~np.all(qy == 0, axis=0)],  # Write the full _qy array
                dtype='f',
                compression="gzip",
                compression_opts=9
            )
        self.output_data.close()
    
    @timeit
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
    
    @timeit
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
    
    @timeit
    def _track(self):
        """
        Tracks particles and writes statistics to the HDF5 file.
        Divides workload by particles across MPI ranks.
        With comprehensive error handling and particle loss detection.
        """
        # Step 1: Setup tracking context (CPU/GPU/OMP)
        try:
            if self.kernel != 'cpu':
                context = self.context2
                self.particles2 = self.particles.copy(_context=context)
                particles = self.particles2
                if self.origin == 'map':
                    self.line_map.discard_tracker()
                    self.line_map.build_tracker(_context=context)
                elif self.origin == 'lattice':
                    self.line.discard_tracker()
                    self.line.build_tracker(_context=context)
                print(f'Rank {self.rank}: Running on {self.kernel.upper()}')
            else:
                context = self.context
                particles = self.particles
                print(f'Rank {self.rank}: Running on CPU')
        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Failed to setup tracking context\n   Error: {e}") from e

        # Step 2: Divide particles among MPI ranks
        try:
            total_particles = self.n_macroparticles
            particles_per_rank = total_particles // self.size
            start_particle = self.rank * particles_per_rank
            end_particle = start_particle + particles_per_rank
            if self.rank == self.size - 1:  # Handle remainder for the last rank
                end_particle = total_particles

            print(f"Rank {self.rank}: Tracking particles {start_particle} to {end_particle}")
        except (AttributeError, ZeroDivisionError) as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Failed to divide particles among ranks\n   Error: {e}") from e

        # Step 3: Filter particles for this rank
        try:
            mask = (particles.particle_id >= start_particle) & (particles.particle_id < end_particle)
            particles_local = particles.filter(mask)

            if particles_local._num_active_particles == 0:
                raise RuntimeError(f"❌ [Rank {self.rank}] No particles assigned to this rank after filtering")

            print(f"Rank {self.rank}: {particles_local._num_active_particles} particles filtered")
        except AttributeError as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Invalid particle object\n   Error: {e}") from e
        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Failed to filter particles\n   Error: {e}") from e

        # Step 4: Setup chunking and particle sampling for monitoring
        # Track ALL particles but only MONITOR a sample to save memory
        initial_particles = particles_local._num_active_particles
        num_to_monitor = max(1000, int(particles_local._num_active_particles / 100))  # Monitor 1% (min 1000)

        print(f"Rank {self.rank}: Tracking {initial_particles} particles, monitoring {num_to_monitor} (chunked)")

        # Pre-allocate cumulative statistics arrays for ALL turns
        try:
            self.n_sample = min(1000, num_to_monitor)
            cumulative_stats = {
                'qx': np.zeros((self.n_sample, self.n_turns)),
                'qy': np.zeros((self.n_sample, self.n_turns)),
                'mean_x': np.zeros((self.n_turns)),
                'mean_y': np.zeros((self.n_turns)),
                'mean_z': np.zeros((self.n_turns)),
                'mean_px': np.zeros((self.n_turns)),
                'mean_py': np.zeros((self.n_turns)),
                'sigma_x': np.zeros((self.n_turns)),
                'sigma_y': np.zeros((self.n_turns)),
                'sigma_z': np.zeros((self.n_turns)),
                'sigma_e': np.zeros((self.n_turns)),
                'emit_x': np.zeros((self.n_turns)),
                'emit_y': np.zeros((self.n_turns)),
                'emit_nx': np.zeros((self.n_turns)),
                'emit_ny': np.zeros((self.n_turns)),
                'emit_s': np.zeros((self.n_turns)),
            }
        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Failed to allocate statistics arrays\n   Error: {e}") from e

        # Step 5: Track particles in chunks (reduces memory footprint)
        try:
            pbar = tqdm(range(self.n_chunk), desc=f"Rank {self.rank} tracking")

            for i_chunk in pbar:
                # Calculate turn range for this chunk
                i1 = i_chunk * self.chunk_size
                i2 = min((i_chunk + 1) * self.chunk_size, self.n_turns)  # Handle last chunk
                actual_chunk_size = i2 - i1

                pbar.set_description(f"Rank {self.rank}: turns {i1}-{i2}")

                # Create monitor for THIS CHUNK only (saves memory!)
                self.monitor = xt.ParticlesMonitor(
                    _context=context,
                    start_at_turn=i1,
                    stop_at_turn=i2,
                    num_particles=num_to_monitor  # Monitor only sample of particles
                )

                # Track ALL particles for this chunk (but only monitor sample)
                if self.origin == 'map':
                    self.line_map.enable_time_dependent_vars = True
                    self.line_map.track(
                        particles_local,
                        num_turns=actual_chunk_size,
                        turn_by_turn_monitor=self.monitor,
                        with_progress=False
                    )
                elif self.origin == 'lattice':
                    self.line.enable_time_dependent_vars = True
                    self.line.track(
                        particles_local,
                        num_turns=actual_chunk_size,
                        turn_by_turn_monitor=self.monitor,
                        with_progress=False
                    )

                # Compute statistics for this chunk
                stats_chunk = self._compute_statistics(self.monitor, actual_chunk_size)

                # Store chunk results in cumulative arrays
                for key in stats_chunk.keys():
                    if key in ['qx', 'qy']:
                        cumulative_stats[key][:, i1:i2] = stats_chunk[key]
                    else:
                        cumulative_stats[key][i1:i2] = stats_chunk[key]

            # Check for particle losses after all chunks
            final_particles = particles_local._num_active_particles
            if final_particles < initial_particles:
                lost = initial_particles - final_particles
                loss_pct = 100 * lost / initial_particles
                print(f"⚠️  [Rank {self.rank}] Warning: {lost} particles lost ({loss_pct:.2f}%)")

            # Check for NaN/Inf in particle coordinates
            if np.any(~np.isfinite(particles_local.x)) or np.any(~np.isfinite(particles_local.px)):
                raise RuntimeError(f"❌ [Rank {self.rank}] NaN or Inf detected in particle coordinates after tracking")

            print(f"Rank {self.rank}: Tracking complete ({final_particles}/{initial_particles} particles survived)")

        except KeyboardInterrupt:
            print(f"\n⚠️  [Rank {self.rank}] Tracking interrupted by user")
            raise RuntimeError(f"Tracking interrupted by user at rank {self.rank}") from None
        except RuntimeError as e:
            # Re-raise RuntimeErrors (like NaN detection)
            raise
        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] Tracking failed at chunk {i_chunk}\n   Error: {e}") from e

        # Step 6: Use cumulative statistics (already computed chunk by chunk)
        stats = cumulative_stats
        print(f"Rank {self.rank}: All statistics computed and combined")

        # Step 7: Gather statistics from all ranks (MPI collective operation)
        try:
            all_stats = MPI.COMM_WORLD.gather(stats, root=0)
        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] MPI gather operation failed\n   "
                             f"This may indicate a failure on another rank\n   Error: {e}") from e

        # Step 8: Combine and write statistics on rank 0
        if self.rank == 0:
            try:
                combined_stats = self._combine_statistics(all_stats)
                self._write_statistics2(combined_stats, self._bunch)
                print(f"[Rank 0] ✓ Statistics written to HDF5 file")
            except Exception as e:
                raise RuntimeError(f"❌ [Rank 0] Failed to combine/write statistics\n   Error: {e}") from e

        # Step 9: Synchronize all ranks
        try:
            MPI.COMM_WORLD.Barrier()
        except Exception as e:
            raise RuntimeError(f"❌ [Rank {self.rank}] MPI barrier failed\n   Error: {e}") from e


    def _combine_statistics(self, all_stats):
        """
        Combines statistics from all ranks.
        """
        combined_stats = {}
        for stat_name in all_stats[0].keys():
            if isinstance(all_stats[0][stat_name], np.ndarray):
                combined_stats[stat_name] = np.concatenate([stats[stat_name] for stats in all_stats], axis=0)
            else:
                combined_stats[stat_name] = sum(stats[stat_name] for stats in all_stats)
        return combined_stats