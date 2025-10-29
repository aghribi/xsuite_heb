####################
# import libraries #
####################
import matplotlib.pyplot as plt
import numpy as np
from astropy.table import QTable, Table
from astropy import units as u
from astropy.io import ascii
import json
import scipy.constants as cons
import random
import string
import os
from tqdm import tqdm
import datetime
import h5py
import xtrack as xt
import xpart as xp
import xfields as xf
import xobjects as xo
import xcoll as xc
xp.enable_pyheadtail_interface()
from PyHEADTAIL.particles.slicing import UniformBinSlicer
from PyHEADTAIL.impedances.wakes import WakeTable, WakeField
from PyHEADTAIL.feedback.transverse_damper import TransverseDamper

class beam_param2:
    def __init__(self, mode, **kw):
        if mode == None:
            print('No mode entered -> default = z')
            mode = 'z'
        self.filename()
        self.read_param(mode)
        self.set_param()

    def filename(self):
        parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
        input_dir = ''#parent_dir + '/input_data/'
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

def make_unique(filename):
    make_unique = lambda filename: f"{filename.rsplit('.', 1)[0]}_{''.join(random.choices(string.ascii_lowercase + string.digits, k=8))}.{filename.rsplit('.', 1)[1]}"
    new_name = make_unique(filename)
    return new_name

def madx_import(filename, export):
    """ Function that imports madx optics and converts it
    base_name : file base name ex. FCC_heb
    mode : H, W, tt, Z
    seq_name : sequence name
    path : madx files path
    """
    filename = path2 + hfd
    mad = Madx()
    mad.verbose(switch=False)
    mad.call(filename)
    mad.beam()
    seq_name = 'fcc_heb'
    mad.use(seq_name)
    line = xt.Line.from_madx_sequence(sequence=mad.sequence[seq_name],
                deferred_expressions=True, install_apertures=True,
                apply_madx_errors=False)
    if export==True :
        line.to_json(filename.replace('seq', 'json'))
    return line

