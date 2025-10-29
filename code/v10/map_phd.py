# improt libraries

import pathlib
import matplotlib.pyplot as plt
import json
import xobjects as xo
import xwakes as xw
from xobjects.test_helpers import for_all_test_contexts
import os

import time
import numpy as np
from scipy import constants
from tqdm import tqdm
electronMass = constants.value("electron mass energy equivalent in MeV") * 1e6
from scipy.stats import linregress
from scipy.signal import hilbert
from astropy.io import ascii
import xtrack as xt
import xpart as xp
import xfields as xf
xp.enable_pyheadtail_interface()
from _classes.utilities import dump_data, beam_param2, make_unique
from PyHEADTAIL.particles.generators import generate_Gaussian6DTwiss
from PyHEADTAIL.particles.slicing import UniformBinSlicer
from PyHEADTAIL.impedances.wakes import WakeTable, WakeField
from PyHEADTAIL.feedback.transverse_damper import TransverseDamper
from PyHEADTAIL.trackers.transverse_tracking import TransverseSegmentMap
from PyHEADTAIL.trackers.longitudinal_tracking import LinearMap
from PyHEADTAIL.trackers.detuners import ChromaticitySegment, AmplitudeDetuningSegment

# input parameters
n_turns = 60000
chunk_size = 10
bunch_intensity = 2.5e10
n_macroparticles = 100
vrf = 60.e6
frf = 800.032901502974e6
lag_rf = 180.
n_chunk = int(np.ceil(n_turns/chunk_size))
# ctx = xo.ContextCpu(omp_num_threads="auto")
ctx = xo.ContextCpu()
# ctx = xo.ContextCupy()
M = beam_param2(mode='z')
sigma_z=M.sigmaz
fodo_json = '_inputs/heb_ring_withcav.json'
ibs = 0
wake = 0
origin = 'map'
kernel = 'gpu'
filename = '_outputs/test.json'
# filename = '_outputs/' + origin + '_w_' + str(wake) + '_bis45.json'#str(datetime.datetime.now())[:-10].replace('-','').replace(':','_').replace(' ','')+'.json'

