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
try:
    from mpi4py import MPI
except:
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

def dump_data(filename, output):
    with open(filename, 'w') as json_file:
        json.dump(output, json_file)

def make_unique(filename):
    '''
    Function to make a unique filename by adding a random string to the filename
    '''
    make_unique = lambda filename: f"{filename.rsplit('.', 1)[0]}_{''.join(random.choices(string.ascii_lowercase + string.digits, k=8))}.{filename.rsplit('.', 1)[1]}"
    new_name = make_unique(filename)
    return new_name

# class BunchMonitor:
#     def __init__(self, h5_filename, chunk_size=10, n_slices=20):
#         self.filename = h5_filename
#         self.chunk_size = chunk_size
#         self.n_slices = n_slices
#         self.mean_x  = []
#         self.mean_y  = []
#         self.mean_z  = []
#         self.sigma_x = []
#         self.sigma_y = []
#         self.sigma_z = []
#         self.sigma_e = []
#         self.buffer = {
#             "bunch": [],
#             "slices": [],
#             "tunes": []
#         }
#         self.turn_counter = 0
#         self._init_hdf5()

#     def _init_hdf5(self):
#         with h5py.File(self.filename, "w") as f:
#             f.create_group("bunch")
#             f.create_group("slices")
#             f.create_group("tunes")

#     def analyze(self, mon):
#         self.turn_counter += 1

#         bunch_stats = self._bunch_stats(mon)
#         slice_stats = self._slice_stats(mon)
#         tune = self._compute_tunes(mon)

#         self.buffer["bunch"].append(bunch_stats)
#         self.buffer["slices"].append(slice_stats)
#         self.buffer["tunes"].append(tune)

#         if self.turn_counter % self.chunk_size == 0:
#             self._flush()

#     def finalize(self):
#         if self.buffer["bunch"]:
#             self._flush()

#     def _flush(self):
#         with h5py.File(self.filename, "a") as f:
#             t_base = self.turn_counter - len(self.buffer["bunch"])

#             # Bunch-level
#             for key in self.buffer["bunch"][0]:
#                 data = np.array([b[key] for b in self.buffer["bunch"]])
#                 dset = f["bunch"].get(key)
#                 if dset is None:
#                     f["bunch"].create_dataset(key, data=data, maxshape=(None,), chunks=True)
#                 else:
#                     dset.resize((dset.shape[0] + len(data),))
#                     dset[-len(data):] = data

#             # Tune-level
#             for key in ["qx", "qy"]:
#                 data = np.array([t[key] for t in self.buffer["tunes"]])
#                 dset = f["tunes"].get(key)
#                 if dset is None:
#                     f["tunes"].create_dataset(key, data=data, maxshape=(None,), chunks=True)
#                 else:
#                     dset.resize((dset.shape[0] + len(data),))
#                     dset[-len(data):] = data

#             # Slice-level
#             for i, turn_slices in enumerate(self.buffer["slices"]):
#                 turn_grp = f["slices"].create_group(f"turn_{t_base + i}")
#                 for j, s in enumerate(turn_slices):
#                     turn_grp.create_dataset(f"slice_{j}", data=np.array(list(s.values())))

#         self.buffer = {"bunch": [], "slices": [], "tunes": []}

#     def _bunch_stats(self, monitor, i_chunk, chunk_size):
#         self.mean_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.x,axis=0)
#         self.mean_px[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.px,axis=0)
#         self.mean_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.y,axis=0)
#         self.mean_zeta[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.zeta,axis=0)
#         self.mean_py[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.py,axis=0)
#         self.sigma_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.x,axis=0)
#         self.sigma_px[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.px,axis=0)
#         self.sigma_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.y,axis=0)
#         self.sigma_py[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.py,axis=0)
#         self.sigma_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.zeta,axis=0)
#         self.sigma_e[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.delta,axis=0)
#         return {
#             "mean_x": self.mean_x,
#             "mean_px": self.mean_px,
#             "mean_y": self.mean_y,
#             "mean_py": self.mean_py,
#             "mean_zeta": np.mean(p.zeta),
#             "mean_delta": np.mean(p.delta),
#             "sigma_x": self.sigma_x,
#             "sigma_px": self.sigma_px,
#             "sigma_y": self.sigma_y,
#             "sigma_py": self.sigma_py,
#             "sigma_z": self.sigma_z,
#             "sigma_e": self.sigma_e,
#             # "epsn_x": self._emittance(p.x, p.px),
#             # "epsn_y": self._emittance(p.y, p.py),
#             # "epsn_zeta": self._emittance(p.zeta, p.delta),
#             "n_particles": len(monitor.x)
#         }