class track_booster:
    _defaults_ ={
        'n_macroparticles' : int(10),
        ##Offsets in sigma
        'mean_x_init'       : 0, # offset in sigma
        'mean_y_init'       : 0, # offset in sigma
        'nslice'            : 50,
        'n_turns'           : 1,
        'bunch_intensity'   : 2.5e10, # particles per bunch
        'damper_bool'       : True, # activate or deactivate damper
        'damping_time'      : 310, # damper damping time
        'wake'              : True, # activate or deactivate wake. Can be True or False
        'Wxy'               : True, # transverse wake
        'Wz'                : True, # longitudinal wake
        'ibs'               : 'kinetic', # can be kinetic, analytic or None
        'SR'                : 'mean', # can be "mean" or "quantum"
        'stats'             : True, # calculates and saves statistics in external hdf5 file
        'momenta'           : True, # calculates and saves momenta in external hdf5 file
        'damper_bool'       : True, # can be True or False
        'damping_time'      : 310, # damper damping time in [s]
        'device'            : 'CPU', # can be CPU or GPU
        'mode'              : 'z', # mode can be "z", "w", "zh" or "ttbar"
        'comp'              : 'local', # can be local, ccin2p3, lxplus or feynman
        'par_from_optics'   : False,
        'map'               : True,
        'dir_tag'           : '',
        'comments'          : '',
    }

    def __init__(self, _inputs=None, _dir_name=None, auto=True, track=True, **kw):
        kw_loc = dict(track_booster._defaults_)
        kw_loc.update(kw)
        self._inputs = _inputs
        self._dir_name = _dir_name
        for key, val in kw_loc.items():
            setattr(self, key, val)
        if auto:
            self._param()
            # self._dir()
            self._context()
            self._line()
            self._part_ref()
            self._monitor()
            self._wake()
            self._ibs()
            self._radiation()
            self._damper()

        if track:
            self._track()


    def _param(self):
        _inputs = self._inputs
        if _inputs is None:
            print('simulation parameters not defined --> switching to defaults')
            _inputs = _defaults
            self._inputs = _inputs
         ################################
        # Define simulation parameters #
        ################################
        #
        self.mode               = _inputs['mode']
        self.n_macroparticles   = _inputs['n_macroparticles']
        ##Offsets in sigma
        self.mean_x_init        = _inputs['mean_x_init'] # offset in sigma
        self.mean_y_init        = _inputs['mean_y_init'] # offset in sigma
        self.nslice             = _inputs['nslice']
        self.n_turns            = _inputs['n_turns']
        self.bunch_intensity    = _inputs['bunch_intensity']
        self.wake               = _inputs['wake']
        self.ibs                = _inputs['ibs']
        self.SR                 = _inputs['SR']
        self.device             = _inputs['device']
        self.damper             = _inputs['damper_bool']
        self.damping_time       = _inputs['damping_time']
        self.comp               = _inputs['comp'] # can be local, feynman, ccin2p3, criann or lxplus - modifies the paths
        self.par_from_optics    = _inputs['par_from_optics'],
        self.map                = _inputs['map']
        self.comments           = _inputs['comments']
        if self.damper_bool == True:
            self.damping_time = _inputs['damping_time'] # turns
            print('Damper is on with ' + str(self.damping_time) + 's damping time')

        ######################################
        # define beam and lattice parameters #
        ######################################
        #--
        # import beam and lattice parameters from external file 
        #--
        self.M = beam_param2(mode=self.mode) # mode can be "z", "w", "zh" or "ttbar"
        print('mode is ' + self.mode)
        fodo = 'heb_ring_withcav.seq'
        fodo_json = 'heb_ring_withcav.json'
        hfd_json = 'heb_ring_withcav-2.json'
        self.optics_file = fodo_json

    # define path directories
    def _dir(self):
        parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
        self.input_dir = parent_dir + '/input_data'
        dir_tag = self._inputs['dir_tag']
        if self._dir_name is not None :
            self.dir_ = self._dir_name + '/'
        else:
            self.dir_ = 'part' + str(int(self.bunch_intensity/1e10)) + '_mode_'+self.mode+'_wake_'+str(int(self.wake))+'_ibs_'+str(self.ibs)+'_sr_'+self.SR+'_'+dir_tag+'/'
        if self.comp == 'criann':
            self.res_directory = parent_dir + '/results/results_criann/' + self.dir_
        elif self.comp == 'feynman':
            self.res_directory = parent_dir + '/results/results_feynman/' + self.dir_
        elif self.comp == 'ccin2p3':
            self.res_directory = parent_dir + '/results/results_ccin2p3/' + self.dir_
        elif self.comp == 'lxplus':
            self.res_directory = '/eos/project-f/fcc-ee-ce/Adnan/_dev_collective_effects/fccee_collective_effects/pyhdt_heb/heb_single_bunch/.results/results_lxplus/' + self.dir_
        elif self.comp == 'local':
            self.res_directory = parent_dir + '/results/results_local/' + self.dir_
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
        print('results saved in ', self.res_directory)
        
    def _line(self):
        self.line = xt.Line.from_json(self.optics_file)
        particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=self.M.gamma)
        self.line.particle_ref = particle_ref
        self.tw = self.line.twiss(method='6d')
        #slicing the line
        self.line.slice_thick_elements(
        slicing_strategies=[
            # Slicing with thin elements
            xt.Strategy(slicing=xt.Teapot(2)), # (1) Default applied to all elements
            xt.Strategy(slicing=xt.Uniform(3), element_type=xt.Bend), # (2) Selection by element type
            xt.Strategy(slicing=xt.Teapot(5), element_type=xt.Quadrupole),  # (4) Selection by element type
            xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Sextupole),  # (4) Selection by element type
        ])
        self.line.build_tracker()

    def _context(self):
         ##################
        # Choose context #
        ##################
        if self.device == "CPU1":
            print("context is CPU omp_num_threads=0")
            self.context = xo.ContextCpu(omp_num_threads=0)
            print(self.context)
        elif self.device == "CPU2":
            print("context is CPU omp_num_threads='auto'")
            self.context = xo.ContextCpu(omp_num_threads='auto')
            print(self.context)
        elif self.device == "GPU":
            import cupy
            cupy.cuda.Device().use()
            self.context = xo.ContextCupy()
            # context = xo.ContextCupy(device=0)
            print(self.context)
        else :
            print('please specificy context as CPU or GPU')
            
    def _part_ref(self):
        self.particles = xp.generate_matched_gaussian_bunch(
            num_particles=self.n_macroparticles,
            nemitt_x=self.M.epsnx,
            nemitt_y=self.M.epsny,
            sigma_z=self.M.sigmaz,
            total_intensity_particles=self.bunch_intensity,
            line=self.line,
            _context=self.context,
        )    

        self.particles.circumference = self.M.C # Needed by pyheadtail
        self.initial_cut_tail_z = np.min(self.particles.zeta) - 0.5*(np.max(self.particles.zeta)-np.min(self.particles.zeta))
        self.initial_cut_head_z = np.max(self.particles.zeta) + 0.5*(np.max(self.particles.zeta)-np.min(self.particles.zeta))
        
    def _monitor(self):
        print('adding monitor ...')
        # Monitor
        self.line.discard_tracker()
        self.emit_mon = xc.EmittanceMonitor.install(line=self.line, name="EmittanceMonitor", at=0, stop_at_turn=self.n_turns)
        # self.part_mon = xt.ParticlesMonitor(_context=self.context, start_at_turn=0, stop_at_turn=self.n_turns, num_particles=self.n_macroparticles)
        # self.line.insert_element(element=self.part_mon, name="ParticlesMonitor", index=0)
        self.line.build_tracker(_context=self.context)
        print('done monitor')
        
    #############
    # Radiaton
    #############
    def _radiation(self):
        print('configuring mean radiation ...')
        self.line.discard_tracker()
        self.line.build_tracker(_context=xo.ContextCpu())
        self.line.configure_radiation(model='mean')
        print('6d twiss ongoing ...')
        self.tw = self.line.twiss(method="6d", eneloss_and_damping=True)
        if self.SR=='quantum':
            print('configuring quantum radiation ...')
            self.line.configure_radiation(model=self.SR)
        print('done radiation : ', self.SR)
        self.line.discard_tracker()
        self.line.build_tracker(_context=self.context)
        
    #############
    # wake-field
    ############# 
    def _wake(self):
        print('adding wake-field ...')
        if self.wake==1:
            print('wake in one kick = transverse + longitudinal')
            #============#
            # wake in one kick = transverse + longitudinal #
            #============#
            wakefile = self.input_dir + '/heb_wake_round_cu_30.0mm.csv'
            T = ascii.read(wakefile)
            slicer_for_wakefields = UniformBinSlicer(self.nslice, z_cuts=(self.initial_cut_tail_z, self.initial_cut_head_z))
            temp_file = make_unique('temp.txt')
            np.savetxt(temp_file, np.transpose(np.array(T)))
            waketable = WakeTable(
                temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"]
            )
            os.remove(temp_file)
            wake_field = WakeField(slicer_for_wakefields, waketable)
            self.line.discard_tracker()
            self.line.insert_element(element=wake_field, name='wake_field', index=-1)
            self.line.build_tracker(_context=self.context)
        elif self.wake==2:
            print('wake in two separate kicks - transverse + longutudinal')
            # ============#
            # wake in two separate kicks - transverse + longutudinal #
            # ============#
            slicer_for_wakefields = UniformBinSlicer(self.nslice, z_cuts=(self.initial_cut_tail_z, self.initial_cut_head_z))
            #--
            list_of_Lwake_sources = []
            list_of_Twake_sources = []
            #--- longitudinal wake
            if self.Wz==True:
                print('Adding longitudinal wake potential')
                L_wake_file = input_dir + '/impedances_30mm/output_long_2phdt.txt'
                L_wakefile_columns = ['time', 'longitudinal']
                L_wake = np.loadtxt(L_wake_file, dtype=float)
                temp_file1 = make_unique('temp.txt')
                np.savetxt(temp_file1, np.transpose([L_wake[:,0],L_wake[:,1]]))
                L_wake_table = WakeTable(temp_file1, L_wakefile_columns)
                os.remove(temp_file1)
                list_of_Lwake_sources.append(L_wake_table)
                Lwake_fields = WakeField(slicer_for_wakefields, *list_of_Lwake_sources)
                line.discard_tracker()
                line.insert_element(element=Lwake_fields, name='Lwake_fields', index=-1)
                line.build_tracker(_context=self.context)
            #-- horziontal
            if self.Wxy==True:
                print('Adding transverse wake potential')
                T_wake_x_file = input_dir + '/impedances_30mm/output_tr_2phdt.txt'
                T_wake_x = np.loadtxt(T_wake_x_file, dtype=float)
                T_wakefile_columns_x = ['time', 'dipole_x']
                temp_file2 = make_unique('temp.txt')
                np.savetxt(temp_file2, np.transpose([T_wake_x[:,0],T_wake_x[:,1]*n_segments]))
                # np.savetxt(temp_file, np.transpose([T_wake_x[:,0],T_wake_x[:,1]/self.n_segments]))
                T_wake_table_x = WakeTable(temp_file2, T_wakefile_columns_x)
                os.remove(temp_file2)
                list_of_Twake_sources.append(T_wake_table_x)
                #-- vertical 
                T_wake_y_file = input_dir + '/impedances_30mm/output_tr_2phdt.txt'
                T_wake_y = np.loadtxt(T_wake_y_file, dtype=float)
                T_wakefile_columns_y = ['time', 'dipole_y']
                # temp_file = 'temp.txt'
                temp_file2 = make_unique('temp.txt')
                np.savetxt(temp_file2, np.transpose([T_wake_y[:,0],T_wake_y[:,1]]))
                T_wake_table_y = WakeTable(temp_file2, T_wakefile_columns_y)
                os.remove(temp_file2)
                list_of_Twake_sources.append(T_wake_table_y)
                Twake_fields = WakeField(slicer_for_wakefields, *list_of_Twake_sources)
                line.discard_tracker()
                line.insert_element(element=Twake_fields, name='Twake_fields', index=-1)
                # #--
                line.build_tracker(_context=self.context)
        else:
            print('wake = False')
        print('done wake-field')

    #====
    # IBS
    #====
    #====
    # IBS
    #====
    def _ibs(self):
        df = self.tw.to_pandas()
        # Gianni: we install the IBS at the start of the ring so that we will not
        # need to cut the line when we switch to LineSegmentMap. I check that the
        # dispersion at the start of the ring is practically zero.
        assert np.allclose(self.tw.dx[0], 0, atol=1e-4)

        if self.ibs=='analytic':
            print('adding IBS ...')
            ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=50)
            self.line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick",
                                                     index=0, update_every=1)
            print('ibs is analytic/nagaitsev')
        elif self.ibs=='kinetic':
            print('adding IBS ...')
            ibs_kick = xf.IBSKineticKick(num_slices=50)
            self.line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick",
                                                     index=0, update_every=1)
            print('ibs is kinetic')
        else:
            print('no ibs')
            print('intrabeam scattering not taken into account. Please define ibs=kinetic or ibs=analytic')

    #========
    # damper
    #========
    def _damper(self):
        if self.damper == True:
            print('adding damper ...')
            damper = TransverseDamper(dampingrate_x=self.damping_time, dampingrate_y=self.damping_time)
            self.line.discard_tracker()
            self.line.append_element(damper, 'Damper')
            self.line.build_tracker(_context=self.context)
            print('done damper !')
        else:
            print('no damper added')
            

    #==========
    # tracking
    #==========
    def _track(self):
        # Initialize random number generator
        print('initialising particles ...')
        self.particles._init_random_number_generator()
        print('tracking ...')
        self.line.track(self.particles, num_turns=self.n_turns, with_progress=1)
        print('done tracking !')
        
    #=============
    # saving data
    #=============
    def _save_data(self):
        output2 = {
            'epsx' : {
                'value' : self.emit_mon.gemitt_x.tolist(),
                'label' : r'$\epsilon_x$'
            },
            'epsy' : {
                'value': self.emit_mon.gemitt_y.tolist(),
                'label': r'$\epsilon_y$'
            },
            'sigmaz' : {
                'value': self.emit_mon.gemitt_zeta.tolist(),
                'label' : r'$\sigma_z$',
                'legend' : '',
            },
            'inputs' : self._inputs,
            }
        filename = self.data_directory + '/statistics_' + str(datetime.datetime.now())[:16].replace('-','').replace(' ','_').replace(':','_')+'.json'
        with open(filename, 'w') as json_file:
                json.dump(output2, json_file)
        print('statistics saved in : ' + filename)
    
