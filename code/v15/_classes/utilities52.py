'''
Author: Adnan Ghribi
Date: 2023-10-03
Description: This file contains utility functions for the v11 classes.
'''

# Import the necessary packages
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
# from scipy.ndimage.filters import gaussian_filter
# import seaborn as sns
# try:
mpi = False
if mpi == True:
    from mpi4py import MPI
# except:
else:
    print('mpi4py not installed, running in single process mode')
    class MPI:
        COMM_WORLD = None
        @staticmethod
        def Get_rank():
            return 0
        @staticmethod
        def Get_size():
            return 1
        @staticmethod
        def Allreduce(sendbuf, recvbuf, op, comm):
            return sendbuf
#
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
        inputs_tab = json.load(open(self.filename))
        # define variables
        self.C = inputs_tab['C']['value'] # circumference [m]
        self.Np = inputs_tab['Np'][mode] # number of particles per bunch
        self.Nb = inputs_tab['Nb'][mode] # number of bunches
        self.Etot = inputs_tab['E']['injection'] # energy at injection [eV]
        self.epsnx = inputs_tab['bunch']['epsnx']['value'] # normalised horizontal emittance [m]
        self.epsny = inputs_tab['bunch']['epsny']['value'] # normalised horizontal emittance [m]
        self.sigmaz = inputs_tab['bunch']['sigmaz']['value'] # bunch length at injection [m]
        self.sigmae = inputs_tab['bunch']['sigmae']['value'] # energy spread at injection
        self.Qx = inputs_tab['optics']['Qx'][mode] # horizontal tune
        self.Qy = inputs_tab['optics']['Qy'][mode] # vertical tune
        self.chix = inputs_tab['optics']['chix'][mode] # horizontal chromaticity
        self.chiy = inputs_tab['optics']['chiy'][mode] # horizontal chromaticity
        self.alpha = inputs_tab['optics']['alpha'][mode] # momentum compaction
        self.I2 = inputs_tab['optics']['I2'][mode] # 2nd synchrotron integral
        self.I3 = inputs_tab['optics']['I3'][mode] # 3rd synchrotron integral
        self.I5 = inputs_tab['optics']['I5'][mode] # 5th synchrotron integral
        self.I6 = 0 # 6th synchrotron integral
        self.dpt = inputs_tab['optics']['dpt'][mode] # maximum energy acceptance at injection
        self.damp_xy = inputs_tab['optics']['damp_xy'][mode] # transverse damping time at injection energy
        self.damp_s = inputs_tab['optics']['damp_s'][mode] # longitudinal damping time at injection energy
        self.coupling = inputs_tab['optics']['coupling'][mode] # horizontal vertical coupling
        self.Cq = 3.8319e-13
        self.Cgamma = 8.846e-05
        self.Erest = 510998.9499961642 # rest energy [eV]
        self.Egain = 0 # energy gain [eV]
        self.freq = inputs_tab['RF']['RF_freq'][mode] # RF frequency [Hz]
        self.Vtot = inputs_tab['RF']['Vtot'][mode] # total cavities voltage [eV]
        self.Qs = inputs_tab['RF']['Qs_inj'][mode] # synchronous tune at injection
        self.phi_s = inputs_tab['RF']['phis_inj'][mode] # synchronous phase at injection
    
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
    Usage:
    _inputs = {
    'bunch_intensity' : bunch_intensity,
    'n_turns' : n_turns, # number of turns
    'n_macroparticles' : n_macroparticles,
    'optics_file' : fodo_json, # optics file in json format
    'ibs' : ibs, # boolean
    'wake' : wake, # boolean
    'detuning' : detuning, # boolean
    'dispersion' : dispersion, # boolean
    'origin' : origin, # can be "map" or "lattice" for tracking through the whole lattice or the linear map
    'kernel': kernel, # kernel to be used, can be 'cpu' or 'gpu' or 'omp'
    'comp' : 'bench',
    'comment': 'no wake, no gaussian noise, no dispersion, no detuning'
}
    '''
    # initialize the class
    @timeit
    def __init__(self, _inputs=None, **kw):
        print('== loading inputs ==\n')
        if _inputs is not None:
            self._inputs = _inputs
            for key, value in _inputs.items():
                setattr(self, key, value)
        else:
            print('Some input parameters are missing')
            
        self._set_defaults()
        
        self._set_path()  # Initialize paths and HDF5 file before setting parameters
        print('\n== setting parameters ==')
        # if os.path.exists(self.output_xsuite_file):
        #     self._load_xsuite_inputs(self.xsuite_inputs)
        # else:
        self._set_params()
        print('\n== setting line ==\n')
        self._set_line_param()
        print('\n== calculating one turn map ==')
        self._set_map()
        print('\n== setting IBS ==\n')
        self._set_ibs()
        print('\n== creating bunch ==')
        self._set_bunch()
        # if self.wake == True:
        print('\n== setting wake ==')
        self._set_wake()
        if self.transverse_damper == True:
            print('\n== setting transverse damper ==')
            self._set_transverse_damper()
        # print('\n== setting monitor ==')
        # self._set_monitor()
        print('\n== setting radiation ==\n')
        self._set_radiation()
            # self._save_xsuite_parameters() # save xsuite line, bunch and reference particle - does not work when wake is active
        print('\n== tracking ==\n')
        self._track()
    
    @timeit
    def _set_defaults(self):
        # input files
        self.input_dir = '_inputs/'
        self.optics_file = self.input_dir + 'heb_ring_withcav.json' # optics file
        self.mass =xp.ELECTRON_MASS_EV # mass of the particle
        self.q0 = -1 # charge of the particle
        self.wakefile = self.input_dir + 'heb_wake_round_cu_30.0mm.csv' # wake file
        self.output_xsuite_file = self.input_dir + 'xsuite_inputs.json' # output file for xsuite inputs
        # slicing parameters
        self.n_slices_wake = 500
        self.slicing_mode = 'fixed_cuts' # can be 'fixed_cuts' or 'from_first_to_last_particles'
        self.fixed_cuts_perc_min_max = 0.50
        # chunk size for tracking
        # self.chunk_size = self.n_turns / 100
        # if self.n_turns <= 10:
        #     self.n_chunk = self.n_turns
        # elif self.n_turns <= 100:
        #     self.n_chunk = int(np.ceil(self.n_turns / 10))
        # else:
        #     self.n_chunk = 6000
        self.chunk_size = 10#int(np.ceil(self.n_turns / self.n_chunk))
        self.n_chunk = int(np.ceil(self.n_turns / self.chunk_size))
        # if self.n_turns <= 10:
        #     self.n_chunk = 1
        # elif self.n_turns <= 100:
        #     self.n_chunks = 10
        # IBS parameters
        self.n_slices_ibs = 50
        self.ibs_formalism = 'nagaitsev' # can be 'nagaitsev' or 'kinetic'
        # bunch parameters
        self.bunch = 'matched' # can be 'matched' or 'unmatched'
        # print(self._inputs)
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
            print('Riunning in single CPU mode')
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
            self.res_directory = parent_dir + '/_results/results_ccin2p3/' + self.dir_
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
        self.output_statistics_file = self.data_directory + 'output_statistics.h5'
        # self.input_parameters = self.data_directory + 'input_parameters.h5'
        # while os.path.exists(self.output_statistics_file):
            # self.output_statistics_file = make_unique(self.data_directory + 'output_statistics.h5')
            # print(f"File {self.data_directory + 'output_statistics.h5'} already exists. Renaming to {self.output_statistics_file}")
            
        # Initialize the HDF5 file and groups
        if MPI.COMM_WORLD:
            comm = MPI.COMM_WORLD
            self.rank = comm.Get_rank()
            self.size = comm.Get_size()
            self.output_data = h5py.File(self.output_statistics_file, "w", driver='mpio', comm=comm)
        else:
            self.rank = 0
            self.size = 1
            self.output_data = h5py.File(self.output_statistics_file, "w", libver="latest", swmr=True)
        # Create groups in the HDF5 file
        self._metadata = self.output_data.create_group("metadata")
        self._inputs_group = self.output_data.create_group("inputs")
        self._bunch = self.output_data.create_group("bunch")
        self._slices = self.output_data.create_group("slices")
        self._tunes = self.output_data.create_group("tunes")
        self._moments_group = self.output_data.create_group("moments")
    
    @timeit
    def _set_line_param(self):
        self.line = xt.Line.from_json(self.optics_file) # import lattice
        self.particle_ref = xp.Particles(mass0=self.mass, q0=self.q0, gamma0=self.gamma) # define reference particle
        self.line.particle_ref  = self.particle_ref # assign reference particle to the line
        self.line.slice_thick_elements( slicing_strategies=[
        # Slicing with thin elements
            xt.Strategy(slicing=xt.Teapot(2)), # (1) Default applied to all elements
            xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Bend), # (2) Selection by element type
            xt.Strategy(slicing=xt.Teapot(5), element_type=xt.Quadrupole),  # (4) Selection by element type
            xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Sextupole),  # (4) Selection by element type
        ])
        print('building tracker')
        self.line.build_tracker() # build the tracker
        print('configuring radiation')
        self.line.configure_radiation(model='mean') # configure radiation
        self.env = self.line.env
        print('calculating twiss')
        self.tw = self.line.twiss(method="6d", eneloss_and_damping=True) # get twiss parameters
        self.C = self.tw.s[-1] # circumference
        self.qx = self.tw.qx # horizontal tune
        self.qy = self.tw.qy # vertical tune
        self.dqx = self.tw.dqx # horizontal chromaticity
        self.dqy = self.tw.dqy # vertical chromaticity
        self.eneloss_turn = self.tw.eneloss_turn
        df = self.tw.to_pandas() # convert to pandas dataframe
        betax_0 = self.C / (2*np.pi*self.tw.qx) # betax from the tune
        # betay_0 = self.param.C / (2*np.pi*self.params.Qy) # betax from the tune
        # the 10 closest values to the betax_0
        df['distance'] = abs(df.betx - betax_0)
        closest = df.nsmallest(10, 'distance')
        closest = closest.drop('distance', axis=1)
        self.index = closest.dx.idxmin()
        self.betax = closest.betx[self.index] # horizontal beta from the twiss
        self.betay = closest.bety[self.index] # vertical beta from the twiss
        self.alphax = closest.alfx[self.index] # horizontal alpha from the twiss
        self.alphay = closest.alfy[self.index] # vertical alpha from the twiss
        self.gammax = (1.0 + self.alphax**2) / self.betax # horizontal gamma from the twiss
        self.gammay = (1.0 + self.alphay**2) / self.betay # vertical gamma ffrom the twiss
        self.beta_s = self.tw.bets0
        if self.dispersion==True:
            self.dx = closest.dx[self.index] # horizontal dispersion from the twiss
            self.dy = closest.dy[self.index] # vertical dispersion from the twiss
        else:
            self.dx = 0
            self.dy = 0
        # get amplitude detuning coefficients
        if self.detuning==True:
            print('Extracting detuning coefficients')
            det_= self.line.get_amplitude_detuning_coefficients(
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
        else:
            self.det_xx = 0
            self.det_yy = 0
            self.det_xy = 0
            self.det_yx = 0
        # get synchrotron parameters
        self.damping_rate_emit_h = 2 * self.tw.damping_constants_turns[0] # horizontal damping rate
        self.damping_rate_emit_v = 2 * self.tw.damping_constants_turns[1] # horizontal damping rate
        self.damping_rate_emit_zeta = 2 * self.tw.damping_constants_turns[2] # longitudinal damping rate
        # Compute gaussian noise amplitudes to model quantum excitation
        if self.gaussian_noise==True:
            self.gauss_noise_ampl_px = 2 * np.sqrt(self.tw.eq_gemitt_x * self.damping_rate_emit_h / self.tw.betx[self.index])
            self.gauss_noise_ampl_x = 0
            self.gauss_noise_ampl_py = 2 * np.sqrt(self.tw.eq_gemitt_y * self.damping_rate_emit_h / self.tw.bety[self.index])
            self.gauss_noise_ampl_y = 0.
            self.gauss_noise_ampl_delta = 2 * np.sqrt(self.tw.eq_gemitt_zeta * self.damping_rate_emit_zeta / self.tw.bets0)
    
    @timeit
    def _set_map(self):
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
    
    @timeit
    def _set_ibs(self):
        if self.ibs == True:
            ibs_kick = xf.IBSKineticKick(num_slices=self.n_slices_ibs)
            self.line.configure_intrabeam_scattering(element=ibs_kick, 
                                                     name="ibskick", 
                                                     index=self.index, 
                                                     update_every=1)
            if self.ibs_formalism == 'nagaitsev':
                ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=self.n_slices_ibs)
            elif self.ibs_formalism == 'kinetic':
                ibs_kick = xf.IBSKineticKick(num_slices=self.n_slices_ibs)
            self.line_map = self.env.new_line(name='line_map', components=['ring_map', 'ibskick'])
        else:
            self.line_map = self.env.new_line(name='line_map', components=['ring_map'])
        
        self.line_map.particle_ref = self.particle_ref.copy()
        self.line_map._needs_rng = True
    
    @timeit
    def _set_bunch(self):
        print(f'horizontal emittance: {self.epsnx} m')
        print(f'vertical emittance: {self.epsny} m')
        rng = np.random.RandomState(42)
        x_norm = rng.randn(self.n_macroparticles)
        px_norm = rng.randn(self.n_macroparticles)
        y_norm = rng.randn(self.n_macroparticles)
        py_norm = rng.randn(self.n_macroparticles)
        zeta = self.sigmaz * (rng.randn(self.n_macroparticles))
        delta = self.sigmae * (rng.randn(self.n_macroparticles))
        if self.bunch == 'matched':
            self.particles = xp.generate_matched_gaussian_bunch(
                num_particles=self.n_macroparticles,
                nemitt_x=self.epsnx,
                nemitt_y=self.epsny,
                sigma_z=self.sigmaz,
                total_intensity_particles=self.Np,
                line=self.lring,
                _context=self.context,
            )
        else:
            self.particles = self.lring.build_particles(
                _context=self.context,#xo.ContextCpu(), 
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
                weight=self.Np/self.n_macroparticles)
        if self.jitter == True:
            self.particles.x += np.std(self.particles.x)
            # self.particles.px += np.std(self.particles.px)
            self.particles.y += np.std(self.particles.y)
            # self.particles.py += np.std(self.particles.py)

        plot = xplt.PhaseSpacePlot(self.particles)
        plot.fig.suptitle("initial particles distribution");
        plot_file = f"{self.fig_directory}phase_space/initial distribution.png"
        os.makedirs(os.path.dirname(plot_file), exist_ok=True)
        plt.tight_layout()
        plt.savefig(plot_file, dpi=300, bbox_inches = 'tight')
        plt.close()
        
    @timeit
    def _set_wake(self):
        # slicing strategy
        if self.slicing_mode == 'from_first_to_last_particles':
            self.initial_cut_tail_z = np.min(self.particles.zeta) 
            self.initial_cut_head_z = np.max(self.particles.zeta)
        elif self.slicing_mode == 'fixed_cuts':
            self.initial_cut_tail_z = np.min(self.particles.zeta) - 0.5*(np.max(self.particles.zeta)-np.min(self.particles.zeta))
            self.initial_cut_head_z = np.max(self.particles.zeta) + 0.5*(np.max(self.particles.zeta)-np.min(self.particles.zeta))
        #
        if self.wake == True:
            T = ascii.read(self.wakefile)
            temp_file = make_unique('temp.txt')
            np.savetxt(temp_file, np.transpose(np.array(T)))
            wake_df = xw.read_headtail_file(
                temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"])
            wf_xw = xw.WakeFromTable(wake_df,
                ["longitudinal", "dipole_x", "dipole_y"])
            wf_xw.configure_for_tracking(
                zeta_range=(self.initial_cut_tail_z, self.initial_cut_head_z),
                num_slices=self.n_slices_wake)
            os.remove(temp_file)
            self.line_map.append('wake_field', wf_xw)
        else:
            print('No wake field')
    
    @timeit
    def _set_transverse_damper(self):
        t_damper = xw.TransverseDamper(
            gain_x = self.damping_time, 
            gain_y = self.damping_time, 
            zeta_range =[self.initial_cut_tail_z, self.initial_cut_head_z],
            num_slices = self.n_slices_wake)
        self.line_map.append('transverse_damper', t_damper)
        
    # @timeit
    # def _set_monitor(self):
    #     # self.emit_mon = xc.EmittanceMonitor.install(line=self.line_map, 
    #     #                         name="EmittanceMonitor", 
    #     #                         at=0, stop_at_turn=self.n_turns)
    #     # particle_monitor_mask = np.zeros(self.n_macroparticles, dtype=bool),
    #     # particle_monitor_mask[:int(0.05 * self.n_macroparticles)] = True
    #     # mask = np.zeros(self.n_macroparticles, dtype=bool)
    #     # n_select = int(0.05 * self.n_macroparticles)
    #     # selected_indices = np.random.choice(self.n_macroparticles, size=n_select, replace=False)
    #     # mask[selected_indices] = True
    #     # self.coll_monitor = xw.CollectiveMonitor(
    #     #     base_file_name='statistics',
    #     #     monitor_bunches=True,
    #     #     monitor_slices=False,
    #     #     monitor_particles=False,
    #     #     flush_data_every=int(100),
    #     #     stats_to_store = [
    #     #         'mean_x', 'mean_px', 'mean_y', 'mean_py', 'mean_zeta',
    #     #         'mean_delta', 'sigma_x', 'sigma_y', 'sigma_zeta',
    #     #         'sigma_px', 'sigma_py', 'sigma_delta',
    #     #         'epsn_x', 'epsn_y', 'epsn_zeta', 'num_particles'],
    #     #     backend='hdf5',
    #     #     zeta_range=(self.initial_cut_tail_z, self.initial_cut_head_z),
    #     #     num_slices=self.n_slices_wake,
    #     #     # particle_monitor_mask = particle_monitor_mask,
    #     #     bunch_spacing_zeta=self.C
    #     # )
    #     # self.line_map.append('coll_monitor', self.coll_monitor)
    #     self.monitor = xt.ParticlesMonitor(_context=self.context,
    #                         start_at_turn=0, stop_at_turn=self.n_turns,
    #                         num_particles=self.n_macroparticles)
    #     self.line_map.append('monitor', self.monitor)
    
    def _set_monitor(self):
        """
        Sets up the monitor to track only a subset of macroparticles.
        """
        # Define the subset size (e.g., 1,000 particles)
        subset_size = 1000
        n_particles = self.n_macroparticles

        # Randomly select a subset of particle indices
        selected_indices = np.random.choice(n_particles, size=min(subset_size, n_particles), replace=False)

        # Create a mask for the selected particles
        particle_monitor_mask = np.zeros(n_particles, dtype=bool)
        particle_monitor_mask[selected_indices] = True

        # Initialize the monitor with the mask
        self.monitor = xt.ParticlesMonitor(
            _context=self.context,
            start_at_turn=0,
            stop_at_turn=self.n_turns,
            num_particles=int(self.n_macroparticles/100),
            # particle_id_range=selected_indices,  # Optional: Specify particle ID range
        )
        # Append the monitor to the line map
        self.line_map.append('monitor', self.monitor)
        
    @timeit
    def _set_radiation(self):
        self.line_map.build_tracker()
        self.line_map.configure_radiation(model='quantum')
   
    def _load_xsuite_data(self):
        """
        Load the XSuite line, reference particle, and bunch from a JSON file.

        Parameters:
            input_file (str): Path to the input JSON file.

        Returns:
            line (xt.Line): The loaded XSuite line object.
            reference_particle (xp.Particles): The loaded reference particle.
            bunch (xp.Particles): The loaded particle bunch.
        """
        # Load the JSON file
        with open(self.output_xsuite_file, "r") as f:
            data = json.load(f)

        # Deserialize the line, reference particle, and bunch
        self.line_map = xt.Line.from_dict(data["line"])
        self.particle_ref = xp.Particles.from_dict(data["reference_particle"])
        self.bunch = xp.Particles.from_dict(data["bunch"])

    @timeit
    def _save_xsuite_parameters(self):
        """
        Save the XSuite line, reference particle, and bunch to a JSON file.

        Parameters:
            line (xt.Line): The XSuite line object.
            reference_particle (xp.Particles): The reference particle.
            bunch (xp.Particles): The particle bunch.
            output_file (str): Path to the output JSON file.
        """
        # Serialize the line, reference particle, and bunch
        data = {
            "line": self.line_map.to_dict(),
            "reference_particle": self.particle_ref.to_dict(),
            "bunch": self.bunch.to_dict()
        }

        # Save to JSON file
        with open(self.output_xsuite_file, "w") as f:
            json.dump(data, f, indent=4)

        print(f"Data saved to {self.output_xsuite_file}")
    
    # @timeit
    def _compute_statistics(self, monitor, chunk_size):
        """
        Computes statistics for the current chunk, including tunes.
        """
        n_part = monitor.x.shape[0]  # Number of particles
        n_sample = min(1000, n_part)  # Limit to 1000 particles or fewer if n_part < 1000
        # Randomly select 1000 particles
        rng = np.random.default_rng(seed=42)  # Use a fixed seed for reproducibility
        selected_indices = rng.choice(n_part, size=self.n_sample, replace=False)
        # Extract data for the selected particles
        x_sample = monitor.x[selected_indices, :]
        y_sample = monitor.y[selected_indices, :]
        _qx = np.zeros((self.n_sample, chunk_size))  # Initialize arrays for tunes
        _qy = np.zeros((self.n_sample, chunk_size))
        # print(f"initial qx: {_qx}")
        # print(f"initial qy: {_qy}")
        # Calculate tunes for each particle
        # print(f"i1: {i1}, i2: {i2}")
        for ii in range(self.n_sample):
            _qx[ii] = np.abs(nl.get_tune(x_sample[ii, :]))
            _qy[ii] = np.abs(nl.get_tune(y_sample[ii, :]))
        # for ii in np.arange(n_sample):
            # print(f"i1: {i1}, i2: {i2}")
            # print(f"monitor.x[{ii}, {i1}:{i2}]: {monitor.x[ii, :]}")
            # print(f"monitor.y[{ii}, {i1}:{i2}]: {monitor.y[ii, :]}")
            # _qx[ii] = np.abs(nl.get_tune(monitor.x[ii, :]))
            # _qy[ii] = np.abs(nl.get_tune(monitor.y[ii, :]))
            # print(f"_qx[{ii}, {i1}:{i2}]: {_qx[ii, i1:i2]}")
            # print(f"i1: {i1}, i2: {i2}")
            # print(f"tune_x: {np.abs(nl.get_tune(monitor.x[ii, :]))}", _qx[ii, i1:i2], len(_qx[ii, i1:i2]))
            # print(f"tune_x: {np.abs(nl.get_tune(monitor.y[ii, :]))}", _qy[ii, i1:i2], len(_qy[ii, i1:i2]))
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
            "emit_x": 0.5 * (
                self.gammax * monitor.x ** 2 +
                2 * self.alphax * monitor.x * monitor.px +
                self.betax * monitor.px ** 2
            ).mean(axis=0), # horizontal geometric emittance
            "emit_y": 0.5 * (
                self.gammay * monitor.y ** 2 +
                2 * self.alphay * monitor.y * monitor.py +
                self.betay * monitor.py ** 2
            ).mean(axis=0), # vertical geometric emittance
            "emit_nx": 0.5 * (
                self.gammax * monitor.x ** 2 +
                2 * self.alphax * monitor.x * monitor.px +
                self.betax * monitor.px ** 2
            ).mean(axis=0) * self.gamma, # horizontal normalized emittance
            "emit_ny": 0.5 * (
                self.gammay * monitor.y ** 2 +
                2 * self.alphay * monitor.y * monitor.py +
                self.betay * monitor.py ** 2
            ).mean(axis=0) * self.gamma, # vertical normalized emittance
            "emit_s": 0.5 * (
                monitor.zeta ** 2 / self.beta_s +
                self.beta_s * monitor.delta ** 2
            ).mean(axis=0), # longitudinal emittance
            "qx": _qx,  # horizontal tune
            "qy": _qy, # vertical tune
        }
        return stats

    # @timeit
    def _write_statistics(self, stats, _bunch, chunk_size, rank, qx, qy):
        """
        Writes statistics, including tunes, to the HDF5 file.
        """
        for stat_name, stat_data in stats.items():
            # print(f"Writing dataset: {stat_name}, shape: {stat_data.shape}")
            # print(f"Existing datasets in _bunch: {list(_bunch.keys())}")
            if stat_name in _bunch:
                dset = _bunch[stat_name]
                # Resize the dataset to accommodate new data
                if stat_data.ndim == 1:
                    dset.resize((dset.shape[0] + stat_data.shape[0],))
                elif stat_data.ndim == 2:
                    dset.resize((dset.shape[0] + stat_data.shape[0], stat_data.shape[1]))

                # Write the rank-specific chunk in MPI mode or the full chunk in single-process mode
                if MPI.COMM_WORLD:
                    dset[rank * chunk_size:(rank + 1) * chunk_size] = stat_data
                else:
                    dset[-stat_data.shape[0]:] = stat_data
            else:
                # Create the dataset if it doesn't exist
                if stat_data.ndim == 1:
                    dset = _bunch.create_dataset(
                        stat_name,
                        shape=(stat_data.shape[0],),  # Initialize with the shape of the first chunk
                        maxshape=(None,),  # Allow resizing
                        dtype='f',
                        compression="gzip",
                        compression_opts=9
                    )
                elif stat_data.ndim == 2:
                    dset = _bunch.create_dataset(
                        stat_name,
                        shape=(stat_data.shape[0], stat_data.shape[1]),
                        maxshape=(None, stat_data.shape[1]),
                        dtype='f',
                        compression="gzip",
                        compression_opts=9
                    )

                # Write the data
                dset[:] = stat_data

            # Add metadata attributes
            dset.attrs['Units'] = '[m]' if "mean" in stat_name or "sigma" in stat_name else 'N/A'
            dset.attrs['Description'] = f"{stat_name.replace('_', ' ').capitalize()}"

        # Save tunes in the "tunes" group
        # if "qx" in stats and "qy" in stats:
        #     # Handle qx
        #     if "qx" not in self._tunes:
        #         # Create the dataset if it doesn't exist
        #         self._tunes.create_dataset(
        #             "qx",
        #             data=stats["qx"],
        #             maxshape=(None, qx.shape[1]),  # Allow resizing along the first dimension
        #             chunks=True
        #         )
        #     else:
        #         # Append new data to the existing dataset
        #         dset_qx = self._tunes["qx"]
        #         old_size = dset_qx.shape[0]
        #         new_size = old_size + qx.shape[0]
        #         dset_qx.resize((new_size, qx.shape[1]))
        #         dset_qx[old_size:new_size, :] = qx

        #     # Handle qy
        #     if "qy" not in self._tunes:
        #         # Create the dataset if it doesn't exist
        #         self._tunes.create_dataset(
        #             "qy",
        #             data=qx,
        #             maxshape=(None, qx.shape[1]),  # Allow resizing along the first dimension
        #             chunks=True
        #         )
        #     else:
        #         # Append new data to the existing dataset
        #         dset_qy = self._tunes["qy"]
        #         old_size = dset_qy.shape[0]
        #         new_size = old_size + qy.shape[0]
        #         dset_qy.resize((new_size, qy.shape[1]))
        #         dset_qy[old_size:new_size, :] = qy
            # Completely rewrite _qx and _qy in the "tunes" group
        if "qx" in stats and "qy" in stats:
            # Handle qx
            if "qx" in self._tunes:
                del self._tunes["qx"]  # Delete the existing dataset
            self._tunes.create_dataset(
                "qx",
                data=qx,  # Write the full _qx array
                dtype='f',
                compression="gzip",
                compression_opts=9
            )

            # Handle qy
            if "qy" in self._tunes:
                del self._tunes["qy"]  # Delete the existing dataset
            self._tunes.create_dataset(
                "qy",
                data=qy,  # Write the full _qy array
                dtype='f',
                compression="gzip",
                compression_opts=9
            )

    def _write_statistics2(self, stats, _bunch):
        """
        Rewrites statistics, including tunes, to the HDF5 file.
        If a dataset already exists, it is deleted and replaced with the new data.
        """
        for stat_name, stat_data in stats.items():
            # stat_data = np.array(stat_data)  # Ensure the data is a NumPy array
            stat_data = stat_data[stat_data!=0]  # Remove zeros from the data
            # print(f"Writing dataset: {stat_name}, shape: {stat_data.shape}")
            # print(stat_data)
            # Check if the dataset already exists in the HDF5 file
            if stat_name in _bunch:
                del _bunch[stat_name]  # Delete the existing dataset

            # Create the dataset with the new data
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
        # with open(self.data_directory + 'bunch.h5', 'rb') as src, open(self.data_directory + 'temp_bunch.h5', 'wb') as dst:
        #     dst.write(src.read())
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
     
    # @timeit
    # def _plot_phase_space(self, monitor, turn):
    #     """
    #     Plots the phase space distribution of particles.

    #     Parameters:
    #         particles (xp.Particles): The particle bunch.
    #         turn (int): The current turn number.
    #         output_dir (str): Directory to save the plots.
    #     """
    #     # Create phase space plots
    #     # fig, axs = plt.subplots(1, 2, figsize=(12, 6))

    #     # # Plot x vs px
    #     # axs[0].scatter(monitor.x, monitor.px, s=1, alpha=0.5)
    #     # axs[0].set_title(f"Phase Space: x vs px (Turn {turn})")
    #     # axs[0].set_xlabel("x [m]")
    #     # axs[0].set_ylabel("px [rad]")
    #     # axs[0].grid(True)

    #     # # Plot y vs py
    #     # axs[1].scatter(monitor.y, monitor.py, s=1, alpha=0.5)
    #     # axs[1].set_title(f"Phase Space: y vs py (Turn {turn})")
    #     # axs[1].set_xlabel("y [m]")
    #     # axs[1].set_ylabel("py [rad]")
    #     # axs[1].grid(True)
    #     filter_not_nan = np.where((~np.isnan(monitor.x)) & (~np.isnan(monitor.xp)))[0]
    #     H, xedges, yedges = np.histogram2d(monitor.x[filter_not_nan]*1e6, monitor.xp[filter_not_nan]*1e9, bins=100)
    #     H = np.rot90(H)
    #     H = np.flipud(H)
    #     Hmasked = np.ma.masked_where(H==0,H) 
    #     Hsmoothed = gaussian_filter(H, sigma=10)
    #     sns.set(style="white", color_codes=True)
    #     g = sns.jointplot(x=monitor.x[filter_not_nan]*1e6, y=monitor.xp[filter_not_nan]*1e9, kind="hist", color="#9aacb0", cmap="cubehelix_r")#, discrete=(False, False))
    #     g.ax_joint.pcolormesh(xedges, yedges, Hsmoothed, cmap='cubehelix_r')
    #     # g.plot_joint(sns.kdeplot, fill=True, cmap="cubehelix_r", levels=200)
    #     g.ax_joint.axvline(0, linewidth=0.5, linestyle="--", color="#03051A")
    #     g.ax_joint.axhline(0, linewidth=0.5, linestyle="--", color="#03051A")
    #     g.ax_joint.axvline(0, linewidth=1, linestyle="--", color="white")
    #     g.ax_joint.axhline(0, linewidth=1, linestyle="--", color="white")
    #     g.ax_marg_x.axvline(x=0, linewidth=0.5, linestyle="--", color="#03051A")
    #     g.ax_marg_y.axhline(y=0, linewidth=0.5, linestyle="--", color="#03051A")
    #     g.ax_marg_x.axvline(x=0, linewidth=1, linestyle="--", color="white")
    #     g.ax_marg_y.axhline(y=0, linewidth=1, linestyle="--", color="white")
        
    #     # labels
    #     plt.xlabel('x [um]')
    #     plt.ylabel('xp [nrad]')
    #     g.ax_marg_x.set_title(f"Phase Space: x vs xp (Turn {turn})")
    #     # plt.xlim(-5*(np.abs(self.mean_x_array[0])*1e6), 5*(np.abs(self.mean_x_array[0])*1e6))
    #     # plt.ylim(-5*(np.abs(self.mean_xp_array[0])*1e9), 5*(np.abs(self.mean_xp_array[0])*1e9))
    #     # Adjust layout
    #     plt.tight_layout()
    #     # save plot
    #     # plt.savefig(self.fig_directory+'phasespaces_xxp/phase_space_'+str(i_turn)+'.png', 
    #     #     bbox_inches = 'tight')
    #     # Save the plot
    #     plot_file = f"{self.fig_directory}phase_space/phase_space_turn_{turn}.png"
    #     os.makedirs(os.path.dirname(plot_file), exist_ok=True)
    #     plt.tight_layout()
    #     plt.savefig(plot_file, dpi=300, bbox_inches = 'tight')
    #     plt.close(fig)
    #     print(f"Phase space plot saved: {plot_file}")           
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
        """
        if self.kernel!='cpu':
            context = self.context2
            self.line_map.discard_tracker()
            self.line_map.build_tracker(_context=context)
            self.particles2= self.particles.copy(_context=context)
            particles = self.particles2
            print('position 1 - gpu/omp')
        else:
            particles = self.particles
            print('position 2 - cpu')
            
        pbar = tqdm(range(self.n_chunk))

        # Initialize arrays for moments
        # max_x_mom_order = 10  # 
        # max_y_mom_order = 10  # 
        # all_mom_x = []
        # all_mom_y = []
        print('setting monitor')
        # generate sampling
        n = 1
        i = 1
        sampling = []
        while n < 60000:
            n = ((i - 1) % 9 + 1) * (10 ** ((i - 1) // 9 + 1))
            sampling.append(n)
            i += 1

        # self.monitor = xt.ParticlesMonitor(
        #     _context=context,
        #     start_at_turn=i1,
        #     stop_at_turn=i2,
        #     num_particles=self.n_macroparticles
        # )
        # print('tracking ...')
        # self.line_map.track(
        #     particles,
        #     num_turns=self.n_turns,
        #     turn_by_turn_monitor=True,#False,#self.monitor,
        #     with_progress=True
        # )
    #    Initialize persistent tune arrays
        self.n_sample = min(1000, self.n_macroparticles)  # Limit to 1000 particles or fewer if n_part < 1000
        # _qx = np.zeros((self.n_sample, self.n_turns))
        # _qy = np.zeros((self.n_sample, self.n_turns))
        # mean_x = np.zeros((self.n_turns))
        # mean_y = np.zeros((self.n_turns))
        # mean_z = np.zeros((self.n_turns))
        # mean_px = np.zeros((self.n_turns))
        # mean_py = np.zeros((self.n_turns))
        # sigma_x = np.zeros((self.n_turns))
        # sigma_y = np.zeros((self.n_turns))
        # sigma_z = np.zeros((self.n_turns))
        # sigma_e = np.zeros((self.n_turns))
        # emit_x = np.zeros((self.n_turns))
        # emit_y = np.zeros((self.n_turns))
        # emit_nx = np.zeros((self.n_turns))
        # emit_ny = np.zeros((self.n_turns))
        # emit_s = np.zeros((self.n_turns))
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
        # _qx = np.zeros((int(self.n_macroparticles/100), self.n_turns))
        # _qy = np.zeros((int(self.n_marcoparticles/100), self.n_turns))
        for i_chunk in pbar:
            i1 = i_chunk * self.chunk_size
            i2 = (i_chunk + 1) * self.chunk_size
            # print(f"i1: {i1}, i2: {i2}, n_chunk: {self.n_chunk}, chunk_size: {self.chunk_size}, i_chunk: {i_chunk}")
            pbar.set_description(f"tracking turns {i1} to {i2}")
            self.monitor = xt.ParticlesMonitor(
                _context=context,
                start_at_turn=i1,
                stop_at_turn=i2,
                num_particles=int(self.n_macroparticles/100)
            )
            self.line_map.track(
                particles,
                num_turns=self.chunk_size,
                turn_by_turn_monitor=self.monitor,
                with_progress=False
            )
        #     # else:
        #     #     self.monitor = xt.ParticlesMonitor(
        #     #         _context=self.context,
        #     #         start_at_turn=i1,
        #     #         stop_at_turn=i2,
        #     #         num_particles=self.n_macroparticles
        #     #     )
        #     #     self.line_map.track(
        #     #         self.particles,
        #     #         num_turns=self.chunk_size,
        #     #         turn_by_turn_monitor=self.monitor,
        #     #         with_progress=False
        #     #     )
        #     # print(f"qx (before): {_qx}, qy (before): {_qy}")
            # Compute statistics
            stats = self._compute_statistics(self.monitor, self.chunk_size)
            # print('stats.qx before', stats["qx"])
        #     # print('stats.qy before', stats["qy"])
            for keys in stats.keys():
                if keys in ['qx', 'qy']:
                    # print(f"keys: {keys}, stats[keys]: {stats[keys]}")
                    cumulative_stats[keys][:,i1:i2] = stats[keys]
                else:
                    cumulative_stats[keys][i1:i2] = stats[keys]

            
        #     # print(f"qx (after): {_qx}, qy (after): {_qy}")
        #     # Write statistics to HDF5
        #     # print("HDF5 groups:", self.output_data)
            # _qx = []
            # _qy = []
    #     # Compute moments for the current chunk
            # mom_x, mom_y = self._compute_moments(particles, max_x_mom_order, max_y_mom_order)
            # all_mom_x.append(mom_x)
            # all_mom_y.append(mom_y)
            print(f"i2: {i2}")
            if i2 in sampling:
                print(True)
                # write statistics to HDF5
                self._write_statistics2(cumulative_stats, self._bunch)
                self.plot_phase_space(i2)
            #     # Save moments to HDF5
                # self._save_moments_to_hdf5(all_mom_x, all_mom_y)
                self.copy_bunch_file()
        # # Close the HDF5 file
        self.output_data.close()

    # def _track2(self):
    #     """
    #     Tracks particles and writes statistics to the HDF5 file.
    #     Ensures statistics are calculated and saved for every chunk, even if chunk_size is 1.
    #     """
    #     if self.kernel != 'cpu':
    #         context = self.context2
    #         self.line_map.discard_tracker()
    #         self.line_map.build_tracker(_context=context)
    #         self.particles2 = self.particles.copy(_context=context)
    #         particles = self.particles2
    #         print('position 1 - gpu/omp')
    #     else:
    #         particles = self.particles
    #         print('position 2 - cpu')

    #     # Initialize variables
    #     current_turn = 0
    #     total_turns = self.n_turns
    #     n_particles = self.n_macroparticles
    #     n_quantities = 6  # Example: x, y, zeta, px, py, delta
    #     max_x_mom_order = 10  # 
    #     max_y_mom_order = 10  # 
    #     all_mom_x = []
    #     all_mom_y = []
    #     self.n_sample = min(1000, self.n_macroparticles)  # Limit to 1000 particles or fewer if n_part < 1000
    #     _qx = np.zeros((self.n_sample, self.n_turns))
    #     _qy = np.zeros((self.n_sample, self.n_turns))
    #     # Accumulators for statistics
    #     accumulated_stats = None
    #     accumulated_turns = 0
        
    #     # chunk_size = calculate_chunk_size(available_memory, n_particles, n_quantities)
    #     # print(f"Available memory: {available_memory / (1024**3):.2f} GB, Chunk size: {chunk_size}")
    #     # print(f"Current turn: {current_turn}, Total turns: {total_turns}")
        
    #     # print(f"Available memory: {available_memory / (1024**3):.2f} GB")
    #     # print(f"Memory required per turn: {memory_per_turn / (1024**3):.2f} GB")
    #     # print(f"Estimated chunk size: {max_chunk_size}")

    #     while current_turn < total_turns:
    #         # Determine available memory
    #         # if self.kernel == 'gpu':
    #         #     available_memory = get_available_gpu_memory()
    #         # else:  # CPU or OpenMP
    #         #     available_memory = get_available_cpu_memory()
                
    #         # available_memory = 107374182400  # 100 GB
    #         # Adjust chunk size for specific ranges
    #         # if current_turn < 10:
    #         #     chunk_size = min(chunk_size, 1)  # Track every turn between 0 and 10
    #         # elif current_turn < 100:
    #         #     chunk_size = min(chunk_size, 10)  # Track every 10 turns between 10 and 100
    #         # elif current_turn < 1000:
    #         #     chunk_size = min(chunk_size, 100)  # Track every 100 turns between 100 and 1000
    #         # else:
    #         #     chunk_size = min(chunk_size, 600)  # Track every 600 turns beyond 1000

    #         # Calculate the range for this chunk
    #         chunk_size = 10
    #         i1 = current_turn
    #         i2 = min(current_turn + chunk_size, total_turns)

    #         # print(f"Tracking turns {i1} to {i2} (chunk size: {chunk_size}, available memory: {available_memory / (1024**3):.2f} GB)")

    #         # Set up the monitor for this chunk
    #         self.monitor = xt.ParticlesMonitor(
    #             _context=context,
    #             start_at_turn=i1,
    #             stop_at_turn=i2,
    #             num_particles=self.n_macroparticles
    #         )

    #         # Perform tracking for this chunk
    #         self.line_map.track(
    #             particles,
    #             num_turns=chunk_size,
    #             turn_by_turn_monitor=False,
    #             with_progress=False
    #         )

    #         # Compute statistics for the current chunk
    #         stats = self._compute_statistics(self.monitor, chunk_size)

    #         # Accumulate statistics
    #         if accumulated_stats is None:
    #             accumulated_stats = stats
    #         else:
    #             for key in stats:
    #                 if isinstance(stats[key], np.ndarray):
    #                     accumulated_stats[key] += stats[key]
    #                 else:
    #                     accumulated_stats[key] += stats[key] * chunk_size
    #         accumulated_turns += chunk_size

    #         # Save statistics periodically or at the end
    #         if (current_turn + chunk_size) % 10 == 0 or current_turn + chunk_size >= total_turns:
    #             # Normalize accumulated statistics
    #             for key in accumulated_stats:
    #                 if isinstance(accumulated_stats[key], np.ndarray):
    #                     accumulated_stats[key] /= accumulated_turns
    #                 else:
    #                     accumulated_stats[key] /= accumulated_turns

    #             # Write accumulated statistics to HDF5
    #             self._write_statistics(accumulated_stats, self._bunch, accumulated_turns, self.rank, stats["qx"], stats["qy"])

    #             # Reset accumulators
    #             accumulated_stats = None
    #             accumulated_turns = 0

    #         # Update the current turn
    #         current_turn += chunk_size
    #     self.output_data.close()
    
    @timeit
    def _track2(self):
        """
        Tracks particles and writes statistics to the HDF5 file.
        Ensures statistics are calculated and saved for every chunk, even if chunk_size is 1.
        """
        if self.kernel != 'cpu':
            context = self.context2
            self.line_map.discard_tracker()
            self.line_map.build_tracker(_context=context)
            self.particles2 = self.particles.copy(_context=context)
            particles = self.particles2
            print('position 1 - gpu/omp')
        else:
            particles = self.particles
            print('position 2 - cpu')

        # Initialize variables
        current_turn = 0
        total_turns = self.n_turns
        n_particles = self.n_macroparticles
        n_quantities = 6  # Example: x, y, zeta, px, py, delta
        max_x_mom_order = 10
        max_y_mom_order = 10
        all_mom_x = []
        all_mom_y = []
        self.n_sample = min(1000, self.n_macroparticles)  # Limit to 1000 particles or fewer if n_part < 1000
        _qx = np.zeros((self.n_sample, self.n_turns))
        _qy = np.zeros((self.n_sample, self.n_turns))
        accumulated_stats = None
        accumulated_turns = 0
        chunk_size = 10

        # Initialize tqdm progress bar
        with tqdm(total=total_turns, desc="Tracking Progress", unit="turn") as pbar:
            while current_turn < total_turns:
                i1 = current_turn
                i2 = min(current_turn + chunk_size, total_turns)

                # Set up the monitor for this chunk
                self.monitor = xt.ParticlesMonitor(
                    _context=context,
                    start_at_turn=i1,
                    stop_at_turn=i2,
                    num_particles=self.n_macroparticles
                )

                # Perform tracking for this chunk
                self.line_map.track(
                    particles,
                    num_turns=chunk_size,
                    turn_by_turn_monitor=False,
                    with_progress=False
                )

                # Compute statistics for the current chunk
                stats = self._compute_statistics(self.monitor, chunk_size)

                # Accumulate statistics
                if accumulated_stats is None:
                    accumulated_stats = stats
                else:
                    for key in stats:
                        if isinstance(stats[key], np.ndarray):
                            accumulated_stats[key] += stats[key]
                        else:
                            accumulated_stats[key] += stats[key] * chunk_size
                accumulated_turns += chunk_size

                # Save statistics periodically or at the end
                if (current_turn + chunk_size) % 10 == 0 or current_turn + chunk_size >= total_turns:
                    # Normalize accumulated statistics
                    for key in accumulated_stats:
                        if isinstance(accumulated_stats[key], np.ndarray):
                            accumulated_stats[key] /= accumulated_turns
                        else:
                            accumulated_stats[key] /= accumulated_turns

                    # Write accumulated statistics to HDF5
                    self._write_statistics(accumulated_stats, self._bunch, accumulated_turns, self.rank, stats["qx"], stats["qy"])

                    # Reset accumulators
                    accumulated_stats = None
                    accumulated_turns = 0

                # Update the current turn
                current_turn += chunk_size

                # Update the progress bar
                pbar.update(chunk_size)

        self.output_data.close()
    
    def _track3(self):
        if self.kernel != 'cpu':
            context = self.context2
            self.line_map.discard_tracker()
            self.line_map.build_tracker(_context=context)
            self.particles2 = self.particles.copy(_context=context)
            particles = self.particles2
            print('position 1 - gpu/omp')
        else:
            particles = self.particles
            print('position 2 - cpu')
            
        self.line_map.track(
            particles,
            num_turns=self.n_turns,
            turn_by_turn_monitor=False,
            with_progress=True
        )
        # print(self.monitor.x)
    
    @timeit
    def _track4(self):
        """
        Tracks particles and saves monitor data every chunk of turns.
        """
        if self.kernel != 'cpu':
            context = self.context2
            self.line_map.discard_tracker()
            self.line_map.build_tracker(_context=context)
            self.particles2 = self.particles.copy(_context=context)
            particles = self.particles2
            print('position 1 - gpu/omp')
        else:
            particles = self.particles
            print('position 2 - cpu')

        # Initialize variables
        total_turns = self.n_turns
        chunk_size = 10#self.chunk_size  # Define the chunk size (e.g., 10, 100, etc.)
        num_chunks = (total_turns + chunk_size - 1) // chunk_size  # Calculate the number of chunks
        # Initialize arrays for moments
        max_x_mom_order = 10  # 
        max_y_mom_order = 10  # 
        all_mom_x = []
        all_mom_y = []
        x = []
        self.n_sample = min(1000, self.n_macroparticles)  # Limit to 1000 particles or fewer if n_part < 1000
        _qx = np.zeros((self.n_sample, self.n_turns))
        _qy = np.zeros((self.n_sample, self.n_turns))
        # Create a monitor for tracking
        self.monitor = xt.ParticlesMonitor(
            _context=context,
            start_at_turn=0,
            stop_at_turn=chunk_size,
            num_particles=int(self.n_macroparticles/100)
        )
        pbar = tqdm(range(num_chunks))
        # Loop through chunks
        for chunk_idx in pbar:
            i1 = chunk_idx * chunk_size
            i2 = min((chunk_idx + 1) * chunk_size, total_turns)  # Ensure we don't exceed total_turns

            # print(f"Tracking turns {i1} to {i2} (chunk size: {chunk_size})")
            pbar.set_description(f"Tracking turns {i1} to {i2}")
            # Update the monitor for the current chunk
            self.monitor.start_at_turn = i1
            self.monitor.stop_at_turn = i2

            # Perform tracking for the current chunk
            self.line_map.track(
                particles,
                num_turns=(i2 - i1),
                turn_by_turn_monitor=self.monitor,
                with_progress=False
            )
            # Compute statistics for the current chunk
            # x.append(monitor.x)
            stats = self._compute_statistics(self.monitor, chunk_size)
            _qx[:,i1:i2] = stats["qx"]
            _qy[:,i1:i2] = stats["qy"]
            # # Compute moments for the current chunk
            # mom_x, mom_y = self._compute_moments(particles, 10, 10)
            # all_mom_x.append(mom_x)
            # all_mom_y.append(mom_y)
            # Write statistics to HDF5
            self._write_statistics(stats, self._bunch, chunk_size, self.rank, _qx, _qy)
            # # Save moments to HDF5
            # self._save_moments_to_hdf5(all_mom_x, all_mom_y)
            # Save monitor data for the current chunk
            # self._save_monitor_data(self.monitor, i1, i2)
            self.copy_bunch_file()
        # # Close the HDF5 file
        self.output_data.close()
        print("Tracking complete.")

    def _save_monitor_data(self, monitor, start_turn, stop_turn):
        """
        Saves monitor data for the specified range of turns.
        """
        # Example: Save monitor data to an HDF5 file
        with h5py.File(self.output_statistics_file, "a") as f:
            group_name = f"turns_{start_turn}_to_{stop_turn}"
            if group_name in f:
                del f[group_name]  # Overwrite if the group already exists
            group = f.create_group(group_name)

            # Save monitor data (e.g., x, px, y, py, zeta, delta)
            group.create_dataset("x", data=monitor.x)
            group.create_dataset("px", data=monitor.px)
            group.create_dataset("y", data=monitor.y)
            group.create_dataset("py", data=monitor.py)
            group.create_dataset("zeta", data=monitor.zeta)
            group.create_dataset("delta", data=monitor.delta)

        print(f"Monitor data saved for turns {start_turn} to {stop_turn}.")
        
    def _save_monitor(self, monitor):
        """
        Saves monitor data for the specified range of turns.
        """
        # Example: Save monitor data to an HDF5 file
        with h5py.File(self.output_statistics_file, "a") as f:
            # group_name = f"turns_{start_turn}_to_{stop_turn}"
            # if group_name in f:
                # del f[group_name]  # Overwrite if the group already exists
            group = f.create_group('monitor')

            # Save monitor data (e.g., x, px, y, py, zeta, delta)
            group.create_dataset("x", data=monitor.x)
            group.create_dataset("px", data=monitor.px)
            group.create_dataset("y", data=monitor.y)
            group.create_dataset("py", data=monitor.py)
            group.create_dataset("zeta", data=monitor.zeta)
            group.create_dataset("delta", data=monitor.delta)

        # print(f"Monitor data saved for turns {start_turn} to {stop_turn}.")
        self.output_data.close()

class CustomParticlesMonitor(xt.ParticlesMonitor):
    
    def __init__(self, *args, save_interval=100, subset_size=1000, **kwargs):
        super().__init__(*args, **kwargs)
        self.save_interval = save_interval
        self.current_turn = 0
        self.subset_size = subset_size  # Number of particles to monitor
        self.selected_indices = None  # Indices of the subset

    def initialize_subset(self, num_particles):
        """
        Randomly select a subset of particles to monitor.
        """
        self.selected_indices = np.random.choice(
            num_particles, size=min(self.subset_size, num_particles), replace=False
        )
        
    def track(self, particles):
        super().track(particles)
        self.current_turn += 1
        if self.current_turn % self.save_interval == 0:
            self._save_monitor_data()

    def _save_monitor_data(self):
        # Save the current monitor data to disk
        with h5py.File(self.output_statistics_file, "a") as f:
            group_name = f"turns_{self.current_turn - self.save_interval}_to_{self.current_turn}"
            if group_name in f:
                del f[group_name]
            group = f.create_group(group_name)
            group.create_dataset("x", data=self.x)
            group.create_dataset("px", data=self.px)
            group.create_dataset("y", data=self.y)
            group.create_dataset("py", data=self.py)
            group.create_dataset("zeta", data=self.zeta)
            group.create_dataset("delta", data=self.delta)
        print(f"Monitor data saved for turns {self.current_turn - self.save_interval} to {self.current_turn}.")