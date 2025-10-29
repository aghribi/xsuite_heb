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
from classes.utilities import beam_param2 # import lattice and beam_param

# import beam parameters
M = beam_param2(mode='z')

# import lattice and create line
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

# create bunch
physemit_x                  = M.epsnx / M.gamma # geometric emittance
physemit_y                  = M.epsny / M.gamma # geometric emittance
beta_x                      = np.average(tw1.betx)#M.C / (2*np.pi*M.Qx) # horizontal beta function
beta_y                      = np.average(tw1.bety)#M.C / (2*np.pi*M.Qy) # vertical beta function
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
                     zeta      = M.sigmaz * np.random.randn(n_macroparticles), #eq_sigmaz * np.random.randn(n_macroparticles), #
                     delta     = M.sig_e_eq * np.random.randn(n_macroparticles),
                     weight    = bunch_intensity / n_macroparticles,
                     line      = line1,
                     )

# configure ibs kick and add ibs element
ibs_kick = xf.IBSKineticKick(num_slices=50)
line1.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=-1, update_every=1)
line1.discard_tracker()
line1.append_element(ibs_kick, 'ibs_kick')
line1.build_tracker(_context=context)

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
    line1.track(particles,num_turns=chunk_size, turn_by_turn_monitor=monitor, with_progress=False)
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
output_file = '20240920_1659.json'
with open(output_file, 'w') as json_file:
        json.dump(output, json_file)