inputs_ = {
    'bunch_intensity' : bunch_intensity,
    'n_macroparticles' : n_macroparticles,
    'optics_file' : fodo_json,
    'ibs' : ibs,
    'wake' : 0,
    'origin' : origin,
    'kernel': kernel,
    'comment': 'betax from tune and then index extracted from it for the rest of the ring parameters, now with non linear rf and gaussian noise, now [dx,0] at ibs kick location'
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
# the 10 closest values to the betax_0
df['distance'] = abs(df.betx - betax_0)
closest = df.nsmallest(10, 'distance')
closest = closest.drop('distance', axis=1)
index = closest.dx.idxmin()
betax = closest.betx[index]
betay = closest.bety[index]
alphax = closest.alfx[index]
alphay = closest.alfy[index]
dx = closest.dx[index]
dy = closest.dy[index]

line_ref = line.copy()

# ibs_kick = xf.IBSKineticKick(num_slices=50)
# line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=index, update_every=1)
# ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=50)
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
arc = xt.LineSegmentMap(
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
    dx = [dx,0],
    dy = [dy,0],
    det_xx=det_xx,
    det_xy=det_xy,
    det_yy=det_xx,
    det_yx=det_xy,    
    damping_rate_x=tw.damping_constants_turns[0],
    damping_rate_px=tw.damping_constants_turns[0],
    damping_rate_y=tw.damping_constants_turns[1],
    damping_rate_py=tw.damping_constants_turns[1],
    # In longitudinal all damping goes on the momentum
    damping_rate_zeta=0.0,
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

# pyheadtail part

# Parameters

nTurn = 60000  # int(1E4)
bunch_intensity = 2.5e10
n_macroparticles = int(1e4)
e_mass = constants.value("electron mass energy equivalent in MeV") * 1e6
energy = M.Etot * 1e-6  # [GeV]
gamma = energy * 1e9 / e_mass
betar = np.sqrt(1 - 1 / gamma ** 2)
beta_x = np.mean(tw.betx)
beta_y = np.mean(tw.bety)
alpha_x = np.average(tw.alfx) # horizontal alpha function
alpha_y = np.average(tw.alfy) # horizontal beta function
betagamma = np.sqrt(gamma ** 2 - 1)
gamma_x = (1.0 + alpha_x**2) / beta_x
gamma_y = (1.0 + alpha_y**2) / beta_y
Qx = M.Qx
Qy = M.Qy

chroma = tw.dqx#M.chix # horizontal chromaticity
sigma_z = M.sigmaz
momentumCompaction = M.alpha
eta = momentumCompaction - 1.0 / gamma ** 2
voltage = M.Vtot
p0 = constants.m_e * betar * gamma * constants.c
Q_s = M.Qs
circumference = M.C
averageRadius = circumference / (2 * np.pi)
sigma_delta = Q_s * sigma_z / (averageRadius * eta)
beta_s = sigma_z / sigma_delta
emit_s = 4 * np.pi * sigma_z * sigma_delta * p0 / constants.e  # eVs for PyHEADTAIL

# wake parameters
n_slices_wakes = 200
limit_z = 3 * sigma_z
parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
# input_dir = parent_dir + '/input_data'
# wakefile = input_dir + '/heb_wake_round_cu_30.0mm.csv'
input_dir = parent_dir + '/input_data'
wakefile = input_dir + '/heb_wake_round_cu_30.0mm.csv'
T = ascii.read(wakefile)
slicer_for_wakefields = UniformBinSlicer(n_slices_wakes, z_cuts=(-limit_z, limit_z))
temp_file = make_unique('temp.txt')
np.savetxt(temp_file, np.transpose(np.array(T)))
waketable = WakeTable(
    temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"]
)
wake_field = WakeField(slicer_for_wakefields, waketable)
wake_field.needs_cpu = True
wake_field.needs_hidden_lost_particles = True

# pyheadtail part


particles = generate_Gaussian6DTwiss(
    macroparticlenumber=n_macroparticles,
    intensity=bunch_intensity,
    charge=constants.e,
    mass=constants.m_e,
    circumference=M.C,
    gamma=gamma,
    alpha_x=alpha_x,
    alpha_y=alpha_y,
    beta_x=beta_x,
    beta_y=beta_y,
    beta_z=beta_s,
    epsn_x=M.epsnx,
    epsn_y=M.epsny,
    epsn_z=emit_s,
)

line = xt.Line(elements=[arc, wake_field],
                    element_names=['arc', 'wake_field'])

line.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=gamma)
context = xo.ContextCpu()
line.build_tracker(_context=context)

# works #
num_particles = n_macroparticles
x_norm = np.random.normal(size=num_particles)
px_norm = np.random.normal(size=num_particles)
y_norm = np.random.normal(size=num_particles)
py_norm = np.random.normal(size=num_particles)
zeta = M.sigmaz * np.random.normal(size=num_particles)
delta = M.sigmae * np.random.normal(size=num_particles)
particles2 = line.build_particles(_context=context, _buffer=None, _offset=None,
                      particle_ref=line.particle_ref,
                      zeta=zeta, delta=delta,
                      x_norm=x_norm, px_norm=px_norm,
                      y_norm=y_norm, py_norm=py_norm,
                      nemitt_x=M.epsnx, nemitt_y=M.epsny,
                      weight=bunch_intensity/num_particles)

particles2.circumference = M.C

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
    # pbar.set_description(f'Tracking turn {particles.at_turn[0]}/{n_turns}')
    monitor = xt.ParticlesMonitor(_context=context,
                            start_at_turn=i_chunk*chunk_size, stop_at_turn=(i_chunk+1)*chunk_size,
                            num_particles=n_macroparticles)
    line.track(particles2,num_turns=chunk_size, turn_by_turn_monitor=monitor, with_progress=False)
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
    'epsnx' : {
        'value' : emit_nx,
        'label' : r'$\epsilon_x$'
    },
    'epsny' : {
        'value': emit_ny,
        'label': r'$\epsilon_y$'
    },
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
}

# import datetime
# # output_file = '20240920_1650.json'
# output_file = str(datetime.datetime.now())[:-10].replace('-','').replace(':','_').replace(' ','')+'.json'
# output_file = 'matched_det1_w3_ibs0_20250205.json'
# with open(output_file, 'w') as json_file:
#     json.dump(output, json_file)