#=====================
# input parameters #
#=====================
_inputs ={
        'n_macroparticles' : int(10e2),
        ##Offsets in sigma
        'mean_x_init'       : 0, # offset in sigma
        'mean_y_init'       : 0, # offset in sigma
        'nslice'            : 50,
        'n_turns'           : 6,
        'bunch_intensity'   : 2.5e10, # particles per bunch
        'damper'            : False, # activate or deactivate damper
        'damping_time'      : 310, # damper damping time
        'wake'              : False, # wake = 1 => one kick transverse + longitudinal / wake = 2 => two kicks, one in transverse, one in longitudinal
        'Wxy'               : True, # transverse wake / only if wake = 2
        'Wz'                : True, # longitudinal wake / only if wake = 2
        'ibs'               : 'kinetic', # can be kinetic, analytic or None
        'SR'                : 'mean', # can be "mean" or "quantum"
        'stats'             : True, # calculates and saves statistics in external hdf5 file
        'momenta'           : True, # calculates and saves momenta in external hdf5 file
        'damper_bool'       : True, # can be True or False
        'damping_time'      : 310, # damper damping time in [s]
        'device'            : 'CPU2', # can be CPU or GPU
        'mode'              : 'z', # mode can be "z", "w", "zh" or "ttbar"
        'comp'              : 'criann', # can be local, ccin2p3, lxplus or feynman
        'par_from_optics'   : False,
        'map'               : True,
        'dir_tag'           : 'delete_me',
        'comments'          : 'test',
    }

