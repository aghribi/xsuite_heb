#=====
#import libraries
from _classes.utilities import dump_data, beam_param2, make_unique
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
import warnings
import sys
import datetime
import h5py
import xtrack as xt
import xpart as xp
import xfields as xf
import xobjects as xo
import xcoll as xc
if not sys.warnoptions:
    warnings.simplefilter("ignore")
xp.enable_pyheadtail_interface()
from PyHEADTAIL.particles.generators import generate_Gaussian6DTwiss
from PyHEADTAIL.particles.slicing import UniformBinSlicer
from PyHEADTAIL.impedances.wakes import WakeTable, WakeField
from PyHEADTAIL.feedback.transverse_damper import TransverseDamper
from PyHEADTAIL.trackers.transverse_tracking import TransverseSegmentMap
from PyHEADTAIL.trackers.longitudinal_tracking import LinearMap
from PyHEADTAIL.trackers.detuners import ChromaticitySegment, AmplitudeDetuningSegment

# input parameters
n_turns = 10000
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
filename = '_outputs/test4.json'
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
    damping_rate_zeta=tw.damping_constants_turns[2] * 2,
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
# line_map = env.new_line(name='line_map', components=['ring_map', 'ibskick'])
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

# particles = xp.generate_matched_gaussian_bunch(
#     num_particles=n_macroparticles,
#     nemitt_x=M.epsnx,
#     nemitt_y=M.epsny,
#     sigma_z=M.sigmaz,
#     total_intensity_particles=bunch_intensity,
#     line=lring,
#     _context=xo.ContextCpu(),
# )    

# =========
# Pyheadtail part
# =========
# pyheadtail part

# Parameters

# nTurn = 60000  # int(1E4)
# bunch_intensity = 2.5e10
# n_macroparticles = int(1e4)

#

# e_mass = cons.value("electron mass energy equivalent in MeV") * 1e6
# energy = M.Etot * 1e-6  # [GeV]
# gamma = energy * 1e9 / e_mass
# betar = np.sqrt(1 - 1 / gamma ** 2)
# beta_x = betax
# beta_y = betay
# alpha_x = alphax # horizontal alpha function
# alpha_y = alphay # horizontal beta function
# betagamma = np.sqrt(gamma ** 2 - 1)
# gamma_x = (1.0 + alpha_x**2) / beta_x
# gamma_y = (1.0 + alpha_y**2) / beta_y
# Qx = M.Qx
# Qy = M.Qy

# chroma = np.average(tw.dqx)#M.chix # horizontal chromaticity
# sigma_z = M.sigmaz
# momentumCompaction = M.alpha
# eta = momentumCompaction - 1.0 / gamma ** 2
# voltage = M.Vtot
# p0 = cons.m_e * betar * gamma * cons.c
# Q_s = M.Qs
# circumference = M.C
# averageRadius = circumference / (2 * np.pi)
# sigma_delta = Q_s * sigma_z / (averageRadius * eta)
# beta_s = sigma_z / sigma_delta
# emit_s = 4 * np.pi * sigma_z * sigma_delta * p0 / cons.e  # eVs for PyHEADTAIL

# particles = generate_Gaussian6DTwiss(
#     macroparticlenumber=n_macroparticles,
#     intensity=bunch_intensity,
#     charge=cons.e,
#     mass=cons.m_e,
#     circumference=M.C,
#     gamma=gamma,
#     alpha_x=alpha_x,
#     alpha_y=alpha_y,
#     beta_x=beta_x,
#     beta_y=beta_y,
#     beta_z=beta_s,
#     epsn_x=M.epsnx,
#     epsn_y=M.epsny,
#     epsn_z=emit_s,
# )

wake = False
if wake == True:
    # wake parameters
    print('wakefield part')
    n_slices_wakes = 200
    limit_z = 3 * sigma_z
    parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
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
    line_map = xt.Line(elements=[ring_map, wake_field],
                        element_names=['arc', 'wake_field'])

line_map.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)

# end pyheadtail part
print('emittance monitor')
emit_mon = xc.EmittanceMonitor.install(line=line_map, 
                                name="EmittanceMonitor", 
                                at=0, stop_at_turn=n_turns)

line_map.build_tracker(_context=ctx)
print('creating particles')
# num_particles = n_macroparticles
# x_norm = np.random.normal(size=num_particles)
# px_norm = np.random.normal(size=num_particles)
# y_norm = np.random.normal(size=num_particles)
# py_norm = np.random.normal(size=num_particles)
# zeta = M.sigmaz * np.random.normal(size=num_particles)
# delta = M.sigmae * np.random.normal(size=num_particles)
# particles = lring.build_particles(_context=ctx, _buffer=None, _offset=None,
#     particle_ref=line_map.particle_ref,
#     zeta=zeta, delta=delta,
#     x_norm=x_norm, px_norm=px_norm,
#     y_norm=y_norm, py_norm=py_norm,
#     nemitt_x=M.epsnx, nemitt_y=M.epsny,
#     weight=bunch_intensity/num_particles)

mean_x_init = 0
mean_y_init = 0
physemit_x                  = M.epsnx / M.gamma # geometric emittance
physemit_y                  = M.epsny / M.gamma # geometric emittance
equ_delta                   = M.sig_e_eq # equilibrium energy dispersion

particles = xp.Particles(_context  = ctx,
                     q0        = -1,
                     mass0     = xp.ELECTRON_MASS_EV,
                     x         = np.sqrt(physemit_x * betax) * (np.random.randn(n_macroparticles) + mean_x_init), #np.sqrt(eq_emit_x / betagamma) * (np.random.randn(n_macroparticles) + mean_x_init), #
                     px        = np.sqrt(physemit_x / betax) * np.random.randn(n_macroparticles), #np.sqrt(eq_emit_x / betagamma) * np.random.randn(n_macroparticles),#
                     y         = np.sqrt(physemit_y * betay) * (np.random.randn(n_macroparticles) + mean_y_init), # np.sqrt(eq_emit_y / betagamma) * (np.random.randn(n_macroparticles) + mean_y_init), #
                     py        = np.sqrt(physemit_y / betay) * np.random.randn(n_macroparticles), # np.sqrt(eq_emit_y / betagamma) * np.random.randn(n_macroparticles), #
                     zeta      = sigma_z * np.random.randn(n_macroparticles), #eq_sigmaz * np.random.randn(n_macroparticles), #
                     delta     = equ_delta * np.random.randn(n_macroparticles),
                     weight    = bunch_intensity / n_macroparticles,
                     )

particles.circumference = M.C
print('building tracker')
# particles_ctx = particles.copy(_context=ctx)
# line_map.build_tracker(_context=ctx)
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
    line_map.track(particles, num_turns=chunk_size, turn_by_turn_monitor=monitor, with_progress=False)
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
