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
    ######################################
    # define beam and lattice parameters #
    ######################################
    #--
    # import beam and lattice parameters from external file 
    #--
    M = beam_param2(mode=mode) # mode can be "z", "w", "zh" or "ttbar"
    print('mode is ' + mode)
    #--
    # define parameters for building linesegmentmap
    #--
    q_x_set                     = M.Qx # horizontal tune
    q_y_set                     = M.Qy # vertical tune
    Q_s_set                     = M.Qs # synchrotron tune
    beta_x                      = M.C / (2*np.pi*M.Qx) # horizontal beta function
    beta_y                      = M.C / (2*np.pi*M.Qy) # vertical beta function
    dqx                         = M.chix # horizontal chromaticity
    dqy                         = M.chiy # vertical chromaticity
    alpha_x                     =0 # horizontal alpha function
    alpha_y                     = 0 # horizontal beta function
    dx                          = 0.21045108438984667 # horizontal dispersion
    dy                          = 0 # vertical dispersion
    damping_time_s              = M.damp_s * cons.c / M.C # longitudinal damping time at injection energy [turns]
    damping_time_h              = M.damp_xy * cons.c / M.C # horizontal damping time at injection energy [turns]
    damping_time_v              = M.damp_xy * cons.c / M.C # vertical damping time at injection energy [turns]
    damping_rate_h              = 2 / damping_time_h  # horizontal emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
    damping_rate_v              = 2 / damping_time_v  # vertical emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
    damping_rate_s              = 2 / damping_time_s  # longitudinal emittance damping rate [s-1] or [turns-1] | emittance damping time and not position so multiply by 2
    equ_emit_x                  = M.Cq * M.I5 / M.I2 # equilibrium horizontal emittance
    equ_emit_y                  = equ_emit_x * M.coupling # equilibrium vertical emittance
    equ_delta                   = M.sig_e_eq # equilibrium energy dispersion
    physemit_x                  = M.epsnx / M.gamma # geometric emittance
    physemit_y                  = M.epsny / M.gamma # geometric emittance
    lambda_rf                   = cons.c / M.freq # wavelength
    gamma_x                     = (1.0 + alpha_x**2) / beta_x
    gamma_y                     = (1.0 + alpha_y**2) / beta_y
    equ_length                  = np.sqrt(2*np.pi*(1/M.gamma**2-M.alpha)/lambda_rf/M.Vtot*M.C*1/np.cos(M.phi_s*np.pi/180)*M.Etot)*equ_delta*lambda_rf/2/np.pi # from Antoine Chance excel sheet
    beta_s                      = equ_length / equ_delta # longitudinal beta function
    equ_emit_s                  = equ_length * equ_delta # equilibrium longitudinal emittance
    #--
    # Setting up diagonal terms of the damping and diffusion matrix based on radiation properties
    #--
    damping_rate_x              = damping_rate_h/2
    damping_rate_px             = damping_rate_h/2
    damping_rate_y              = damping_rate_v/2
    damping_rate_py             = damping_rate_v/2
    damping_rate_pzeta          = damping_rate_s
    gauss_noise_ampl_px         = np.sqrt(equ_emit_x*damping_rate_h/beta_x)
    gauss_noise_ampl_x          = beta_x*gauss_noise_ampl_px
    gauss_noise_ampl_py         = np.sqrt(equ_emit_y*damping_rate_v/beta_y)
    gauss_noise_ampl_y          = beta_y*gauss_noise_ampl_py
    gauss_noise_ampl_delta      = np.sqrt(2*equ_emit_s*damping_rate_s/beta_s)
    energy                      = M.Etot # reference energy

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
    ring_map = xt.LineSegmentMap(
        length=M.C,
        qx=q_x_set,
        qy=q_y_set,
        # qs=Q_s_set, # needs to be commented for 6D tracking
        # bets=beta_s, # needs to be commented for 6D tracking
        betx=beta_x,
        bety=beta_y,
        alfx=alpha_x,
        alfy=alpha_y,
        damping_rate_x=damping_rate_x,
        damping_rate_px=damping_rate_px,
        damping_rate_y=damping_rate_y,
        damping_rate_py=damping_rate_py,
        damping_rate_zeta=0.0,
        damping_rate_pzeta=damping_rate_pzeta,
        energy_increment           = -1 * M.U0,
        gauss_noise_ampl_x=gauss_noise_ampl_x,
        gauss_noise_ampl_px=gauss_noise_ampl_px,
        gauss_noise_ampl_y=gauss_noise_ampl_y,
        gauss_noise_ampl_py=gauss_noise_ampl_py,
        gauss_noise_ampl_zeta=0.0,
        gauss_noise_ampl_pzeta=gauss_noise_ampl_delta,
        longitudinal_mode          = 'nonlinear', #'linear_fixed_rf', # needs to be commented for 4D tracking + uncomment betas/qs
        momentum_compaction_factor = M.alpha, # needs to be commented for 4D tracking + uncomment betas/qs
        voltage_rf                 = [M.Vtot], # needs to be commented for 4D tracking + uncomment betas/qs
        frequency_rf               = [M.freq], # needs to be commented for 4D tracking + uncomment betas/qs
        lag_rf                     = [180 - np.rad2deg(np.arcsin(M.U0/M.Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
    )
    line = xt.Line(elements=[ring_map])
    #############################
    # Define reference particle #
    #############################
    line.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)

    ##################
    # Choose context #
    ##################
    if device == "CPU":
        print("context is CPU")
        context = xo.ContextCpu(omp_num_threads=0)
    else:
        context = xo.ContextCupy(device=0)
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
    if wake==True:
        print('wake = True')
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
    else:
        print('wake = False')
        
    if ibs is not None:
        #=====#
        # IBS #
        #=====#
        if ibs=='analytic':
            print('ibs is analytic/nagaitsev')
            ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=50)
            tw = line.twiss(method='6d')
            line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=-1, update_every=50)
        elif ibs=='kinetic':
            print('ibs is kinetic')
            ibs_kick = xf.IBSKineticKick(num_slices=50)
            tw = line.twiss(method='6d')
            line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=-1, update_every=50)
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