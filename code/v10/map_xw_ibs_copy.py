#=====
#import libraries
import pandas as pd
from _classes.utilities import dump_data, beam_param2#, make_unique
# import matplotlib.pyplot as plt
import numpy as np
# from astropy.table import QTable, Table
from astropy import units as u
# from astropy.io import ascii
# import json
# import scipy.constants as cons
# import random
# import string
import os
from tqdm import tqdm
import warnings
import sys
# import datetime
# import h5py
import xtrack as xt
import xpart as xp
import xfields as xf
import xobjects as xo
import xcoll as xc
import xwakes as xw
import pickle
if not sys.warnoptions:
    warnings.simplefilter("ignore")
xp.enable_pyheadtail_interface()
# from PyHEADTAIL.particles.generators import generate_Gaussian6DTwiss
# from PyHEADTAIL.particles.slicing import UniformBinSlicer
# from PyHEADTAIL.impedances.wakes import WakeTable, WakeField
# from PyHEADTAIL.feedback.transverse_damper import TransverseDamper
# from PyHEADTAIL.trackers.transverse_tracking import TransverseSegmentMap
# from PyHEADTAIL.trackers.longitudinal_tracking import LinearMap
# from PyHEADTAIL.trackers.detuners import ChromaticitySegment, AmplitudeDetuningSegment
import sys

# input parameters
n_turns = 60000
chunk_size = 10
bunch_intensity = 1#2.5e10#float(sys.argv[1]) * 1e10#
n_macroparticles = 10000
vrf = 60.e6
frf = 800.032901502974e6
lag_rf = 180.
n_chunk = int(np.ceil(n_turns/chunk_size))
ctx = xo.ContextCpu(omp_num_threads="auto")
# ctx = xo.ContextCpu()
# ctx = xo.ContextCupy()
M = beam_param2(mode='z')
sigma_z=M.sigmaz
fodo_json = '_inputs/heb_ring_withcav.json'
ibs = 0
wake = 1
detuning = 0
dispersion = 0
origin = 'map'
kernel = 'omp'
# filename = '_outputs/test.json'
filename = '_outputs/' + origin + '_xw' + str(wake) + '_det' + str(detuning) + '_disp' + str(dispersion) + '_np' + str(bunch_intensity*1e-10).replace('.','_') + '_alt2.json'#str(datetime.datetime.now())[:-10].replace('-','').replace(':','_').replace(' ','')+'.json'

inputs_ = {
    'bunch_intensity' : bunch_intensity,
    'n_macroparticles' : n_macroparticles,
    'optics_file' : fodo_json,
    'ibs' : ibs,
    'wake' : wake,
    'detuning' : detuning,
    'dispersion' : dispersion,
    'origin' : origin,
    'kernel': kernel,
    'comment': 'no wake, no gaussian noise, no dispersion, no detuning'
}

# creating line
line = xt.Line.from_json(fodo_json)
particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)
line.particle_ref = particle_ref
#slicing the line
line.slice_thick_elements(
slicing_strategies=[
    # Slicing with thin elements
    xt.Strategy(slicing=xt.Teapot(2)), # (1) Default applied to all elements
    xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Bend), # (2) Selection by element type
    xt.Strategy(slicing=xt.Teapot(5), element_type=xt.Quadrupole),  # (4) Selection by element type
    xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Sextupole),  # (4) Selection by element type
])

line.build_tracker()

line.configure_radiation(model='mean')

tw = line.twiss(method="6d", eneloss_and_damping=True)
df = tw.to_pandas()
betax_0 = M.C / (2*np.pi*tw.qx) # betax from the tune
betay_0 = M.C / (2*np.pi*tw.qy) # betax from the tune

# the 10 closest values to the betax_0
df['distance'] = abs(df.betx - betax_0)
closest = df.nsmallest(10, 'distance')
closest = closest.drop('distance', axis=1)
index = closest.dx.idxmin()
betax = betax_0#closest.betx[index]
betay = betay_0#closest.bety[index]
alphax = closest.alfx[index]
alphay = closest.alfy[index]
dx = closest.dx[index]
dy = closest.dy[index]

line_ref = line.copy()

if ibs == 1:
    ibs_kick = xf.IBSKineticKick(num_slices=50)
    line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=index, update_every=1)
    ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=50)
    # in madx, growth every 0.05404s