t = track_booster(_inputs=_inputs, track=False)

# t._param()
# t._context()
# t._line()
# t._part_ref()
# t._ibs()
# t._radiation()
# t._monitor()
# t._wake()
# t._damper()

# Check that there is no dispersion at start line (assumed by IBS)
assert np.allclose(t.tw.dx[0], 0, atol=1e-4)
assert np.allclose(t.tw.dy[0], 0, atol=1e-4)
assert np.allclose(t.tw.dpx[0], 0, atol=1e-6)
assert np.allclose(t.tw.dpy[0], 0, atol=1e-6)

betx0 = t.tw.betx[0]
bety0 = t.tw.bety[0]
bets0 = t.tw.bets0
alfx0 = t.tw.alfx[0]
alfy0 = t.tw.alfy[0]

damping_rate_emit_h = 2 * t.tw.damping_constants_turns[0]
damping_rate_emit_zeta = 2 * t.tw.damping_constants_turns[2]

# Compute gaussian noise amplitudes to model quantum excitation
gauss_noise_ampl_px = np.sqrt(t.tw.eq_gemitt_x*damping_rate_emit_h/betx0)
gauss_noise_ampl_x = betx0*gauss_noise_ampl_px
gauss_noise_ampl_py = 0.
gauss_noise_ampl_y = 0.
gauss_noise_ampl_delta = np.sqrt(2*t.tw.eq_gemitt_x*damping_rate_emit_zeta/bets0)