#     def _emittance(self, x, px):
#         cov = np.cov(x, px)
#         return np.sqrt(np.linalg.det(cov))

#     def _slice_stats(self, p):
#         indices = np.argsort(monitor.zeta)
#         z_sorted = p.zeta[indices]
#         bins = np.linspace(z_sorted.min(), z_sorted.max(), self.n_slices + 1)

#         slices = []
#         for i in range(self.n_slices):
#             mask = (p.zeta >= bins[i]) & (p.zeta < bins[i+1])
#             if np.any(mask):
#                 slices.append({
#                     "mean_x": np.mean(p.x[mask]),
#                     "mean_y": np.mean(p.y[mask]),
#                     "mean_zeta": np.mean(p.zeta[mask]),
#                     "sigma_x": np.std(p.x[mask]),
#                     "sigma_y": np.std(p.y[mask]),
#                     "sigma_zeta": np.std(p.zeta[mask]),
#                     "n_particles": np.sum(mask)
#                 })
#         return slices

#     def _compute_tunes(self, p):
#         qx = np.zeros(p._num_active_particles)
#         qy = np.zeros(p._num_active_particles)
#         for ii in np.arange(p._num_active_particles):
#             qx[ii] = np.abs(nl.get_tune(p.x[ii, :]))
#             qy[ii] = np.abs(nl.get_tune(p.y[ii, :]))
#         return {
#             "qx": np.mean(qx),
#             "qy": np.mean(qy)
#         }