# damping rates
damping_rate_emit_h = 2 * tw.damping_constants_turns[0]
damping_rate_emit_zeta = 2 * tw.damping_constants_turns[2]

# Compute gaussian noise amplitudes to model quantum excitation
gauss_noise_ampl_px = np.sqrt(tw.eq_gemitt_x * damping_rate_emit_h / tw.betx[index])
gauss_noise_ampl_x = tw.betx[index] * gauss_noise_ampl_px
gauss_noise_ampl_py = 0.
gauss_noise_ampl_y = 0.
gauss_noise_ampl_delta = np.sqrt(2 * tw.eq_gemitt_x * damping_rate_emit_zeta / tw.bets0)

# amplitude detuning
line_ref.build_tracker()
det_= line_ref.get_amplitude_detuning_coefficients(
    nemitt_x=M.epsnx, 
    nemitt_y=M.epsny, 
    num_turns=500, 
    a0_sigmas=0.01, 
    a1_sigmas=0.1, 
    a2_sigmas=0.2
)
det_xx = det_['det_xx']
det_yy = det_['det_yy']
det_xy = det_['det_xy']
det_yx = det_['det_yx']

# linear RF for now
ring_map = xt.LineSegmentMap(
    length=tw.s[-1],
    qx=tw.qx,
    qy=tw.qy,
    dqx=tw.dqx,
    dqy=tw.dqy,
    momentum_compaction_factor=tw.momentum_compaction_factor,
    # voltage_rf=vrf,
    # frequency_rf=frf,
    # lag_rf=lag_rf,
    betx=betax,#tw.betx[index],
    bety=betay,#tw.bety[index],
    alfx=alphax,#tw.alfx[index],
    alfy=alphay,#tw.alfy[index],
    dx = 0,#[dx,0],
    dy = 0,#[dy,0],
    det_xx=0,#det_xx,
    det_xy=0,#det_xy,
    det_yy=0,#det_xx,
    det_yx=0,#det_xy,    
    damping_rate_x=tw.damping_constants_turns[0],
    damping_rate_px=tw.damping_constants_turns[0],
    damping_rate_y=tw.damping_constants_turns[1],
    damping_rate_py=tw.damping_constants_turns[1],
    # In longitudinal all damping goes on the momentum
    damping_rate_zeta=0,
    damping_rate_pzeta=tw.damping_constants_turns[2] * 2,
    # gauss_noise_ampl_x=gauss_noise_ampl_x,
    # gauss_noise_ampl_px=gauss_noise_ampl_px,
    # gauss_noise_ampl_y=gauss_noise_ampl_y,
    # gauss_noise_ampl_py=gauss_noise_ampl_py,
    # gauss_noise_ampl_zeta=0.0,
    # gauss_noise_ampl_pzeta=gauss_noise_ampl_delta,
    energy_increment           = -1 * tw.eneloss_turn,#M.U0,
    longitudinal_mode          = 'nonlinear', #'linear_fixed_rf', # needs to be commented for 4D tracking + uncomment betas/qs
    # momentum_compaction_factor = M.alpha, # needs to be commented for 4D tracking + uncomment betas/qs
    voltage_rf                 = [M.Vtot],#length], # needs to be commented for 4D tracking + uncomment betas/qs
    frequency_rf               = [M.freq], # needs to be commented for 4D tracking + uncomment betas/qs
    lag_rf                     = [180 - np.rad2deg(np.arcsin(tw.eneloss_turn/M.Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
)

env = line.env
env.elements['ring_map'] = ring_map
if ibs == 1:
    line_map = env.new_line(name='line_map', components=['ring_map', 'ibskick'])
else:
    line_map = env.new_line(name='line_map', components=['ring_map'])

line_map.particle_ref = line.particle_ref.copy()

line_map._needs_rng = True

ring_map_no_excit = ring_map.copy()
ring_map_no_excit.gauss_noise_matrix = 0
lring = xt.Line(elements=[ring_map_no_excit])
lring._needs_rng = True
lring.particle_ref = line.particle_ref.copy()

tw_check = lring.twiss()
lring.correct_trajectory(twiss_table=lring.twiss4d())

if wake == 1:
    n_slices_wakes = 200
    limit_z = 3 * sigma_z
    parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
    # load longitudinal wake
    filename_long = '_inputs/output_long_2phdt.txt'
    wake_df0 = xw.read_headtail_file(filename_long, ["time", "longitudinal"])
    # load transverse wake
    filename_trans = '_inputs/output_tr_2phdt.txt'
    wake_df1 = xw.read_headtail_file(filename_trans, ["time", "dipole_x"])
    del wake_df1['time']
    wake_df2 = xw.read_headtail_file(filename_trans, ["time", "dipole_y"])
    del wake_df2['time']
    # concatenate
    wake_df = pd.concat([wake_df0, wake_df1, wake_df2], axis=1)
    wf_xw = xw.WakeFromTable(wake_df,
        ["longitudinal", "dipole_x", "dipole_y"])
    wf_xw.configure_for_tracking(zeta_range=(-limit_z, limit_z),
                                num_slices=n_slices_wakes)
    line_map.append('wake_field', wf_xw)
# else:
#     line_map = xt.Line(elements=[ring_map],
#                     element_names=['arc'])
line_map.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)
# end pyheadtail part
print('emittance monitor')
emit_mon = xc.EmittanceMonitor.install(line=line_map, 
                                name="EmittanceMonitor", 
                                at=0, stop_at_turn=n_turns)

line_map.build_tracker()
print('creating particles')

particles = xp.generate_matched_gaussian_bunch(
    num_particles=n_macroparticles,
    nemitt_x=M.epsnx,
    nemitt_y=M.epsny,
    sigma_z=M.sigmaz,
    total_intensity_particles=bunch_intensity,
    line=lring,
    _context=xo.ContextCpu(),
)

particles_ctx = particles.copy(_context=ctx)

print('building tracker')
# particles_ctx = particles.copy(_context=ctx)
line_map.discard_tracker()
line_map.build_tracker(_context=ctx)
pbar = tqdm(range(n_chunk))
mean_x  = []
mean_y  = []
mean_z  = []
sigma_x = []
sigma_y = []
sigma_z = []
sigma_e = []

for i_chunk in pbar:
    monitor = xt.ParticlesMonitor(_context= ctx,
                        start_at_turn=i_chunk*chunk_size, 
                        stop_at_turn=(i_chunk+1)*chunk_size,
                        num_particles=n_macroparticles)
    line_map.track(particles_ctx, num_turns=chunk_size, turn_by_turn_monitor=monitor, with_progress=False)
    mean_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.x,axis=0)
    mean_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.y,axis=0)
    mean_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.zeta,axis=0)
    sigma_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.x,axis=0)
    sigma_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.y,axis=0)
    sigma_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.zeta,axis=0)
    sigma_e[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.delta,axis=0)
    
    output = {
        'epsx' : {
            'value' : emit_mon.gemitt_x.tolist(),
            'label' : r'$\epsilon_x$'
        },
        'epsy' : {
            'value': emit_mon.gemitt_y.tolist(),
            'label': r'$\epsilon_y$'
        },
        'meanx' : {
            'value': list(mean_x),
            'label' : r'$\bar{x}$'
        },
        'meany' : {
            'value': list(mean_y),
            'label' : r'$\bar{y}$'
        },
        'meanz' : {
            'value': list(mean_z),
            'label' : r'$\bar{z}$'
        },
        'sigmax' : {
            'value': list(sigma_x),
            'label' : r'$\sigma_x$'
        },
        'sigmay' : {
            'value': list(sigma_y),
            'label' : r'$\sigma_y$'
        },
        'sigmaz' : {
            'value': list(sigma_z),
            'label' : r'$\sigma_z$'
        },
        'sigmae' : {
            'value' : list(sigma_e),
            'label' : r'$\sigma_e$'
        },
        'inputs' : inputs_,
        'comment' : 'surrogate linesegmentmap with ibs'
    }
    dump_data(filename, output)

# To save EmittanceMonitor data:
dict_monitor = emit_mon.to_dict()
# Convert xobjects arrays to numpy arrays
for key in dict_monitor:
    if hasattr(dict_monitor[key], 'shape'):  # Check if it's an array-like object
        dict_monitor[key] = np.array(dict_monitor[key])

# Save to pickle file
with open('test.pickle', 'wb') as f:
    pickle.dump(dict_monitor, f)

# To load later:
# with open('test.pickle', 'rb') as f:
#     loaded_dict = pickle.load(f)
