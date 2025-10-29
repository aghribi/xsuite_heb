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
from classes.fccee_heb_param import beam_param2 # import lattice and beam_param
import xcoll as xc
import xtrack as xt
import xpart as xp
import xfields as xf
import xobjects as xo

xp.enable_pyheadtail_interface()
from PyHEADTAIL.particles.slicing import UniformBinSlicer
from PyHEADTAIL.impedances.wakes import WakeTable, WakeField
from PyHEADTAIL.feedback.transverse_damper import TransverseDamper

def track_booster2(damper=True, wake=True, ibs='analytic', mode='z', sim_param=None, device='CPU', filename=None):
    make_unique = lambda filename: f"{filename.rsplit('.', 1)[0]}_{''.join(random.choices(string.ascii_lowercase + string.digits, k=8))}.{filename.rsplit('.', 1)[1]}"
    # default simulation parameters
    param0 = {
        'n_macroparticles' : int(1e3),
        ##Offsets in sigma
        'mean_x_init'        : 0, # offset in sigma
        'mean_y_init'        : 0, # offset in sigma
        'nslice'             : 50,
        'n_turns'            : 1_000,
        'bunch_intensity'    : 4.5e10, # particles per bunch
        'damping_time'       : 310, # damper damping time
        'Wxy':               : True, # transverse wake
        'Wz':                : True, # longitudinal wake
        }
    if sim_param == None:
        sim_param = param0
    n_segments = 1
        ##################
    # Choose context #
    ##################
    if device == "CPU":
        print("context is CPU")
        context = xo.ContextCpu(omp_num_threads=0)
    else:
        import cupy
        cupy.cuda.Device().use()
        context = xo.ContextCupy()
        # context = xo.ContextCupy(device=0)
        print(context)
        print("context Cupy")
    ######################################
    # define beam and lattice parameters #
    ######################################
    #--
    # import beam and lattice parameters from external file 
    #--
    M = beam_param2(mode=mode) # mode can be "z", "w", "zh" or "ttbar"
    print('mode is ' + mode)
    #--
    # import from lattice
    input_dir = os.getcwd() + '/input_data/'
    fodo_json = 'heb_ring_withcav.json'
    optics_file = input_dir + fodo_json
    line1 = xt.Line.from_json(optics_file)
    particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)
    line1.particle_ref = particle_ref
    tw1 = line1.twiss(method='6d')
    #--
    #--
    # define parameters for building linesegmentmap
    #--
    # importing various parameters from lattice
    q_x_set                     = tw1.qx#M.Qx # horizontal tune
    q_y_set                     = tw1.qy #M.Qy # vertical tune
    Q_s_set                     = tw1.qs # synchrotron tune
    beta_x                      = np.average(tw1.betx)#M.C / (2*np.pi*M.Qx) # horizontal beta function
    beta_y                      = np.average(tw1.bety)#M.C / (2*np.pi*M.Qy) # vertical beta function
    # beta_x                      = M.C / (2*np.pi*M.Qx) # horizontal beta function
    # beta_y                      = M.C / (2*np.pi*M.Qy) # vertical beta function
    dqx                         = np.average(tw1.dqx)#M.chix # horizontal chromaticity
    dqy                         = np.average(tw1.dqy)#M.chiy # vertical chromaticity
    alpha_x                     = np.average(tw1.alfx) # horizontal alpha function
    alpha_y                     = np.average(tw1.alfy) # horizontal beta function
    dx                          = np.average(tw1.dx)#0.21045108438984667 # horizontal dispersion
    dy                          = 0. # vertical dispersion           
    dpx                         = np.average(tw1.dpx)
    dpy                         = np.average(tw1.dpy)
    gamma_x                     = (1.0 + alpha_x**2) / beta_x
    gamma_y                     = (1.0 + alpha_y**2) / beta_y
    equ_emit_x                  = M.Cq * M.I5 / M.I2 # equilibrium horizontal emittance
    equ_emit_y                  = equ_emit_x * M.coupling # equilibrium vertical emittance
    equ_delta                   = M.sig_e_eq # equilibrium energy dispersion
    physemit_x                  = M.epsnx / M.gamma # geometric emittance
    physemit_y                  = M.epsny / M.gamma # geometric emittance
    lambda_rf                   = cons.c / M.freq # wavelength           
    equ_length                  = np.sqrt(2*np.pi*(1/M.gamma**2-M.alpha)/lambda_rf/M.Vtot*M.C*1/np.cos(M.phi_s*np.pi/180)*M.Etot)*equ_delta*lambda_rf/2/np.pi # from Antoine Chance excel sheet
    beta_s                      = equ_length / equ_delta # longitudinal beta function
    equ_emit_s                  = equ_length * equ_delta # equilibrium longitudinal emittance
    energy                      = M.Etot # reference energy
    length                      = M.C # length of the machine
    U0                          = M.U0 # energy loss per turn [eV]
    Vtot                        = M.Vtot # total cavities voltage [V]
    freq                        = M.freq # cavities frequency [Hz]
    gamma                       = M.gamma
    sigmaz                      = M.sigmaz # bunch length [m]
    alpha                       = M.alpha # momentum compaction factor
    damping_time_s              = M.damp_s * cons.c / M.C # longitudinal damping time at injection energy [turns]
    damping_time_h              = M.damp_xy * cons.c / M.C # horizontal damping time at injection energy [turns]
    damping_time_v              = M.damp_xy * cons.c / M.C # vertical damping time at injection energy [turns]
    damping_rate_h              = 2 / damping_time_h  # horizontal emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
    damping_rate_v              = 2 / damping_time_v  # vertical emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
    damping_rate_s              = 2 / damping_time_s  # longitudinal emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
    damping_rate_x              = damping_rate_h/2
    damping_rate_px             = damping_rate_h/2
    damping_rate_y              = damping_rate_v/2
    damping_rate_py             = damping_rate_v/2
    damping_rate_pzeta          = damping_rate_s

    ################################
    # Define simulation parameters #
    ################################
    filename = filename
    parent_dir = os.getcwd()
    input_dir = parent_dir + '/input_data'
    n_macroparticles = sim_param['n_macroparticles']
    ##Offsets in sigma
    mean_x_init        = sim_param['mean_x_init'] # offset in sigma
    mean_y_init        = sim_param['mean_y_init'] # offset in sigma
    nslice             = sim_param['nslice']
    n_turns            = sim_param['n_turns']
    bunch_intensity    = sim_param['bunch_intensity']
    Wxy                = sim_param['Wxy']
    Wz                = sim_param['Wz']
    wake               = wake
    ibs                = ibs
    device             = device
    damper             = damper
    if damper == True:
        damping_time = sim_param['damping_time'] # turns
    ##############
    # Build line #
    ##############
 # defining linesegmentmap
    ring_map = xt.LineSegmentMap(
                length=length,
                qx=q_x_set,
                qy=q_y_set,
                # qs=Q_s_set, # needs to be commented for 6D tracking
                # bets=beta_s, # needs to be commented for 6D tracking
                betx=beta_x,
                bety=beta_y,
                dx  = dx,
                dy  = dy,
                dpx = dpx,
                dpy = dpy,
                alfx=alpha_x,
                alfy=alpha_y,
                damping_rate_x=damping_rate_x,
                damping_rate_px=damping_rate_px,
                damping_rate_y=damping_rate_y,
                damping_rate_py=damping_rate_py,
                damping_rate_zeta=0.0,
                damping_rate_pzeta=damping_rate_pzeta,
                energy_increment           = -1 * U0,
                longitudinal_mode          = 'nonlinear', #'linear_fixed_rf', # needs to be commented for 4D tracking + uncomment betas/qs
                momentum_compaction_factor = alpha, # needs to be commented for 4D tracking + uncomment betas/qs
                voltage_rf                 = [Vtot], # needs to be commented for 4D tracking + uncomment betas/qs
                frequency_rf               = [freq], # needs to be commented for 4D tracking + uncomment betas/qs
                lag_rf                     = [180 - np.rad2deg(np.arcsin(U0/Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
            )
    line = xt.Line(elements=[ring_map])
    line.particle_ref = particle_ref
    # line.build_tracker()
    
    print('monitor')
    # Monitor
    # line.discard_tracker()
    emit_mon = xc.EmittanceMonitor.install(line=line, name="EmittanceMonitor", at=0, stop_at_turn=n_turns)
    # part_mon = xt.ParticlesMonitor(_context=context, start_at_turn=0, stop_at_turn=n_turns, num_particles=n_macroparticles)
    # line.insert_element(element=part_mon, name="ParticlesMonitor", index=0)
    line.build_tracker(_context=context)
    print('done monitor')
    
    line.configure_radiation(model="mean")
    tw = line.twiss(method="6d", eneloss_and_damping=True)
    #
 # defining linesegmentmap
    ring_map1 = xt.LineSegmentMap(
                length=length,
                qx=q_x_set,
                qy=q_y_set,
                # qs=Q_s_set, # needs to be commented for 6D tracking
                # bets=beta_s, # needs to be commented for 6D tracking
                betx=beta_x,
                bety=beta_y,
                dx  = np.average(tw1.dx),
                dy  = dy,
                dpx = dpx,
                dpy = dpy,
                alfx=alpha_x,
                alfy=alpha_y,
                damping_rate_x=damping_rate_x,
                damping_rate_px=damping_rate_px,
                damping_rate_y=damping_rate_y,
                damping_rate_py=damping_rate_py,
                damping_rate_zeta=0.0,
                damping_rate_pzeta=damping_rate_pzeta,
                energy_increment           = -1 * U0,
                longitudinal_mode          = 'nonlinear', #'linear_fixed_rf', # needs to be commented for 4D tracking + uncomment betas/qs
                momentum_compaction_factor = alpha, # needs to be commented for 4D tracking + uncomment betas/qs
                voltage_rf                 = [Vtot], # needs to be commented for 4D tracking + uncomment betas/qs
                frequency_rf               = [freq], # needs to be commented for 4D tracking + uncomment betas/qs
                lag_rf                     = [180 - np.rad2deg(np.arcsin(U0/Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
            )
    line2 = xt.Line(elements=[ring_map1])
    line2.build_tracker()
    #############################
    # Define reference particle #
    #############################
    line.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)
    line2.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)

    ####################################
    # Build particle object on context #
    ####################################
    particles = xp.Particles(
                            q0        = -1,
                            mass0     = cons.e,
                            energy0   = energy,
                            x         = np.sqrt(physemit_x * beta_x) * (np.random.randn(n_macroparticles) + mean_x_init),
                            px        = np.sqrt(physemit_x / beta_x) * np.random.randn(n_macroparticles),
                            y         = np.sqrt(physemit_y * beta_y) * (np.random.randn(n_macroparticles) + mean_y_init),
                            py        = np.sqrt(physemit_y / beta_y) * np.random.randn(n_macroparticles),
                            zeta      = M.sigmaz * np.random.randn(n_macroparticles),
                            delta     = equ_delta * np.random.randn(n_macroparticles),
                            weight    = bunch_intensity / n_macroparticles
                            )

    particles.circumference = M.C # Needed by pyheadtail

    initial_cut_tail_z = np.min(particles.zeta) - 0.5*(np.max(particles.zeta)-np.min(particles.zeta))
    initial_cut_head_z = np.max(particles.zeta) + 0.5*(np.max(particles.zeta)-np.min(particles.zeta))

#################
# build tracker #
#################
    ring_map.uncorrelated_gauss_noise = False   # Because quantum flactuation in the Line, TWISS and Beam have some problem, So we should turn it of for them.
    line.build_tracker(_context=context)
    if wake==1:
        print('wake in one kick = transverse + longitudinal')
        #============#
        # Wake-field #
        #============#
        # wakefile = "wake_tot.txt"
        wakefile = input_dir + '/heb_wake_round_cu_30.0mm.csv'
        T = ascii.read(wakefile)
        slicer_for_wakefields = UniformBinSlicer(nslice, z_cuts=(initial_cut_tail_z, initial_cut_head_z))
        # waketable = WakeTable(
        #     wakefile, ["time", "longitudinal", "dipole_x", "dipole_y", "quadrupole_x", "quadrupole_y"]
        # )
        temp_file = make_unique('temp.txt')
        np.savetxt(temp_file, np.transpose(np.array(T)))
        waketable = WakeTable(
            temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"]
        )
        os.remove(temp_file)
        wake_field = WakeField(slicer_for_wakefields, waketable)
        line.discard_tracker()
        line.insert_element(element=wake_field, name='wake_field', index=-1)
        line.build_tracker(_context=context)
    elif wake==2:
        print('wake in two separate kicks - transverse + longutudinal')
        # alternative #
        # ============#
        # Wake-field #
        # ============#
        initial_cut_tail_z = np.min(particles.zeta) - 0.5*(np.max(particles.zeta)-np.min(particles.zeta))
        initial_cut_head_z = np.max(particles.zeta) + 0.5*(np.max(particles.zeta)-np.min(particles.zeta))
        slicer_for_wakefields = UniformBinSlicer(nslice, z_cuts=(initial_cut_tail_z, initial_cut_head_z))
        #--
        list_of_Lwake_sources = []
        list_of_Twake_sources = []
        #--- longitudinal wake
        L_wake_file = input_dir + '/impedances_30mm/output_long_2phdt.txt'
        L_wakefile_columns = ['time', 'longitudinal']
        L_wake = np.loadtxt(L_wake_file, dtype=float)
        temp_file1 = make_unique('temp.txt')
        np.savetxt(temp_file1, np.transpose([L_wake[:,0],L_wake[:,1]]))
        L_wake_table = WakeTable(temp_file1, L_wakefile_columns)
        os.remove(temp_file1)
        list_of_Lwake_sources.append(L_wake_table)
        #-- horziontal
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
        # np.savetxt(temp_file, np.transpose([T_wake_y[:,0],T_wake_y[:,1]/self.n_segments]))
        T_wake_table_y = WakeTable(temp_file2, T_wakefile_columns_y)
        os.remove(temp_file2)
        list_of_Twake_sources.append(T_wake_table_y)
        #-- total
        Lwake_fields = WakeField(slicer_for_wakefields, *list_of_Lwake_sources)
        line.discard_tracker()
        if Wz==True:
            line.insert_element(element=Lwake_fields, name='Lwake_fields', index=-1)
        #--
        Twake_fields = WakeField(slicer_for_wakefields, *list_of_Twake_sources)
        if Wxy==True:
            line.insert_element(element=Twake_fields, name='Twake_fields', index=-1)
        # #--
        line.build_tracker(_context=context)
    else:
        print('wake = False')
        
    if ibs is not None:
        #=====#
        # IBS #
        #=====#
        if ibs=='analytic':
            print('ibs is analytic/nagaitsev')
            # ibs kick is here calculated from the line
            ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=50)
            line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=-1, update_every=1)
            # ibs kick is calculated from the lattice
            # ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=nslice)
            # line1.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=-1, update_every=1)
            # line1.discard_tracker()
            # line.discard_tracker()
            # line.insert_element(element=ibs_kick, name="ibskick", index=-1)
            # line.build_tracker(_context=context)
            
        elif ibs=='kinetic':
            print('ibs is kinetic')
            ibs_kick = xf.IBSKineticKick(num_slices=50)
            line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=-1, update_every=1)
            # ibs kick is calculated from the lattice
            # ibs_kick = xf.IBSKineticKick(num_slices=nslice)
            # line1.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=-1, update_every=1)
            # line.discard_tracker()
            # line.insert_element(element=ibs_kick, name="ibskick", index=-1)
            # line.build_tracker(_context=context)
        else:
            print('no ibs')
            print('intrabeam scattering not taken into account. Please define ibs=kinetic or ibs=analytic')
    # line.configure_radiation(model='quantum')
    
    # Damper
    if damper == True:
        damper = TransverseDamper(dampingrate_x=damping_time, dampingrate_y=damping_time)
        line.discard_tracker()
        line.append_element(damper, 'Damper')
        line.build_tracker(_context=context)
    # print(line.element_names)
    # 
    # Initialize random number generator
    particles._init_random_number_generator()
    # Track!
    # line.track(particles, num_turns=n_turns,
            # turn_by_turn_monitor=True, with_progress=True)
    
    #########
    # Track #
    #########

    # Use the particle monitor to only track chunks of turns, this helps to not overload the memory. Saves data at every chunk so it is available in the exit folder during simulation.

    # elements = [arc, wake_field]
    # line = xt.Line(elements=elements)
    # line.build_tracker()
    
    line.configure_radiation(model='quantum')

    # And now we can track and let the monitors do their job
    line.track(particles, num_turns=n_turns, with_progress=1)

    output2 = {
        'epsx' : {
            'value' : emit_mon.gemitt_x.tolist(),
            'label' : r'$\epsilon_x$'
        },
        'epsy' : {
            'value': emit_mon.gemitt_y.tolist(),
            'label': r'$\epsilon_y$'
        },

        'sigmaz' : {
            'value': emit_mon.gemitt_zeta.tolist(),
            'label' : r'$\sigma_z$',
            'legend' : 'Analytic Nagaitsev',
            'comment' : 'configure radiation quantum before tracking + slicing thick elements - bends to 8'
        }
    }

    with open(filename, 'w') as json_file:
            json.dump(output2, json_file)