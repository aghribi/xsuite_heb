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
from classes.utilities import beam_param2 # import lattice and beam_param
from classes.utilities import make_unique
import xtrack as xt
import xpart as xp
import xfields as xf
import xobjects as xo
import xcoll as xc
xp.enable_pyheadtail_interface()
from PyHEADTAIL.particles.slicing import UniformBinSlicer
from PyHEADTAIL.impedances.wakes import WakeTable, WakeField
from PyHEADTAIL.feedback.transverse_damper import TransverseDamper

class track_booster:
    _defaults_ ={
        'n_macroparticles' : int(1e4),
        ##Offsets in sigma
        'mean_x_init'       : 0, # offset in sigma
        'mean_y_init'       : 0, # offset in sigma
        'nslice'            : 50,
        'n_turns'           : 60_000,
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

    def __init__(self, _inputs=None, _dir_name=None, **kw):
        kw_loc = dict(track_booster._defaults_)
        kw_loc.update(kw)
        self._inputs = _inputs
        self._dir_name = _dir_name
        for key, val in kw_loc.items():
            setattr(self, key, val)
        self._param()
        self._dir()
        self._context()
        self._line()
        self._part_ref()
        self._monitor()
        self._wake()
        self._ibs()
        self._radiation()
        self._damper()
        self._track()
        self._save_data()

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
        #--
        # define parameters for building linesegmentmap
        #--
        self.parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
        input_dir = self.parent_dir + '/input_data'
        path1 = input_dir + '/optics/pa_31_0/fodo/'
        fodo = 'heb_ring_withcav.seq'
        fodo_json = 'heb_ring_withcav.json'
        path2 = input_dir + '/optics/pa_31_0/hfd/'
        hfd = 'heb_ring_withcav-2.seq'
        hfd_json = 'heb_ring_withcav-2.json'
        self.optics_file = path1 + fodo_json

    # define path directories
    def _dir(self):
        # parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
        self.input_dir = self.parent_dir + '/input_data'
        dir_tag = self._inputs['dir_tag'] + '/'
        if self._dir_name is not None :
            self.dir_ = self._dir_name + '/'
        else:
            self.dir_ = dir_tag + 'part' + str(int(self.bunch_intensity/1e10)) + '_mode_'+self.mode+'_wake_'+str(self.wake)+'_ibs_'+str(self.ibs)+'_sr_'+self.SR+'_'+'/'
        if self.comp == 'criann':
            self.res_directory = self.parent_dir + '/results/results_criann/' + self.dir_
        elif self.comp == 'feynman':
            self.res_directory = self.parent_dir + '/results/results_feynman/' + self.dir_
        elif self.comp == 'ccin2p3':
            self.res_directory = self.parent_dir + '/results/results_ccin2p3/' + self.dir_
        elif self.comp == 'lxplus':
            self.res_directory = '/eos/project-f/fcc-ee-ce/Adnan/_dev_collective_effects/fccee_collective_effects/pyhdt_heb/heb_single_bunch/.results/results_lxplus/' + self.dir_
        elif self.comp == 'local':
            self.res_directory = self.parent_dir + '/results/results_local/' + self.dir_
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
            ### xt.Strategy(slicing=xt.Teapot(2), element_type=xt.Drift),  # <<<<
            ### xt.Strategy(slicing=None) <<<<<<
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
        if self.SR=='mean':
            print('configuring mean radiation ...')
            self.line.discard_tracker()
            self.line.build_tracker(_context=xo.ContextCpu())
            self.line.configure_radiation(model='mean')
            # print('6d twiss ongoing ...')
            # self.tw = self.line.twiss(method="6d", eneloss_and_damping=True)
        elif self.SR=='quantum':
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
    def _ibs(self):
        df = self.tw.to_pandas()
        if self.ibs=='analytic':
            print('adding IBS ...')
            ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=50)
            self.line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=df.dx.idxmin(), update_every=1)
            print('ibs is analytic/nagaitsev')
        elif self.ibs=='kinetic':
            print('adding IBS ...')
            ibs_kick = xf.IBSKineticKick(num_slices=50)
            self.line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=df.dx.idxmin(), update_every=1)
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
    