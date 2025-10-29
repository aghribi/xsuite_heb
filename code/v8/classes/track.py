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
import h5py
from classes.utilities import beam_param2 # import lattice and beam_param
from classes.utilities import make_unique
import xtrack as xt
import xpart as xp
import xfields as xf
import xobjects as xo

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
        self._build_line()
        self._part_ref()
        self._cbuild()
        self._tracker()
        self._tracking()
        self.dump_data()

    def _param(self):
        _inputs = self._inputs
        if _inputs is None:
            print('simulation parameters not defined --> switching to defaults')
        else:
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
            self.damper_bool        = _inputs['damper']
            self.comp               = _inputs['comp'] # can be local, feynman, ccin2p3, criann or lxplus - modifies the paths
            self.par_from_optics    = _inputs['par_from_optics'],
            self.map                = _inputs['map']
            if self.damper_bool == True:
                self.damping_time = _inputs['damping_time'] # turns
                print('Damper is on with ' + str(self.damping_time) + 's damping time')

            ######################################
            # define beam and lattice parameters #
            ######################################
            #--
            # import beam and lattice parameters from external file 
            #--
            M = beam_param2(mode=self.mode) # mode can be "z", "w", "zh" or "ttbar"
            print('mode is ' + self.mode)
            #--
            # define parameters for building linesegmentmap
            #--
            parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
            input_dir = parent_dir + '/input_data'
            path1 = input_dir + '/optics/pa_31_0/fodo/'
            fodo = 'heb_ring_withcav.seq'
            fodo_json = 'heb_ring_withcav.json'
            path2 = input_dir + '/optics/pa_31_0/hfd/'
            hfd = 'heb_ring_withcav-2.seq'
            hfd_json = 'heb_ring_withcav-2.json'
            self.optics_file = path1 + fodo_json

            self.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)

            if self.par_from_optics == True:
                line1 = xt.Line.from_json(self.optics_file)
                self.tw1 = line1.twiss(method='6d', particle_ref=self.particle_ref)             
                self.q_x_set                     = self.tw1.qx # horizontal tune
                self.q_y_set                     = self.tw1.qy # vertical tune
                self.Q_s_set                     = self.tw1.qs # synchrotron tune
                self.beta_x                      = self.tw1.betx[0] # horizontal beta function
                self.beta_y                      = self.tw1.bety[0] # vertical beta function
                self.dqx                         = self.tw1.dqx # horizontal chromaticity
                self.dqy                         = self.tw1.dqx # vertical chromaticity
                self.alpha_x                     = self.tw1.alfx[0] # horizontal alpha function
                self.alpha_y                     = self.tw1.alfy[0] # horizontal beta function
                self.dx                          = self.tw1.dx[0] # horizontal dispersion
                self.dy                          = self.tw1.dy[0] # vertical dispersion
                self.gamma_x                     = self.tw1.gamx[0]
                self.gamma_y                     = self.tw1.gamy[0]
            else :          
                self.q_x_set                     = M.Qx # horizontal tune
                self.q_y_set                     = M.Qy # vertical tune
                self.Q_s_set                     = M.Qs # synchrotron tune
                self.beta_x                      = M.C / (2*np.pi*M.Qx) # horizontal beta function
                self.beta_y                      = M.C / (2*np.pi*M.Qy) # vertical beta function
                self.dqx                         = M.chix # horizontal chromaticity
                self.dqy                         = M.chiy # vertical chromaticity
                self.alpha_x                     = 0 # horizontal alpha function
                self.alpha_y                     = 0 # horizontal beta function
                self.dx                          = 0.21045108438984667 # horizontal dispersion
                self.dy                          = 0 # vertical dispersion           
                self.gamma_x                     = (1.0 + self.alpha_x**2) / self.beta_x
                self.gamma_y                     = (1.0 + self.alpha_y**2) / self.beta_y

            self.equ_emit_x                  = M.Cq * M.I5 / M.I2 # equilibrium horizontal emittance
            self.equ_emit_y                  = self.equ_emit_x * M.coupling # equilibrium vertical emittance
            self.equ_delta                   = M.sig_e_eq # equilibrium energy dispersion
            self.physemit_x                  = M.epsnx / M.gamma # geometric emittance
            self.physemit_y                  = M.epsny / M.gamma # geometric emittance
            self.lambda_rf                   = cons.c / M.freq # wavelength           
            self.equ_length                  = np.sqrt(2*np.pi*(1/M.gamma**2-M.alpha)/self.lambda_rf/M.Vtot*M.C*1/np.cos(M.phi_s*np.pi/180)*M.Etot)*self.equ_delta*self.lambda_rf/2/np.pi # from Antoine Chance excel sheet
            self.beta_s                      = self.equ_length / self.equ_delta # longitudinal beta function
            self.equ_emit_s                  = self.equ_length * self.equ_delta # equilibrium longitudinal emittance
            self.energy                      = M.Etot # reference energy
            self.length                      = M.C # length of the machine
            self.U0                          = M.U0 # energy loss per turn [eV]
            self.Vtot                        = M.Vtot # total cavities voltage [V]
            self.freq                        = M.freq # cavities frequency [Hz]
            self.gamma                       = M.gamma
            self.sigmaz                      = M.sigmaz # bunch length [m]
            self.alpha                       = M.alpha # momentum compaction factor

            if self.SR == 'quantum':
                self.damping_time_s              = M.damp_s * cons.c / M.C # longitudinal damping time at injection energy [turns]
                self.damping_time_h              = M.damp_xy * cons.c / M.C # horizontal damping time at injection energy [turns]
                self.damping_time_v              = M.damp_xy * cons.c / M.C # vertical damping time at injection energy [turns]
                self.damping_rate_h              = 2 / self.damping_time_h  # horizontal emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
                self.damping_rate_v              = 2 / self.damping_time_v  # vertical emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
                self.damping_rate_s              = 2 / self.damping_time_s  # longitudinal emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
                #--
                # Setting up diagonal terms of the damping and diffusion matrix based on radiation properties
                #--
                self.damping_rate_x              = self.damping_rate_h/2
                self.damping_rate_px             = self.damping_rate_h/2
                self.damping_rate_y              = self.damping_rate_v/2
                self.damping_rate_py             = self.damping_rate_v/2
                self.damping_rate_pzeta          = self.damping_rate_s
                self.gauss_noise_ampl_px         = np.sqrt(self.equ_emit_x*self.damping_rate_h/self.beta_x)
                self.gauss_noise_ampl_x          = self.beta_x*self.gauss_noise_ampl_px
                self.gauss_noise_ampl_py         = np.sqrt(self.equ_emit_y*self.damping_rate_v/self.beta_y)
                self.gauss_noise_ampl_y          = self.beta_y*self.gauss_noise_ampl_py
                self.gauss_noise_ampl_delta      = np.sqrt(2*self.equ_emit_s*self.damping_rate_s/self.beta_s)
            elif self.SR == 'mean':
                self.damping_time_s              = M.damp_s * cons.c / M.C # longitudinal damping time at injection energy [turns]
                self.damping_time_h              = M.damp_xy * cons.c / M.C # horizontal damping time at injection energy [turns]
                self.damping_time_v              = M.damp_xy * cons.c / M.C # vertical damping time at injection energy [turns]
                self.damping_rate_h              = 2 / self.damping_time_h  # horizontal emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
                self.damping_rate_v              = 2 / self.damping_time_v  # vertical emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
                self.damping_rate_s              = 2 / self.damping_time_s  # longitudinal emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
                self.damping_rate_x              = self.damping_rate_h/2
                self.damping_rate_px             = self.damping_rate_h/2
                self.damping_rate_y              = self.damping_rate_v/2
                self.damping_rate_py             = self.damping_rate_v/2
                self.damping_rate_pzeta          = self.damping_rate_s
            
    # define path directories
    def _dir(self):
        parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
        self.input_dir = parent_dir + '/input_data'
        dir_tag = self._inputs['dir_tag']
        if self._dir_name is not None :
            self.dir_ = self._dir_name + '/'
        else:
            self.dir_ = 'part' + str(int(self.bunch_intensity/1e10)) + '_mode_'+self.mode+'_wake_'+str(int(self.wake))+'_ibs_'+self.ibs+'_sr_'+self.SR+'_'+dir_tag+'/'
        if self.comp == 'feynman':
            self.res_directory = parent_dir + '/.results/results_feynman/' + self.dir_
        elif self.comp == 'ccin2p3':
            self.res_directory = parent_dir + '/.results/results_ccin2p3/' + self.dir_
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
    
    ##############
    # Build line #
    ##############
    def _build_line(self):
        if self.map == True :
            if self.SR == 'mean':
                ring_map = xt.LineSegmentMap(
                        length=self.length,
                        qx=self.q_x_set,
                        qy=self.q_y_set,
                        # qs=self.Q_s_set, # needs to be commented for 6D tracking
                        # bets=self.beta_s, # needs to be commented for 6D tracking
                        betx=self.beta_x,
                        bety=self.beta_y,
                        alfx=self.alpha_x,
                        alfy=self.alpha_y,
                        damping_rate_x=self.damping_rate_x,
                        damping_rate_px=self.damping_rate_px,
                        damping_rate_y=self.damping_rate_y,
                        damping_rate_py=self.damping_rate_py,
                        damping_rate_zeta=0.0,
                        damping_rate_pzeta=self.damping_rate_pzeta,
                        energy_increment           = -1 * self.U0,
                        longitudinal_mode          = 'nonlinear', #'linear_fixed_rf', # needs to be commented for 4D tracking + uncomment betas/qs
                        momentum_compaction_factor = self.alpha, # needs to be commented for 4D tracking + uncomment betas/qs
                        voltage_rf                 = [self.Vtot], # needs to be commented for 4D tracking + uncomment betas/qs
                        frequency_rf               = [self.freq], # needs to be commented for 4D tracking + uncomment betas/qs
                        lag_rf                     = [180 - np.rad2deg(np.arcsin(self.U0/self.Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
                    )
                ring_map.uncorrelated_gauss_noise = False   # Because quantum flactuation in the Line, TWISS and Beam have some problem, So we should turn it of for them.
            elif self.SR == 'quantum':
                ring_map = xt.LineSegmentMap(
                        length=self.length,
                        qx=self.q_x_set,
                        qy=self.q_y_set,
                        # qs=self.Q_s_set, # needs to be commented for 6D tracking
                        # bets=self.beta_s, # needs to be commented for 6D tracking
                        betx=self.beta_x,
                        bety=self.beta_y,
                        alfx=self.alpha_x,
                        alfy=self.alpha_y,
                        damping_rate_x=self.damping_rate_x,
                        damping_rate_px=self.damping_rate_px,
                        damping_rate_y=self.damping_rate_y,
                        damping_rate_py=self.damping_rate_py,
                        damping_rate_zeta=0.0,
                        damping_rate_pzeta=self.damping_rate_pzeta,
                        energy_increment           = -1 * self.U0,
                        gauss_noise_ampl_x=self.gauss_noise_ampl_x,
                        gauss_noise_ampl_px=self.gauss_noise_ampl_px,
                        gauss_noise_ampl_y=self.gauss_noise_ampl_y,
                        gauss_noise_ampl_py=self.gauss_noise_ampl_py,
                        gauss_noise_ampl_zeta=0.0,
                        gauss_noise_ampl_pzeta=self.gauss_noise_ampl_delta,
                        longitudinal_mode          = 'nonlinear', #'linear_fixed_rf', # needs to be commented for 4D tracking + uncomment betas/qs
                        momentum_compaction_factor = self.alpha, # needs to be commented for 4D tracking + uncomment betas/qs
                        voltage_rf                 = [self.Vtot], # needs to be commented for 4D tracking + uncomment betas/qs
                        frequency_rf               = [self.freq], # needs to be commented for 4D tracking + uncomment betas/qs
                        lag_rf                     = [180 - np.rad2deg(np.arcsin(self.U0/self.Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
                    )
                # ring_map.uncorrelated_gauss_noise = False   # Because quantum flactuation in the Line, TWISS and Beam have some problem, So we should turn it of for them.
            else:
                ring_map = xt.LineSegmentMap(
                        length=self.length,
                        qx=self.q_x_set,
                        qy=self.q_y_set,
                        # qs=self.Q_s_set, # needs to be commented for 6D tracking
                        # bets=self.beta_s, # needs to be commented for 6D tracking
                        betx=self.beta_x,
                        bety=self.beta_y,
                        alfx=self.alpha_x,
                        alfy=self.alpha_y,
                        energy_increment           = -1 * self.U0,
                        longitudinal_mode          = 'nonlinear', #'linear_fixed_rf', # needs to be commented for 4D tracking + uncomment betas/qs
                        momentum_compaction_factor = self.alpha, # needs to be commented for 4D tracking + uncomment betas/qs
                        voltage_rf                 = [self.Vtot], # needs to be commented for 4D tracking + uncomment betas/qs
                        frequency_rf               = [self.freq], # needs to be commented for 4D tracking + uncomment betas/qs
                        lag_rf                     = [180 - np.rad2deg(np.arcsin(self.U0/self.Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
                    )
            self.line = xt.Line(elements=[ring_map])
        else :
            self.line = xt.Line.from_json(self.optics_file)
            # self.tw1 = line1.twiss(method='6d', particle_ref=self.particle_ref)
        self.line1 = xt.Line.from_json(self.optics_file)
    #############################
    # Define reference particle #
    #############################
    def _part_ref(self):
        self.line.particle_ref = self.particle_ref

    ##################
    # Choose context and build particles #
    ##################
    def _cbuild(self):
        if self.device == "CPU":
            print("context is CPU")
            self.context = xo.ContextCpu(omp_num_threads=0)
        else:
            self.context = xo.ContextCupy(device=0)
            print(self.context)
            print("context Cupy")
        ####################################
        # Build particle object on context #
        ####################################
        self.particles = xp.Particles(
                                q0        = -1,
                                mass0     = cons.e,
                                energy0   = self.energy,
                                x         = np.sqrt(self.physemit_x * self.beta_x) * (np.random.randn(self.n_macroparticles) + self.mean_x_init),
                                px        = np.sqrt(self.physemit_x / self.beta_x) * np.random.randn(self.n_macroparticles),
                                y         = np.sqrt(self.physemit_y * self.beta_y) * (np.random.randn(self.n_macroparticles) + self.mean_y_init),
                                py        = np.sqrt(self.physemit_y / self.beta_y) * np.random.randn(self.n_macroparticles),
                                zeta      = self.sigmaz * np.random.randn(self.n_macroparticles),
                                delta     = self.equ_delta * np.random.randn(self.n_macroparticles),
                                weight    = self.bunch_intensity/ self.n_macroparticles,
                                _context  = self.context
                                )

        self.particles.circumference = self.length # Needed by pyheadtail

        self.initial_cut_tail_z = np.min(self.particles.zeta) - 0.5*(np.max(self.particles.zeta)-np.min(self.particles.zeta))
        self.initial_cut_head_z = np.max(self.particles.zeta) + 0.5*(np.max(self.particles.zeta)-np.min(self.particles.zeta))

    def _tracker(self):
        #################
        # build tracker #
        #################
        self.line.build_tracker(_context=self.context)
        if self.wake==True:
            print('wake = True')
            #============#
            # Wake-field #
            #============#
            wakefile = self.input_dir + '/heb_wake_round_cu_30.0mm.csv'
            make_unique = lambda filename: f"{filename.rsplit('.', 1)[0]}_{''.join(random.choices(string.ascii_lowercase + string.digits, k=8))}.{filename.rsplit('.', 1)[1]}"
            T = ascii.read(wakefile)
            slicer_for_wakefields = UniformBinSlicer(self.nslice, z_cuts=(self.initial_cut_tail_z, self.initial_cut_head_z))
            temp_file = make_unique('temp.txt')
            print(temp_file)
            np.savetxt(temp_file, np.transpose(np.array(T)))
            waketable = WakeTable(
                temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"]
            )
            os.remove(temp_file)
            wake_field = WakeField(slicer_for_wakefields, waketable)
            self.line.discard_tracker()
            self.line.insert_element(element=wake_field, name='wake_field', index=-1)
            self.line.build_tracker(_context=self.context)
        else:
            print('wake = False')
        
        # Damper
        if self.damper_bool == True:
            damper = TransverseDamper(dampingrate_x=self.damping_time, dampingrate_y=self.damping_time)
            self.line.discard_tracker()
            self.line.append_element(damper, 'Damper')
            self.line.build_tracker(_context=self.context)

        # Initialize random number generator
        self.particles._init_random_number_generator()
        if self.SR=='mean':
            self.line.configure_radiation(model='mean')
        elif self.SR=='quantum':
            self.line.configure_radiation(model='quantum')
            
        if self.ibs is not None:
            #=====#
            # IBS #
            #=====#
            if self.ibs=='analytic':
                print('ibs is analytic/nagaitsev')
                ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=50)
                self.tw = self.line1.twiss(method='6d', particle_ref=self.particle_ref)
                self.line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=-1, update_every=50)
            elif self.ibs=='kinetic':
                print('ibs is kinetic')
                ibs_kick = xf.IBSKineticKick(num_slices=50)
                self.tw = self.line1.twiss(method='6d', particle_ref = self.particle_ref)
                self.line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=-1, update_every=50)
            else:
                print('no ibs')
                print('intrabeam scattering not taken into account. Please define ibs=kinetic or ibs=analytic')

    def _tracking(self):
        chunk_size = 10
        n_chunk = int(np.ceil(self.n_turns/chunk_size))
        self.stats = self._inputs['stats']
        self.momenta = self._inputs['momenta']
        self.mean_x  = []
        self.mean_y  = []
        self.mean_z  = []
        self.sigma_x = []
        self.sigma_y = []
        self.sigma_z = []
        self.sigma_e = []
        self.emit_x  = []
        self.emit_nx = []
        self.emit_y  = []
        self.emit_ny = []
        self.emit_s  = []


        max_mom_order = 10
        mom_x = np.zeros((max_mom_order+1, self.n_turns))
        mom_y = np.zeros((max_mom_order+1, self.n_turns))
        mom_z = np.zeros((max_mom_order+1, self.n_turns))

        pbar = tqdm(range(n_chunk))
        for i_chunk in pbar:
            pbar.set_description(f'Tracking turn {self.particles.at_turn[0]}/{self.n_turns}')
            monitor = xt.ParticlesMonitor(_context=self.context,
                                    start_at_turn=i_chunk*chunk_size, stop_at_turn=(i_chunk+1)*chunk_size,
                                    num_particles=self.n_macroparticles)
            self.line.track(self.particles,num_turns=chunk_size, turn_by_turn_monitor=monitor, with_progress=False)
            if self.stats == True:
                # conmpute statistics
                self.mean_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.x,axis=0)
                self.mean_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.y,axis=0)
                self.mean_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.zeta,axis=0)
                self.sigma_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.x,axis=0)
                self.sigma_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.y,axis=0)
                self.sigma_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.zeta,axis=0)
                self.sigma_e[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.delta,axis=0)
                self.emit_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = 0.5 * (
                                                                        self.gamma_x * monitor.x ** 2
                                                                        + 2 * self.alpha_x *
                                                                        monitor.x * monitor.px[0, :]
                                                                        + self.beta_x * monitor.px ** 2
                                                                        ).mean(axis=0)
                self.emit_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]       = 0.5 * (
                                                                            self.gamma_y * monitor.y ** 2
                                                                            + 2 * self.alpha_y *
                                                                            monitor.y * monitor.py[0, :]
                                                                            + self.beta_y * monitor.py ** 2
                                                                            ).mean(axis=0)
                self.emit_nx[i_chunk*chunk_size:(i_chunk+1)*chunk_size]      = 0.5 * (
                                                                        self.gamma_x * monitor.x ** 2
                                                                        + 2 * self.alpha_x *
                                                                        monitor.x * monitor.px[0, :]
                                                                        + self.beta_x * monitor.px ** 2
                                                                        ).mean(axis=0) * self.gamma
                self.emit_ny[i_chunk*chunk_size:(i_chunk+1)*chunk_size]      = 0.5 * (
                                                                            self.gamma_y * monitor.y ** 2
                                                                            + 2 * self.alpha_y *
                                                                            monitor.y * monitor.py[0, :]
                                                                            + self.beta_y * monitor.py ** 2
                                                                            ).mean(axis=0) * self.gamma
                self.emit_s[i_chunk*chunk_size:(i_chunk+1)*chunk_size]       = 0.5 * (monitor.zeta ** 2 /
                                                                            self.beta_s + self.beta_s * monitor.delta ** 2
                                                                            ).mean(axis=0)
                if self.momenta == True:
                    # evaluate momenta:
                    # '<x> [m], <x*(z-<z>)> [m**2], ...'
                    # '<y> [m], <y*(z-<z>)> [m**2], ...'
                    # '<z> [m], <(z-<z>)**2> [m**2], ...'    
                    mom_x[0,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = self.mean_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
                    mom_y[0,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = self.mean_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
                    mom_z[0,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = self.mean_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
                    z_centred = monitor.zeta-self.mean_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
                    z_centred_powered = z_centred
                    for ii in range(1, max_mom_order+1):
                        mom_x[ii,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average((monitor.x*z_centred_powered),axis=0)
                        mom_y[ii,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average((monitor.y*z_centred_powered),axis=0)
                        z_centred_powered = z_centred_powered*z_centred
                        mom_z[ii,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average((z_centred_powered),axis=0)

    def dump_data(self):
        if self._inputs: 
            json.dump(self._inputs, open(self.res_directory+'input_conf.json', 'w'), indent=4)
        else:
            json.dump(self._defaults_, open(self.res_directory+'input_conf.json', 'w'), indent=4)
        if self.stats == True:
            ## Save statistics to H5 file
            filename = 'data_stats.hdf5'
            hf_bunch = h5py.File(self.data_directory+'/'+filename, 'w')
            dset = hf_bunch.create_dataset('mean_x', data=self.mean_x)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('mean_y', data=self.mean_y)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('mean_z', data=self.mean_z)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('sigma_x', data=self.sigma_x)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('sigma_y', data=self.sigma_y)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('sigma_z', data=self.sigma_z)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('sigma_e', data=self.sigma_e)
            dset.attrs['Units'] = '[]'
            dset = hf_bunch.create_dataset('emit_x', data=self.emit_x)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('emit_y', data=self.emit_y)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('emit_s', data=self.emit_s)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('emit_nx', data=self.emit_nx)
            dset.attrs['Units'] = '[m]'
            dset = hf_bunch.create_dataset('emit_ny', data=self.emit_ny)
            dset.attrs['Units'] = '[m]'
            hf_bunch.close()