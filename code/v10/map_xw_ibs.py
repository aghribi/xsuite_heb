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
import xwakes as xw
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
import sys

# input parameters
n_turns = 60000
chunk_size = 10
n_chunk = int(np.ceil(n_turns/chunk_size))
bunch_intensity = 2.5e10#float(sys.argv[1]) * 1e10#
n_macroparticles = int(1e6)
vrf = 60.e6
frf = 800.032901502974e6
lag_rf = 180.
n_slices_wakes = 400

ctx = xo.ContextCpu(omp_num_threads="auto")
# ctx = xo.ContextCpu()
# ctx = xo.ContextCupy()
M = beam_param2(mode='z')
sigma_z=M.sigmaz
fodo_json = '_inputs/heb_ring_withcav.json'
ibs = int(sys.argv[1])
wake = int(sys.argv[2])
detuning = 0
dispersion = 0
origin = 'map'
kernel = 'omp'
# filename = '_outputs/test.json'
# filename = '_outputs/' + origin + '_xw' + str(wake) + '_det' + str(detuning) + '_disp' + str(dispersion) + '_np' + sys.argv[1] + '.json'#str(datetime.datetime.now())[:-10].replace('-','').replace(':','_').replace(' ','')+'.json'
filename = '_outputs/map_wake'+str(wake)+'_ibs'+str(ibs)+'_4.json'
print('data saved in ' + filename)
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
    'comment': 'no wake, no gaussian noise, no dispersion, no detuning, number of slices = 400'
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
betax_0 = M.C / (2*np.pi*M.Qx)#tw.qx) # betax from the tune
betay_0 = M.C / (2*np.pi*M.Qy)#tw.qy) # betax from the tune
# the 10 closest values to the betax_0
df['distance'] = abs(df.betx - betax_0)
closest = df.nsmallest(10, 'distance')
closest = closest.drop('distance', axis=1)
index = closest.dx.idxmin()
betax = closest.betx[index]
# print('betax=', betax)
betay = closest.bety[index]
# betay = betay_0
# print('betay=', betay)
alphax = closest.alfx[index]
print('alphax=', alphax)
alphay = closest.alfy[index]
print('alphay=', alphay)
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
gauss_noise_ampl_px = 2 * np.sqrt(tw.eq_gemitt_x * damping_rate_emit_h / tw.betx[index])
gauss_noise_ampl_x = 0#tw.betx[index] * gauss_noise_ampl_px
gauss_noise_ampl_py = 2 * np.sqrt(tw.eq_gemitt_y * damping_rate_emit_h / tw.bety[index])#0.
gauss_noise_ampl_y = 0.
gauss_noise_ampl_delta = 2 * np.sqrt(tw.eq_gemitt_zeta * damping_rate_emit_zeta / tw.bets0)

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
    momentum_compaction_factor=M.alpha,#tw.momentum_compaction_factor,
    betx=betax,#tw.betx[index],
    bety=betay,#tw.bety[index],
    alfx=0,#alphax,#tw.alfx[index],
    alfy=0,#alphay,#tw.alfy[index],
    dx = 0,#[dx,0],
    dy = 0,#[dy,0],
    det_xx=0,#det_xx,
    det_xy=0,#det_xy,
    det_yy=0,#det_xx,
    det_yx=0,#det_xy,    
    damping_rate_x=  2 * tw.damping_constants_turns[0],
    # damping_rate_px= 2 * tw.damping_constants_turns[0],
    damping_rate_y=  2 * tw.damping_constants_turns[0],
    # damping_rate_py= tw.damping_constants_turns[1],
    # In longitudinal all damping goes on the momentum
    # damping_rate_zeta= 2 * tw.damping_constants_turns[2],
    damping_rate_pzeta= 2 * tw.damping_constants_turns[2], # to check
    # gauss_noise_ampl_x=gauss_noise_ampl_x,
    gauss_noise_ampl_px=gauss_noise_ampl_px,
    # gauss_noise_ampl_y=gauss_noise_ampl_y,
    gauss_noise_ampl_py=gauss_noise_ampl_py,
    # gauss_noise_ampl_zeta=0.0,
    gauss_noise_ampl_pzeta=gauss_noise_ampl_delta,
    energy_increment           = -1 * tw.eneloss_turn,#M.U0,
    longitudinal_mode          = 'nonlinear', # needs to be commented for 4D tracking + uncomment betas/qs
    voltage_rf                 = [M.Vtot],#length], # needs to be commented for 4D tracking + uncomment betas/qs
    frequency_rf               = [M.freq], # needs to be commented for 4D tracking + uncomment betas/qs
    lag_rf                     = [180 - np.rad2deg(np.arcsin(tw.eneloss_turn/M.Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
)

print('energy loss U0 = ', M.U0)
print('energy loss twiss = ', tw.eneloss_turn)
print('damping constants x = ', tw.damping_constants_turns[0])
print('damping constants y = ', tw.damping_constants_turns[1])
print('gamma = ', M.gamma)
print('momentum compaction factor from twiss = ', tw.momentum_compaction_factor)
print('momentum compaction factor from M = ', M.alpha)
env = line.env
env.elements['ring_map'] = ring_map
if ibs==1:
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
line_map.configure_radiation(model='quantum')

# particles_ctx = particles.copy(_context=ctx)

mean_x_init = 0
mean_y_init = 0
physemit_x                  = M.epsnx / M.gamma # geometric emittance
physemit_y                  = M.epsny / M.gamma # geometric emittance
equ_delta                   = M.sig_e_eq # equilibrium energy dispersion
num_particles = n_macroparticles

# num_particles = n_macroparticles
# freeze the seed ou random state
# np.random.seed(0)
rng = np.random.RandomState(42)
x_norm = rng.randn(num_particles)
px_norm = rng.randn(num_particles)
y_norm = rng.randn(num_particles)
py_norm = rng.randn(num_particles)
zeta = M.sigmaz * (rng.randn(num_particles))
delta = M.sigmae * (rng.randn(num_particles))
eq_sigmaz = 6.54e-3

# particles = xp.Particles(
#     _context  = ctx,
#     p0c       = M.Etot,
#     q0        = -1,
#     mass0     = xp.ELECTRON_MASS_EV,
#     x         = np.sqrt(physemit_x * betax) *  (rng.randn(num_particles) + mean_x_init), #np.sqrt(eq_emit_x / betagamma) * (np.random.randn(n_macroparticles) + mean_x_init), #
#     px        = np.sqrt(physemit_x / betax) * rng.randn(num_particles), #np.sqrt(eq_emit_x / betagamma) * np.random.randn(n_macroparticles),#
#     y         = np.sqrt(physemit_y * betay) *  (rng.randn(num_particles) + mean_y_init), # np.sqrt(eq_emit_y / betagamma) * (np.random.randn(n_macroparticles) + mean_y_init), #
#     py        = np.sqrt(physemit_y / betay) * rng.randn(num_particles), # np.sqrt(eq_emit_y / betagamma) * np.random.randn(n_macroparticles), #
#     zeta      = eq_sigmaz * rng.randn(n_macroparticles), #
#     delta     = equ_delta * rng.randn(num_particles),
#     weight    = bunch_intensity / n_macroparticles,
#     )

# particles = lring.build_particles(_context=ctx, _buffer=None, _offset=None,
#                       particle_ref=line_map.particle_ref,
#                       zeta=zeta, delta=delta,
#                       x_norm=x_norm, px_norm=px_norm,
#                       y_norm=y_norm, py_norm=py_norm,
#                       nemitt_x=M.epsnx, nemitt_y=M.epsny,
#                       weight=bunch_intensity/num_particles)

particles = xp.generate_matched_gaussian_bunch(
    num_particles=n_macroparticles,
    nemitt_x=M.epsnx,
    nemitt_y=M.epsny,
    sigma_z=M.sigmaz,
    total_intensity_particles=bunch_intensity,
    line=lring,
    _context=ctx
)

# mode = set par défaut sauf si norm alors shift - à vérifier

particles.circumference = M.C
initial_cut_tail_z = np.min(particles.zeta) - 0.5*(np.max(particles.zeta)-np.min(particles.zeta))
initial_cut_head_z = np.max(particles.zeta) + 0.5*(np.max(particles.zeta)-np.min(particles.zeta))

if wake == 1:
    # n_slices_wakes = 200
    # limit_z = 3 * sigma_z
    parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
    input_dir = parent_dir + '/input_data'
    wakefile = input_dir + '/heb_wake_round_cu_30.0mm.csv'
    T = ascii.read(wakefile)
    temp_file = make_unique('temp.txt')
    np.savetxt(temp_file, np.transpose(np.array(T)))
    wake_df = xw.read_headtail_file(
        temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"])
    wf_xw = xw.WakeFromTable(wake_df,
        ["longitudinal", "dipole_x", "dipole_y"])
    wf_xw.configure_for_tracking(zeta_range=(initial_cut_tail_z, initial_cut_head_z),
                                num_slices=n_slices_wakes)
    os.remove(temp_file)
    # line_map = xt.Line(elements=[ring_map, wf_xw],
    #                 element_names=['arc', 'wake_field'])
    line_map.append('wake_field', wf_xw)

if wake==2:
    #============#
    # wake in one kick = with pyheadtail
    #============#
    scale_wake = 1
    r_ref = 30e-3 # reference beam pipe radius [m]
    r_pipe = 30e-3 # actual beam pipe radius [m]
    n_segments = 1
    # n_slices_wakes = 200
    # initial_cut_tail_z = np.min(particles.zeta) - 0.5*(np.max(particles.zeta)-np.min(particles.zeta))
    # initial_cut_head_z = np.max(particles.zeta) + 0.5*(np.max(particles.zeta)-np.min(particles.zeta))
    slicer_for_wakefields = UniformBinSlicer(n_slices_wakes, z_cuts=(initial_cut_tail_z, initial_cut_head_z))
    parent_dir = os.getcwd()
    input_dir = parent_dir + '/_inputs'
    # wakefile = input_dir + '/heb_wake_round_cu_30.0mm.csv'
    # longitudinal wake
    list_of_Lwake_sources = []
    L_wake_file = input_dir + '/output_long_2phdt.txt'
    L_wakefile_columns = ['time', 'longitudinal']
    L_wake = np.loadtxt(L_wake_file, dtype=float)
    temp_file1 = make_unique('temp.txt')
    np.savetxt(temp_file1, np.transpose([L_wake[:,0],L_wake[:,1]]))
    L_wake_table = WakeTable(temp_file1, L_wakefile_columns)
    os.remove(temp_file1)
    list_of_Lwake_sources.append(L_wake_table)
    # transverse horizontal wake
    list_of_Twake_sources = []
    T_wake_x_file = input_dir + '/output_tr_2phdt.txt'
    T_wake_x = np.loadtxt(T_wake_x_file, dtype=float)
    T_wakefile_columns_x = ['time', 'dipole_x']
    temp_file2 = make_unique('temp.txt')
    np.savetxt(temp_file2, np.transpose([T_wake_x[:,0],T_wake_x[:,1]*scale_wake*(r_ref/r_pipe)**3/n_segments]))
    T_wake_table_x = WakeTable(temp_file2, T_wakefile_columns_x)
    os.remove(temp_file2)
    list_of_Twake_sources.append(T_wake_table_x)
    # transverse vertical wake
    T_wake_y_file = input_dir + '/output_tr_2phdt.txt'
    T_wake_y = np.loadtxt(T_wake_y_file, dtype=float)
    T_wakefile_columns_y = ['time', 'dipole_y']
    temp_file2 = make_unique('temp.txt')
    np.savetxt(temp_file2, np.transpose([T_wake_y[:,0],T_wake_y[:,1]*scale_wake*(r_ref/r_pipe)**3/n_segments]))
    T_wake_table_y = WakeTable(temp_file2, T_wakefile_columns_y)
    os.remove(temp_file2)
    list_of_Twake_sources.append(T_wake_table_y)
    # TOTAL WAKE
    Lwake_fields = WakeField(slicer_for_wakefields, *list_of_Lwake_sources)
    Twake_fields = WakeField(slicer_for_wakefields, *list_of_Twake_sources)
    #
    # T = ascii.read(wakefile)
    # temp_file = make_unique('temp.txt')
    # np.savetxt(temp_file, np.transpose(np.array(T)))
    # waketable = WakeTable(
    #     temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"]
    # )
    # os.remove(temp_file)
    # wake_field = WakeField(slicer_for_wakefields, waketable)
    line_map.discard_tracker()
    # line.insert_element(element=wake_field, name='wake_field', index=-1)
    # line_map.append('wake_field', wake_field)
    line_map.append('lwake_field', Lwake_fields)
    line_map.append('twake_field', Twake_fields)
    # line.build_tracker(_context=context)


if wake==3:
    #============#
    # wake in one kick = with pyheadtail
    #============#
    scale_wake = 1
    r_ref = 30e-3 # reference beam pipe radius [m]
    r_pipe = 30e-3 # actual beam pipe radius [m]
    n_segments = 1
    # n_slices_wakes = 200
    # initial_cut_tail_z = np.min(particles.zeta) - 0.5*(np.max(particles.zeta)-np.min(particles.zeta))
    # initial_cut_head_z = np.max(particles.zeta) + 0.5*(np.max(particles.zeta)-np.min(particles.zeta))
    slicer_for_wakefields = UniformBinSlicer(n_slices_wakes, z_cuts=(initial_cut_tail_z, initial_cut_head_z))
    parent_dir = os.getcwd()
    input_dir = parent_dir + '/_inputs'
    wakefile = input_dir + '/heb_wake_round_cu_30.0mm.csv'
    T = ascii.read(wakefile)
    # T['longitudinal'] = -T['longitudinal'] # different conventions for the energy loss
    temp_file = make_unique('temp.txt')
    np.savetxt(temp_file, np.transpose(np.array(T)))
    waketable = WakeTable(
        temp_file, ["time", "longitudinal", "dipole_x", "dipole_y"]
    )
    os.remove(temp_file)
    wake_field = WakeField(slicer_for_wakefields, waketable)
    line_map.discard_tracker()
    # line.insert_element(element=wake_field, name='wake_field', index=-1)
    line_map.append('wake_field', wake_field)
    # line.build_tracker(_context=context)

print('building tracker')
# particles_ctx = particles.copy(_context=ctx)
line_map.discard_tracker()
line_map.build_tracker(_context=ctx)
pbar = tqdm(range(n_chunk))
mean_x  = []
mean_y  = []
mean_z  = []
mean_e = []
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
    mean_e[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.delta,axis=0)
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
        'meane' : {
            'value': list(mean_e),
            'label' : r'$\bar{e}$'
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