# RF parameters (set manually)
vrf = 60.e6
frf = 800.032901502974e6
lag_rf = 180.

# I go for linear RF for now, will change later
ring_map = xt.LineSegmentMap(
    length=t.tw.s[-1],
    qx=t.tw.qx,
    qy=t.tw.qy,
    dqx=t.tw.dqx,
    dqy=t.tw.dqy,
    momentum_compaction_factor=t.tw.momentum_compaction_factor,
    voltage_rf=vrf,
    frequency_rf=frf,
    lag_rf=lag_rf,
    betx=betx0,
    bety=bety0,
    alfx=alfx0,
    alfy=alfy0,
    damping_rate_x=t.tw.damping_constants_turns[0],
    damping_rate_px=t.tw.damping_constants_turns[0],
    damping_rate_y=t.tw.damping_constants_turns[1],
    damping_rate_py=t.tw.damping_constants_turns[1],
    # In longitudinal all damping goes on the momentum
    damping_rate_zeta=0.0,
    damping_rate_pzeta=t.tw.damping_constants_turns[2] * 2,
    gauss_noise_ampl_x=gauss_noise_ampl_x,
    gauss_noise_ampl_px=gauss_noise_ampl_px,
    gauss_noise_ampl_y=gauss_noise_ampl_y,
    gauss_noise_ampl_py=gauss_noise_ampl_py,
    gauss_noise_ampl_zeta=0.0,
    gauss_noise_ampl_pzeta=gauss_noise_ampl_delta,
)