class beam_param:
    """
    Class to define the beam parameters from input file
    """
    def __init__(self, mode, **kw):
        if mode == None:
            print('No mode entered -> default = z')
            mode = 'z'
        self.filename()
        self.read_param(mode)
        self.set_param()

    def filename(self):
        # parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
        input_dir = '_inputs/'#parent_dir + '/input_data/'
        self.filename = input_dir + 'Booster_parameter_table.json'
        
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
    def __init__(self, _inputs=None, **kw):
        print ('== loading inputs ==\n')
        self._set_defaults()
        if _inputs is not None:
            self._inputs = _inputs
            for key, value in _inputs.items():
                setattr(self, key, value)
                print(key, value)
        else:
            print('Some input parameters are missing')
        print('\n== setting defaults ==')
        print('\n== setting parameters ==')
        self._set_params()
        self._set_path()
        print('\n== setting line ==\n')
        self._set_line_param()
        print('\n== calculating one turn map ==')
        self._set_map()
        print('\n== setting IBS ==\n')
        self._set_ibs()
        print('\n== creating bunch ==')
        self._set_bunch()
        print('\n== setting wake ==')
        self._set_wake()
        print('\n== setting monitor ==')
        self._set_monitor()
        print('\n== setting radiation ==\n')
        self._set_radiation()
        print('\n== tracking ==\n')
        self._track()
        # print('\n== tracking done ==\n')
        # print('\n== saving results ==\n') 
        
    def _set_defaults(self):
        # input files
        self.input_dir = '_inputs/'
        self.optics_file = self.input_dir + 'heb_ring_withcav.json' # optics file
        self.mass =xp.ELECTRON_MASS_EV # mass of the particle
        self.q0 = -1 # charge of the particle
        self.wakefile = self.input_dir + 'heb_wake_round_cu_30.0mm.csv' # wake file
        # slicing parameters
        self.n_slices_wake = 500
        self.slicing_mode = 'fixed_cuts' # can be 'fixed_cuts' or 'from_first_to_last_particles'
        self.fixed_cuts_perc_min_max = 0.50
        # chunk size for tracking
        self.chunk_size = 10#1000
        # IBS parameters
        self.n_slices_ibs = 50
        self.ibs_formalism = 'nagaitsev' # can be 'nagaitsev' or 'kinetic'
        # bunch parameters
        self.bunch = 'matched' # can be 'matched' or 'unmatched'
        
    def _set_params(self, **kw):
        self.param = beam_param(self.mode)
        for key, value in self.param.__dict__.items():
            setattr(self, key, value) 
        self.limit_z = 3 * self.sigmaz
        if self.kernel == 'gpu':
            self.context = xo.ContextCupy()
        elif self.kernel == 'omp':
            self.context = xo.ContextCpu(omp_num_threads="auto")
        else:
            self.context = xo.ContextCpu()
        self.n_chunk = int(np.ceil(self.n_turns/self.chunk_size))
        self.lag_rf = 180
    
    def _set_path(self):
        parent_dir = os.getcwd()#os.path.dirname(os.getcwd())
        self.input_dir = parent_dir + '/_inputs'
        if self.dir_name is not None:
            self.dir_ = self.dir_name + '/'
        else:
            self.dir_ = 'part' + str(int(self.Np/1e10)) + 'e10_freq' + str(int(self.freq*1e-6)) + '_sz'+str(self.sigmaz) + '_mode_'+self.mode+'/'
        if self.comp == 'feynman':
            self.res_directory = parent_dir + '/.results/results_feynman/' + self.dir_
        if self.comp == 'ccin2p3':
            self.res_directory = parent_dir + '/.results/results_ccin2p3/' + self.dir_
        elif self.comp == 'lxplus':
            self.res_directory = '/eos/project-f/fcc-ee-ce/Adnan/_dev_collective_effects/fccee_collective_effects/pyhdt_heb/heb_single_bunch/.results/results_lxplus/' + self.dir_
        elif self.comp == 'bench':
            self.res_directory = parent_dir + '/_outputs/'+ self.dir_
        self.fig_directory = self.res_directory + 'figures/'
        self.data_directory = self.res_directory +'data/'
        if os.path.exists(self.res_directory)==False:
            os.makedirs(self.res_directory)
        if os.path.exists(self.fig_directory)==False:
            os.makedirs(self.fig_directory)
        if os.path.exists(self.data_directory)==False:
            os.makedirs(self.data_directory)
        if os.path.exists(self.data_directory + 'moments')==False:
            os.makedirs(self.data_directory + 'moments')
        delete_folder = False
        if os.path.exists(self.fig_directory) and delete_folder:    
            shutil.rmtree(self.fig_directory)
            os.makedirs(self.fig_directory)
        folders_names = ['', 'phasespaces_xxp', 'phasespaces_yyp', 'phasespaces_zdp',
                     'profile_x', 'profile_y', 'profile_z'
                     ]
        for i in folders_names:
            try:
                os.makedirs(self.fig_directory+i)
            except:
                pass 
        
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
    
    def _set_bunch(self):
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
        
    def _set_wake(self):
        # slicing strategy
        if self.slicing_mode == 'from_first_to_last_particles':
            self.initial_cut_tail_z = np.min(self.particles.zeta) 
            self.initial_cut_head_z = np.max(self.particles.zeta)
        elif self.slicing_mode == 'fixed_cuts':
            self.initial_cut_tail_z = np.min(self.particles.zeta) - 0.5*(np.max(self.particles.zeta)-np.min(self.particles.zeta))
            self.initial_cut_head_z = np.max(self.particles.zeta) + 0.5*(np.max(self.particles.zeta)-np.min(self.particles.zeta))
        #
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
    
    def _set_monitor(self):
        # self.emit_mon = xc.EmittanceMonitor.install(line=self.line_map, 
        #                         name="EmittanceMonitor", 
        #                         at=0, stop_at_turn=self.n_turns)
        # particle_monitor_mask = np.zeros(self.n_macroparticles, dtype=bool),
        # particle_monitor_mask[:int(0.05 * self.n_macroparticles)] = True
        mask = np.zeros(self.n_macroparticles, dtype=bool)
        n_select = int(0.05 * self.n_macroparticles)
        selected_indices = np.random.choice(self.n_macroparticles, size=n_select, replace=False)
        mask[selected_indices] = True
        self.coll_monitor = xw.CollectiveMonitor(
            base_file_name=self.data_directory+'/coll_stats2',
            monitor_bunches=True,
            monitor_slices=False,
            monitor_particles=False,
            flush_data_every=int(100),
            stats_to_store = [
                'mean_x', 'mean_px', 'mean_y', 'mean_py', 'mean_zeta',
                'mean_delta', 'sigma_x', 'sigma_y', 'sigma_zeta',
                'sigma_px', 'sigma_py', 'sigma_delta',
                'epsn_x', 'epsn_y', 'epsn_zeta', 'num_particles'],
        #     stats_to_store_particles = [
        # 'x', 'px', 'y', 'py', 'zeta', 'delta', 'weight', 'state'],
            backend='hdf5',
            zeta_range=(self.initial_cut_tail_z, self.initial_cut_head_z),
            num_slices=self.n_slices_wake,
            # particle_monitor_mask = particle_monitor_mask,
            bunch_spacing_zeta=self.C
        )
        # self.line_map.append('coll_monitor', monitor)
    
    def _set_radiation(self):
        self.line_map.build_tracker(_context=self.context)
        self.line_map.configure_radiation(model='quantum')
        
    # def _track(self):
    #     pbar = tqdm(range(self.n_chunk))
    #     mean_x  = []
    #     mean_y  = []
    #     mean_z  = []
    #     sigma_x = []
    #     sigma_y = []
    #     sigma_z = []
    #     sigma_e = []
    #     emit_x  = []
    #     emit_nx = []
    #     emit_y  = []
    #     emit_ny = []
    #     emit_s  = []
    #     qx = np.zeros((self.n_macroparticles, self.n_turns))
    #     qy = np.zeros((self.n_macroparticles, self.n_turns))
    #     qx = []
    #     qy = []
    #     with h5py.File('statistics.h5', "w") as f:
    #         f.create_group("bunch")
    #         f.create_group("slices")
    #         f.create_group("tunes")
    #     # self.line_map.track(self.particles, 
    #     #                         num_turns=self.n_turns,
    #     #                         with_progress=100)
    #     for i_chunk in pbar:
    #         self.monitor = xt.ParticlesMonitor(_context= self.context,
    #                             start_at_turn=i_chunk*self.chunk_size, 
    #                             stop_at_turn=(i_chunk+1)*self.chunk_size,
    #                             num_particles=self.n_macroparticles)
    #         self.line_map.track(self.particles, 
    #                             num_turns=self.chunk_size, 
    #                             turn_by_turn_monitor=self.monitor, 
    #                             with_progress=False)
    #        # compute statistics
    #         mean_x[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]   = np.average(monitor.x,axis=0)
    #         mean_y[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]   = np.average(monitor.y,axis=0)
    #         mean_z[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]   = np.average(monitor.zeta,axis=0)
    #         sigma_x[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]  = np.std(monitor.x,axis=0)
    #         sigma_y[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]  = np.std(monitor.y,axis=0)
    #         sigma_z[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]  = np.std(monitor.zeta,axis=0)
    #         sigma_e[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]  = np.std(monitor.delta,axis=0)
    #         emit_x[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]   = 0.5 * (
    #                                                                 self.gammax * monitor.x ** 2
    #                                                                 + 2 *  self.alphax *
    #                                                                 monitor.x * monitor.px[0, :]
    #                                                                 +  self.betax * monitor.px ** 2
    #                                                                 ).mean(axis=0)
    #         emit_y[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]       = 0.5 * (
    #                                                                     self.gammay * monitor.y ** 2
    #                                                                     + 2 *  self.alphay *
    #                                                                     monitor.y * monitor.py[0, :]
    #                                                                     +  self.betay * monitor.py ** 2
    #                                                                     ).mean(axis=0)
    #         emit_nx[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]      = 0.5 * (
    #                                                                 self.gammax * monitor.x ** 2
    #                                                                 + 2 *  self.alphax *
    #                                                                 monitor.x * monitor.px[0, :]
    #                                                                 +  self.betax * monitor.px ** 2
    #                                                                 ).mean(axis=0) *  self.gamma
    #         emit_ny[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]      = 0.5 * (
    #                                                                     self.gammay * monitor.y ** 2
    #                                                                     + 2 *  self.alphay *
    #                                                                     monitor.y * monitor.py[0, :]
    #                                                                     +  self.betay * monitor.py ** 2
    #                                                                     ).mean(axis=0) *  self.gamma
    #         emit_s[i_chunk*self.chunk_size:(i_chunk+1)*self.chunk_size]       = 0.5 * (monitor.zeta ** 2 /
    #                                                                     self.beta_s +  self.beta_s * monitor.delta ** 2
    #                                                                     ).mean(axis=0)
            
    #         # for ii in np.arange(self.n_macroparticles):
    #         #     for j in np.arange(i_chunk*self.chunk_size,(i_chunk+1)*self.chunk_size):
    #         #         qx[ii, j] = np.abs(nl.get_tune(self.monitor.x[ii, :]))
    #         #         qy[ii, j] = np.abs(nl.get_tune(self.monitor.y[ii, :]))
    
    # def _track(self):
    #     pbar = tqdm(range(self.n_chunk))
    #     mean_x = []
    #     mean_y = []
    #     mean_z = []
    #     sigma_x = []
    #     sigma_y = []
    #     sigma_z = []
    #     sigma_e = []
    #     emit_x = []
    #     emit_nx = []
    #     emit_y = []
    #     emit_ny = []
    #     emit_s = []

    #     # with h5py.File('statistics.h5', "w") as f:
    #     #     bunch_group = f.create_group("metadata")
    #     #     f.create_group("inputs")
    #     #     f.create_group("bunch")
    #     #     f.create_group("slices")
    #     #     f.create_group("tunes")

    #     # Initialize MPI
    #     comm = MPI.COMM_WORLD
    #     rank = comm.Get_rank()
    #     size = comm.Get_size()
    #     output_data = h5py.File(self.data_directory + 'bunch.h5', "w", driver='mpio', comm=comm)
    #     _metadata = output_data.create_group("metadata")
    #     _inputs = output_data.create_group("inputs")
    #     _bunch = output_data.create_group("bunch")
    #     _slices = output_data.create_group("slices")
    #     _tunes = output_data.create_group("tunes")

    #     for i_chunk in pbar:
    #         self.monitor = xt.ParticlesMonitor(
    #             _context=self.context,
    #             start_at_turn=i_chunk * self.chunk_size,
    #             stop_at_turn=(i_chunk + 1) * self.chunk_size,
    #             num_particles=self.n_macroparticles
    #         )
    #         self.line_map.track(
    #             self.particles,
    #             num_turns=self.chunk_size,
    #             turn_by_turn_monitor=self.monitor,
    #             with_progress=False
    #         )

    #         # Compute statistics
    #         print(np.array(mean_x))
    #         mean_x[i_chunk * self.chunk_size:(i_chunk + 1) * self.chunk_size] = np.average(self.monitor.x, axis=0)
    #         mean_y[i_chunk * self.chunk_size:(i_chunk + 1) * self.chunk_size] = np.average(self.monitor.y, axis=0)
    #         # mean_z_chunk = np.average(self.monitor.zeta, axis=0)
    #         # sigma_x_chunk = np.std(self.monitor.x, axis=0)
    #         # sigma_y_chunk = np.std(self.monitor.y, axis=0)
    #         # sigma_z_chunk = np.std(self.monitor.zeta, axis=0)
    #         # sigma_e_chunk = np.std(self.monitor.delta, axis=0)
    #         # emit_x_chunk = 0.5 * (
    #         #     self.gammax * self.monitor.x ** 2 +
    #         #     2 * self.alphax * self.monitor.x * self.monitor.px +
    #         #     self.betax * self.monitor.px ** 2
    #         # ).mean(axis=0)
    #         # emit_y_chunk = 0.5 * (
    #         #     self.gammay * self.monitor.y ** 2 +
    #         #     2 * self.alphay * self.monitor.y * self.monitor.py +
    #         #     self.betay * self.monitor.py ** 2
    #         # ).mean(axis=0)
    #         # emit_nx_chunk = emit_x_chunk * self.gamma
    #         # emit_ny_chunk = emit_y_chunk * self.gamma
    #         # emit_s_chunk = 0.5 * (
    #         #     self.monitor.zeta ** 2 / self.beta_s +
    #         #     self.beta_s * self.monitor.delta ** 2
    #         # ).mean(axis=0)

    #         # Append to lists
    #         # mean_x.extend(mean_x_chunk)
    #         # mean_y.extend(mean_y_chunk)
    #         # mean_z.extend(mean_z_chunk)
    #         # sigma_x.extend(sigma_x_chunk)
    #         # sigma_y.extend(sigma_y_chunk)
    #         # sigma_z.extend(sigma_z_chunk)
    #         # sigma_e.extend(sigma_e_chunk)
    #         # emit_x.extend(emit_x_chunk)
    #         # emit_y.extend(emit_y_chunk)
    #         # emit_nx.extend(emit_nx_chunk)
    #         # emit_ny.extend(emit_ny_chunk)
    #         # emit_s.extend(emit_s_chunk)

    #         # Save to HDF5
    #         if "mean_x" in _bunch:
    #             dset = _bunch["mean_x"]
    #             # Resize the dataset to accommodate new data
    #             dset.resize((dset.shape[0] + self.chunk_size,))
    #             # Append the new chunk of data
    #             dset[-self.chunk_size:] = mean_x[i_chunk * self.chunk_size:(i_chunk + 1) * self.chunk_size]
    #         else:
    #             # Create the dataset if it doesn't exist
    #             dset = _bunch.create_dataset(
    #                 "mean_x",
    #                 data=np.array(mean_x[i_chunk * self.chunk_size:(i_chunk + 1) * self.chunk_size]),
    #                 maxshape=(None,),  # Allow resizing
    #                 compression="gzip",
    #                 compression_opts=9
    #             )
    #         dset.attrs['Units'] = '[m]'
    #         dset.attrs['Description'] = 'Mean horizontal position'
    #         # bunch_group.create_dataset("mean_y", data=np.array(mean_y))
    #         # bunch_group.create_dataset("mean_z", data=np.array(mean_z))
    #         # bunch_group.create_dataset("sigma_x", data=np.array(sigma_x))
    #         # bunch_group.create_dataset("sigma_y", data=np.array(sigma_y))
    #         # bunch_group.create_dataset("sigma_z", data=np.array(sigma_z))
    #         # bunch_group.create_dataset("sigma_e", data=np.array(sigma_e))
    #         # bunch_group.create_dataset("emit_x", data=np.array(emit_x))
    #         # bunch_group.create_dataset("emit_y", data=np.array(emit_y))
    #         # bunch_group.create_dataset("emit_nx", data=np.array(emit_nx))
    #         # bunch_group.create_dataset("emit_ny", data=np.array(emit_ny))
    #         # bunch_group.create_dataset("emit_s", data=np.array(emit_s))
    #     output_data.close()
    
    def _compute_statistics(self, monitor):
        stats = {
            "mean_x": np.average(monitor.x, axis=0),
            "mean_y": np.average(monitor.y, axis=0),
            "mean_z": np.average(monitor.zeta, axis=0),
            "sigma_x": np.std(monitor.x, axis=0),
            "sigma_y": np.std(monitor.y, axis=0),
            "sigma_z": np.std(monitor.zeta, axis=0),
            "sigma_e": np.std(monitor.delta, axis=0),
            "emit_x": 0.5 * (
                self.gammax * monitor.x ** 2 +
                2 * self.alphax * monitor.x * monitor.px +
                self.betax * monitor.px ** 2
            ).mean(axis=0),
            "emit_y": 0.5 * (
                self.gammay * monitor.y ** 2 +
                2 * self.alphay * monitor.y * monitor.py +
                self.betay * monitor.py ** 2
            ).mean(axis=0),
            "emit_nx": 0.5 * (
                self.gammax * monitor.x ** 2 +
                2 * self.alphax * monitor.x * monitor.px +
                self.betax * monitor.px ** 2
            ).mean(axis=0) * self.gamma,
            "emit_ny": 0.5 * (
                self.gammay * monitor.y ** 2 +
                2 * self.alphay * monitor.y * monitor.py +
                self.betay * monitor.py ** 2
            ).mean(axis=0) * self.gamma,
            "emit_s": 0.5 * (
                monitor.zeta ** 2 / self.beta_s +
                self.beta_s * monitor.delta ** 2
            ).mean(axis=0),
        }
        return stats
    
    def _write_statistics(self, stats, _bunch, chunk_size, rank):
        for stat_name, stat_data in stats.items():
            if stat_name in _bunch:
                dset = _bunch[stat_name]
                # Resize the dataset to accommodate new data
                dset.resize((dset.shape[0] + chunk_size,))
                # Write the rank-specific chunk
                dset[rank * chunk_size:(rank + 1) * chunk_size] = stat_data
            else:
                # Create the dataset if it doesn't exist
                dset = _bunch.create_dataset(
                    stat_name,
                    shape=(size * chunk_size,),  # Allocate space for all ranks
                    maxshape=(None,),  # Allow resizing
                    dtype='f',
                    compression="gzip",
                    compression_opts=9
                )
                dset[rank * chunk_size:(rank + 1) * chunk_size] = stat_data
            dset.attrs['Units'] = '[m]' if "mean" in stat_name or "sigma" in stat_name else 'N/A'
            dset.attrs['Description'] = f"{stat_name.replace('_', ' ').capitalize()}"
            
    def _track(self):
        pbar = tqdm(range(self.n_chunk))

        # Initialize MPI
        comm = MPI.COMM_WORLD
        rank = comm.Get_rank()
        size = comm.Get_size()

        # Open the HDF5 file in parallel mode
        output_data = h5py.File(self.data_directory + 'bunch.h5', "w", driver='mpio', comm=comm)
        _metadata = output_data.create_group("metadata")
        _inputs = output_data.create_group("inputs")
        _bunch = output_data.create_group("bunch")
        _slices = output_data.create_group("slices")
        _tunes = output_data.create_group("tunes")

        for i_chunk in pbar:
            # Monitor particles for the current chunk
            self.monitor = xt.ParticlesMonitor(
                _context=self.context,
                start_at_turn=i_chunk * self.chunk_size,
                stop_at_turn=(i_chunk + 1) * self.chunk_size,
                num_particles=self.n_macroparticles
            )
            self.line_map.track(
                self.particles,
                num_turns=self.chunk_size,
                turn_by_turn_monitor=self.monitor,
                with_progress=False
            )

            # Compute statistics
            stats = self._compute_statistics(self.monitor)

            # Write statistics to HDF5
            self._write_statistics(stats, _bunch, self.chunk_size, rank)

        # Close the HDF5 file
        output_data.close()