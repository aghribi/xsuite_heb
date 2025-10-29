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
        'damping_time'       : 310 # damper damping time
        }
    if sim_param == None:
        sim_param = param0
    n_segments = 1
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
    dqx                         = 0#np.average(tw1.dqx)#M.chix # horizontal chromaticity
    dqy                         = 0#np.average(tw1.dqy)#M.chiy # vertical chromaticity
    alpha_x                     = 0#np.average(tw1.alfx) # horizontal alpha function
    alpha_y                     = 0#np.average(tw1.alfy) # horizontal beta function
    dx                          = 0#np.average(tw1.dx)#0.21045108438984667 # horizontal dispersion
    dy                          = 0. # vertical dispersion           
    dpx                         = 0#np.average(tw1.dpx)
    dpy                         = 0#np.average(tw1.dpy)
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
        line.insert_element(element=Lwake_fields, name='Lwake_fields', index=-1)
        #--
        Twake_fields = WakeField(slicer_for_wakefields, *list_of_Twake_sources)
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
    print(line.element_names)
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

    chunk_size = 10
    n_chunk = int(np.ceil(n_turns/chunk_size))

    mean_x  = []
    mean_y  = []
    mean_z  = []
    sigma_x = []
    sigma_y = []
    sigma_z = []
    sigma_e = []
    emit_x  = []
    emit_nx = []
    emit_y  = []
    emit_ny = []
    emit_s  = []


    max_mom_order = 10
    mom_x = np.zeros((max_mom_order+1, n_turns))
    mom_y = np.zeros((max_mom_order+1, n_turns))
    mom_z = np.zeros((max_mom_order+1, n_turns))

    pbar = tqdm(range(n_chunk))
    for i_chunk in pbar:
        # print(f'Chunk {i_chunk}/{n_chunk}',particles.at_turn[0])
        pbar.set_description(f'Tracking turn {particles.at_turn[0]}/{n_turns}')
        monitor = xt.ParticlesMonitor(_context=context,
                                start_at_turn=i_chunk*chunk_size, stop_at_turn=(i_chunk+1)*chunk_size,
                                num_particles=n_macroparticles)
        line.track(particles,num_turns=chunk_size, turn_by_turn_monitor=monitor, with_progress=False)
        # conmpute statistics
        mean_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.x,axis=0)
        mean_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.y,axis=0)
        mean_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.zeta,axis=0)
        sigma_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.x,axis=0)
        sigma_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.y,axis=0)
        sigma_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.zeta,axis=0)
        sigma_e[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.delta,axis=0)
        emit_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = 0.5 * (
                                                                gamma_x * monitor.x ** 2
                                                                + 2 * alpha_x *
                                                                monitor.x * monitor.px[0, :]
                                                                + beta_x * monitor.px ** 2
                                                                ).mean(axis=0)
        emit_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]       = 0.5 * (
                                                                    gamma_y * monitor.y ** 2
                                                                    + 2 * alpha_y *
                                                                    monitor.y * monitor.py[0, :]
                                                                    + beta_y * monitor.py ** 2
                                                                    ).mean(axis=0)
        emit_nx[i_chunk*chunk_size:(i_chunk+1)*chunk_size]      = 0.5 * (
                                                                gamma_x * monitor.x ** 2
                                                                + 2 * alpha_x *
                                                                monitor.x * monitor.px[0, :]
                                                                + beta_x * monitor.px ** 2
                                                                ).mean(axis=0) * M.gamma
        emit_ny[i_chunk*chunk_size:(i_chunk+1)*chunk_size]      = 0.5 * (
                                                                    gamma_y * monitor.y ** 2
                                                                    + 2 * alpha_y *
                                                                    monitor.y * monitor.py[0, :]
                                                                    + beta_y * monitor.py ** 2
                                                                    ).mean(axis=0) * M.gamma
        emit_s[i_chunk*chunk_size:(i_chunk+1)*chunk_size]       = 0.5 * (monitor.zeta ** 2 /
                                                                    beta_s + beta_s * monitor.delta ** 2
                                                                    ).mean(axis=0)
        # evaluate momenta:
        # '<x> [m], <x*(z-<z>)> [m**2], ...'
        # '<y> [m], <y*(z-<z>)> [m**2], ...'
        # '<z> [m], <(z-<z>)**2> [m**2], ...'    
        mom_x[0,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = mean_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
        mom_y[0,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = mean_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
        mom_z[0,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = mean_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
        z_centred = monitor.zeta-mean_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]
        z_centred_powered = z_centred
        for ii in range(1, max_mom_order+1):
            mom_x[ii,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average((monitor.x*z_centred_powered),axis=0)
            mom_y[ii,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average((monitor.y*z_centred_powered),axis=0)
            z_centred_powered = z_centred_powered*z_centred
            mom_z[ii,i_chunk*chunk_size:(i_chunk+1)*chunk_size] = np.average((z_centred_powered),axis=0)
    
    if filename is not None:
        ## Save statistics to H5 file
        hf_bunch = h5py.File('outputs/'+filename, 'w')
        dset = hf_bunch.create_dataset('mean_x', data=mean_x)
        dset.attrs['Units'] = '[m]'
        dset = hf_bunch.create_dataset('mean_y', data=mean_y)
        dset.attrs['Units'] = '[m]'
        dset = hf_bunch.create_dataset('mean_z', data=mean_z)
        dset.attrs['Units'] = '[m]'
        dset = hf_bunch.create_dataset('sigma_x', data=sigma_x)
        dset.attrs['Units'] = '[m]'
        dset = hf_bunch.create_dataset('sigma_y', data=sigma_y)
        dset.attrs['Units'] = '[m]'
        dset = hf_bunch.create_dataset('sigma_z', data=sigma_z)
        dset.attrs['Units'] = '[m]'
        dset = hf_bunch.create_dataset('sigma_e', data=sigma_e)
        dset.attrs['Units'] = '[]'
        dset = hf_bunch.create_dataset('emit_x', data=emit_x)
        dset.attrs['Units'] = '[m]'
        dset = hf_bunch.create_dataset('emit_y', data=emit_y)
        dset.attrs['Units'] = '[m]'
        dset = hf_bunch.create_dataset('emit_s', data=emit_s)
        dset.attrs['Units'] = '[m]'
        dset = hf_bunch.create_dataset('emit_nx', data=emit_nx)
        dset.attrs['Units'] = '[m]'
        dset = hf_bunch.create_dataset('emit_ny', data=emit_ny)
        dset.attrs['Units'] = '[m]'
        hf_bunch.close()
    print('data saved in '+filename)