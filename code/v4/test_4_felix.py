# import libraries
import json
import numpy as np
from tqdm import tqdm
from xfields.ibs._formulary import _gemitt_x, _gemitt_y, _sigma_delta, _bunch_length
import matplotlib.pyplot as plt
import scipy.constants as cons
import xfields as xf
import xobjects as xo
import xpart as xp
import xtrack as xt
import os
import pandas as pd
import datetime
from classes.utilities import beam_param2 # import lattice and beam_param

# import parameters
M = beam_param2(mode='z')

# context
context = xo.ContextCpu()

# import lattice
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
tw1 = line1.twiss(method='6d', eneloss_and_damping=True)
# tw1.get_ibs_growth_rates(
#     formalism="bjorken-mtingwa",  # also accepts "b&m"
#     # formalism="nagaitsev",  #
#     total_beam_intensity=4.3e10,
#     nemitt_x=M.epsnx,
#     nemitt_y=M.epsny,
#     sigma_delta=M.sigmae,
#     bunch_length=M.sigmaz,
#     bunched=True,
# )

# defining various parameters
# importing various parameters
q_x_set                     = tw1.qx#M.Qx # horizontal tune
q_y_set                     = tw1.qy #M.Qy # vertical tune
Q_s_set                     = tw1.qs # synchrotron tune
beta_x                      = np.average(tw1.betx)#M.C / (2*np.pi*M.Qx) # horizontal beta function
beta_y                      = np.average(tw1.bety)#M.C / (2*np.pi*M.Qy) # vertical beta function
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

# creating linesegmentmap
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

# a second linesegmentmap with zero dispersion - where the ibs kick would be applied
ring_map2 = xt.LineSegmentMap(
            length=0,
            qx=0,
            qy=0,
            # qs=Q_s_set, # needs to be commented for 6D tracking
            # bets=beta_s, # needs to be commented for 6D tracking
            betx=beta_x,
            bety=beta_y,
            dx  = 0,
            dy  = 0,
            dpx = dpx,
            dpy = dpy,
            alfx=alpha_x,
            alfy=alpha_y,
            damping_rate_x=0,
            damping_rate_px=0,
            damping_rate_y=0,
            damping_rate_py=0,
            damping_rate_zeta=0.0,
            damping_rate_pzeta=0,
            energy_increment           = 0,
            longitudinal_mode          = 'nonlinear', #'linear_fixed_rf', # needs to be commented for 4D tracking + uncomment betas/qs
            momentum_compaction_factor = alpha, # needs to be commented for 4D tracking + uncomment betas/qs
            voltage_rf                 = [0], # needs to be commented for 4D tracking + uncomment betas/qs
            frequency_rf               = [freq], # needs to be commented for 4D tracking + uncomment betas/qs
            lag_rf                     = [180 - np.rad2deg(np.arcsin(U0/Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
        )

# creating line
line = xt.Line(elements=[ring_map, ring_map2])
line.particle_ref = particle_ref

# twiss
tw = line.twiss(method='6d', eneloss_and_damping=True)

# build tracker
line.build_tracker(_context=context)

# bunch
n_macroparticles = int(1e3)
mean_x_init = 0
mean_y_init = 0
bunch_intensity = int(4.3e10)
particles = xp.Particles(_context  = context,
                     q0        = -1,
                     mass0     = xp.ELECTRON_MASS_EV,
                     gamma       = M.gamma,
                     x         = np.sqrt(physemit_x * beta_x) * (np.random.randn(n_macroparticles) + mean_x_init), #np.sqrt(eq_emit_x / betagamma) * (np.random.randn(n_macroparticles) + mean_x_init), #
                     px        = np.sqrt(physemit_x / beta_x) * np.random.randn(n_macroparticles), #np.sqrt(eq_emit_x / betagamma) * np.random.randn(n_macroparticles),#
                     y         = np.sqrt(physemit_y * beta_y) * (np.random.randn(n_macroparticles) + mean_y_init), # np.sqrt(eq_emit_y / betagamma) * (np.random.randn(n_macroparticles) + mean_y_init), #
                     py        = np.sqrt(physemit_y / beta_y) * np.random.randn(n_macroparticles), # np.sqrt(eq_emit_y / betagamma) * np.random.randn(n_macroparticles), #
                     zeta      = sigmaz * np.random.randn(n_macroparticles), #eq_sigmaz * np.random.randn(n_macroparticles), #
                     delta     = equ_delta * np.random.randn(n_macroparticles),
                     weight    = bunch_intensity / n_macroparticles,
                     line      = line,
                     )

# synchrotron radiation
line.configure_radiation(model='mean')

# ibs kick
ibs_kick2 = xf.IBSAnalyticalKick(formalism='Nagaitsev' ,num_slices=50)
line1.configure_intrabeam_scattering(element=ibs_kick2, name="ibskick", index=-1, update_every=1)
line.discard_tracker()
line.append_element(ibs_kick2, 'ibs_kick2')
line.build_tracker(_context=context)

# track
n_turns = int(60000)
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
output2 = {
    'epsx' : {
        'value' : emit_x,
        'label' : '$\epsilon_x$'
    },
    'epsy' : {
        'value': emit_y,
        'label': '$\epsilon_y$'
    },

    'sigmaz' : {
        'value': sigma_z,
        'label' : '$\sigma_z$'
    },
    'sigmae' : {
        'value' : sigma_e,
        'label' : '$\sigma_e$'
    },
    'legend' : 'kinetic',
    'comment' : 'tracking the whole lattice'
}

output_file = str(datetime.datetime.now())[:-10].replace('-','').replace(':','_').replace(' ','')+'.json'
with open(output_file, 'w') as json_file:
        json.dump(output2, json_file)