env = t.line.env
env.elements['ring_map'] = ring_map

# Build line with ring_map
line_map = env.new_line(name='line_map', components=[
    'EmittanceMonitor', 'ibskick', 'ring_map', 'Damper']) # Remember to add wakefields
line_map.particle_ref = t.line.particle_ref.copy()
line_map._needs_rng = True

# -----------------------------------------------------------------------------

# CHECKS:

# I make a line with the LineSegmentMap alone and without quantum excitation
# to check my settings
ring_map_no_excit = ring_map.copy()
ring_map_no_excit.gauss_noise_matrix = 0
lcheck = xt.Line(elements=[ring_map_no_excit])
lcheck._needs_rng = True
lcheck.particle_ref = t.line.particle_ref.copy()

tw_check = lcheck.twiss()

import xobjects as xo
xo.assert_allclose(tw_check.betx[0], t.tw.betx[0], rtol=1e-4, atol=0)
xo.assert_allclose(tw_check.bety[0], t.tw.bety[0], rtol=1e-4, atol=0)
xo.assert_allclose(tw_check.alfx[0], t.tw.alfx[0], rtol=1e-4, atol=0)
xo.assert_allclose(tw_check.alfy[0], t.tw.alfy[0], rtol=1e-4, atol=0)
xo.assert_allclose(tw_check.dx[0], t.tw.dx[0], atol=1e-4, rtol=0)
xo.assert_allclose(tw_check.dy[0], t.tw.dy[0], atol=1e-4, rtol=0)
xo.assert_allclose(tw_check.qx, np.mod(t.tw.qx, 1), atol=1e-5, rtol=0)
xo.assert_allclose(tw_check.qy, np.mod(t.tw.qy, 1), atol=1e-5, rtol=0)
xo.assert_allclose(tw_check.dqx, t.tw.dqx, atol=1e-2, rtol=0)
xo.assert_allclose(tw_check.dqy, t.tw.dqy, atol=1e-2, rtol=0)
xo.assert_allclose(tw_check.momentum_compaction_factor,
                   t.tw.momentum_compaction_factor,
                   atol=1e-7, rtol=0)
xo.assert_allclose(tw_check.qs, t.tw.qs, atol=2e-4, rtol=0)
xo.assert_allclose(1-tw_check.nux[-1], t.tw.damping_constants_turns[0],
                   rtol=1e-4, atol=0)
xo.assert_allclose(1-tw_check.nuy[-1], t.tw.damping_constants_turns[1],
                   rtol=1e-4, atol=0)
xo.assert_allclose(1-tw_check.nuzeta[-1], t.tw.damping_constants_turns[2],
                   rtol=1e-4, atol=0)


