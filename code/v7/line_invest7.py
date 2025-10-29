import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
import xcoll as xc
import xfields as xf
import xobjects as xo
import xpart as xp
import xtrack as xt
from classes.utilities import beam_param2, make_unique
import datetime
import json
import os
import scipy.constants as cons
import pandas as pd
from astropy.io import ascii
import random
import string
from tqdm import tqdm
xp.enable_pyheadtail_interface()
from PyHEADTAIL.particles.slicing import UniformBinSlicer
from PyHEADTAIL.impedances.wakes import WakeTable, WakeField
from PyHEADTAIL.feedback.transverse_damper import TransverseDamper

# Load some parameters
M = beam_param2(mode="z")

parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
input_dir = parent_dir + '/input_data'
path1 = input_dir + '/optics/pa_31_0/fodo/'
fodo = 'heb_ring_withcav.seq'
fodo_json = 'heb_ring_withcav.json'
path2 = input_dir + '/optics/pa_31_0/hfd/'
hfd = 'heb_ring_withcav-2.seq'
hfd_json = 'heb_ring_withcav-2.json'
optics_file = path1 + fodo_json
line1 = xt.Line.from_json(optics_file)
particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)
line1.particle_ref = particle_ref
tw1 = line1.twiss(method='6d')
tw1.get_ibs_growth_rates(
    formalism="bjorken-mtingwa",  # also accepts "b&m"
    # formalism="nagaitsev",  #
    total_beam_intensity=2.5e10,
    nemitt_x=M.epsnx,
    nemitt_y=M.epsny,
    sigma_delta=M.sigmae,
    bunch_length=M.sigmaz,
    bunched=True,
)

def track_(tw1, M, betax, betay, dx):
    # importing various parameters from lattice
    q_x_set                     = tw1.qx#M.Qx # horizontal tune
    q_y_set                     = tw1.qy #M.Qy # vertical tune
    Q_s_set                     = tw1.qs # synchrotron tune
    beta_x                      = betax
    beta_y                      = betay
    # beta_x                      = M.C / (2*np.pi*M.Qx) # horizontal beta function
    # beta_y                      = M.C / (2*np.pi*M.Qy) # vertical beta function
    dqx                         = np.average(tw1.dqx)#M.chix # horizontal chromaticity
    dqy                         = np.average(tw1.dqy)#M.chiy # vertical chromaticity
    alpha_x                     = np.average(tw1.alfx) # horizontal alpha function
    alpha_y                     = np.average(tw1.alfy) # horizontal beta function
    dx                          = dx#0.21045108438984667 # horizontal dispersion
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
    ring_map.uncorrelated_gauss_noise = False   # Because quantum flactuation in the Line, TWISS and Beam have some problem, So we should turn it of for them.
    # building line
    context = xo.ContextCpu(omp_num_threads="auto")
    # ring_map = map_(tw1, M, betax=betax, betay=betay)
    line = xt.Line(elements=[ring_map])
    particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)
    line.particle_ref = particle_ref
    line.build_tracker(_context=context)
    n_turns = 60000
    n_macroparticles = int(1e3)
    bunch_intensity = int(4.5e10)#.3e10)
    particles = xp.generate_matched_gaussian_bunch(
        num_particles=n_macroparticles,
        nemitt_x=M.epsnx,
        nemitt_y=M.epsny,
        sigma_z=M.sigmaz,
        total_intensity_particles=bunch_intensity,
        line=line,
    )
    ibs_kick = xf.IBSKineticKick(num_slices=50)
    line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=-1, update_every=1)
    # Configure synchrotron radiation
    line.configure_radiation(model="mean")
    # track
    n_turns = int(60000)
    chunk_size = 10
    # line1.optimize_for_tracking()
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
    pbar = tqdm(range(n_chunk))
    for i_chunk in pbar:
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
                                                                ).mean(axis=0) * gamma
        emit_ny[i_chunk*chunk_size:(i_chunk+1)*chunk_size]      = 0.5 * (
                                                                    gamma_y * monitor.y ** 2
                                                                    + 2 * alpha_y *
                                                                    monitor.y * monitor.py[0, :]
                                                                    + beta_y * monitor.py ** 2
                                                                    ).mean(axis=0) * gamma
        emit_s[i_chunk*chunk_size:(i_chunk+1)*chunk_size]       = 0.5 * (monitor.zeta ** 2 /
                                                                    beta_s + beta_s * monitor.delta ** 2
                                                                    ).mean(axis=0)
    output = {
        'epsx' : {
            'value' : emit_x,
            'label' : r'$\epsilon_x$'
        },
        'epsy' : {
            'value': emit_y,
            'label': r'$\epsilon_y$'
        },

        'sigmaz' : {
            'value': sigma_z,
            'label' : r'$\sigma_z$'
        },
        'sigmae' : {
            'value' : sigma_e,
            'label' : r'$\sigma_e$'
        },
        'betax' : betax,
        'betay' : betay,
        'dx' : dx,
    }

    # import datetime
    # # output_file = '20240920_1650.json'
    output_file = str(datetime.datetime.now())[:-10].replace('-','').replace(':','_').replace(' ','')+'.json'
    output_file = 'dx_0'+str(int(1000*dx))+'_betx_'+str(int(betax))+'.json'
    with open(output_file, 'w') as json_file:
        json.dump(output, json_file)

avbetx = np.average(tw1.betx)
avbety = np.average(tw1.bety)
betax = 60
avdx = np.average(tw1.dx)


# for betax in np.arange(avbetx*0.5, avbetx*1.5, 10):
# for dx in np.linspace(avdx*0.45, avdx*1.1, 10):
for dx in np.linspace(0.07, 0.09, 10):
    track_(tw1, M, betax, avbety, dx)
