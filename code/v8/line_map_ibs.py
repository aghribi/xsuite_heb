#=====
# linemap with IBS from optics at minimum dispersion
#=====
#import libraries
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


def dump_data(ibs, origin, tw, index, monitor, emit_mon, inputs_):
    # calculate outputs
    beta_x = tw.betx[index]
    beta_y = tw.bety[index]
    alpha_x = tw.alfx[index]
    alpha_y = tw.alfy[index]
    gamma_x = (1.0 + alpha_x**2) / beta_x
    gamma_y = (1.0 + alpha_y**2) / beta_y
    gamma = M.gamma
    beta_s = tw.bets0

    mean_x   = np.average(monitor.x,axis=0)
    mean_y   = np.average(monitor.y,axis=0)
    mean_z   = np.average(monitor.zeta,axis=0)
    sigma_x  = np.std(monitor.x,axis=0)
    sigma_y  = np.std(monitor.y,axis=0)
    sigma_z  = np.std(monitor.zeta,axis=0)
    sigma_e  = np.std(monitor.delta,axis=0)
    emit_x   = 0.5 * (gamma_x * monitor.x ** 2
                + 2 * alpha_x *
                monitor.x * monitor.px[0, :]
                + beta_x * monitor.px ** 2
            ).mean(axis=0)
    emit_y  = 0.5 * (    gamma_y * monitor.y ** 2
                + 2 * alpha_y *
                monitor.y * monitor.py[0, :]
                + beta_y * monitor.py ** 2
                ).mean(axis=0)
    emit_nx = 0.5 * (gamma_x * monitor.x ** 2
                + 2 * alpha_x *
                monitor.x * monitor.px[0, :]
                + beta_x * monitor.px ** 2
                ).mean(axis=0) * gamma
    emit_ny = 0.5 * (    gamma_y * monitor.y ** 2
                + 2 * alpha_y *
                monitor.y * monitor.py[0, :]
                + beta_y * monitor.py ** 2
                ).mean(axis=0) * gamma
    emit_s  = 0.5 * (monitor.zeta ** 2 /
                beta_s + beta_s * monitor.delta ** 2
                ).mean(axis=0)

    # dump data

    output = {
        'epsx2' : {
            'value' : emit_mon.gemitt_x.tolist(),
            'label' : r'$\epsilon_x$'
        },
        'epsy2' : {
            'value': emit_mon.gemitt_y.tolist(),
            'label': r'$\epsilon_y$'
        },
        'sigmaz2' : {
            'value': emit_mon.gemitt_zeta.tolist(),
            'label' : r'$\sigma_z$',
            'legend' : '',
        },
        'epsx' : {
            'value' : list(emit_x),
            'label' : r'$\epsilon_x$'
        },
        'epsy' : {
            'value': list(emit_y),
            'label': r'$\epsilon_y$'
        },
        'epsnx' : {
            'value' : list(emit_nx),
            'label' : r'$\epsilon_nx$'
        },
        'epsny' : {
            'value' : list(emit_ny),
            'label' : r'$\epsilon_ny$'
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
    output_file = 'test.json'
    # output_file = origin + '_ibs_' + str(int(ibs)) + '.json'#_' + str(datetime.datetime.now())[:-10].replace('-','').replace(':','_').replace(' ','')+'.json'
    with open(output_file, 'w') as json_file:
        json.dump(output, json_file)


class beam_param2:
    def __init__(self, mode, **kw):
        if mode == None:
            print('No mode entered -> default = z')
            mode = 'z'
        self.filename()
        self.read_param(mode)
        self.set_param()

    def filename(self):
        parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
        input_dir = ''#parent_dir + '/input_data/'
        self.filename = input_dir + 'Booster_parameter_table.json'
        
    def read_param(self, mode):
        inputs_tab = json.load(open(self.filename))
        # define variables
        self.C = inputs_tab['C']['value'] # circumference [m]
        self.Np = inputs_tab['Np'][mode] # number of particles per bunch
        self.Nb = inputs_tab['Nb'][mode] # number of bunches
        self.Etot = inputs_tab['E']['injection'] # energy at injection [eV]
        self.epsnx = inputs_tab['bunch']['epsnx']['value'] # normalised horizontal emittance [m]
        self.epsny = inputs_tab['bunch']['epsny']['value'] # normalised horizontal emittance [m]
        self.sigmaz = inputs_tab['bunch']['sigmaz']['value'] # bunch length at injection [m]
        self.sigmae = inputs_tab['bunch']['sigmae']['value'] # energy spread at injection
        self.Qx = inputs_tab['optics']['Qx'][mode] # horizontal tune
        self.Qy = inputs_tab['optics']['Qy'][mode] # vertical tune
        self.chix = inputs_tab['optics']['chix'][mode] # horizontal chromaticity
        self.chiy = inputs_tab['optics']['chiy'][mode] # horizontal chromaticity
        self.alpha = inputs_tab['optics']['alpha'][mode] # momentum compaction
        self.I2 = inputs_tab['optics']['I2'][mode] # 2nd synchrotron integral
        self.I3 = inputs_tab['optics']['I3'][mode] # 3rd synchrotron integral
        self.I5 = inputs_tab['optics']['I5'][mode] # 5th synchrotron integral
        self.I6 = 0 # 6th synchrotron integral
        self.dpt = inputs_tab['optics']['dpt'][mode] # maximum energy acceptance at injection
        self.damp_xy = inputs_tab['optics']['damp_xy'][mode] # transverse damping time at injection energy
        self.damp_s = inputs_tab['optics']['damp_s'][mode] # longitudinal damping time at injection energy
        self.coupling = inputs_tab['optics']['coupling'][mode] # horizontal vertical coupling
        self.Cq = 3.8319e-13
        self.Cgamma = 8.846e-05
        self.Erest = 510998.9499961642 # rest energy [eV]
        self.Egain = 0 # energy gain [eV]
        self.freq = inputs_tab['RF']['RF_freq'][mode] # RF frequency [Hz]
        self.Vtot = inputs_tab['RF']['Vtot'][mode] # total cavities voltage [eV]
        self.Qs = inputs_tab['RF']['Qs_inj'][mode] # synchronous tune at injection
        self.phi_s = inputs_tab['RF']['phis_inj'][mode] # synchronous phase at injection
        
    def set_param(self):
        self.lambdaRF = cons.c/self.freq # RF wavelength
        self.frev = cons.c/self.C # revolution frequency
        self.h = self.freq/self.frev # Schottky number
        self.U0 = self.Cgamma*(self.Etot*1e-9)**4/2/np.pi*self.I2*1e9 # Synchrotron energy loss per turn
        self.gamma = self.Etot / self.Erest
        self.sig_e_eq = np.sqrt(self.Cq*self.gamma**2*self.I3/(2*self.I2))#*(self.Etot*1e-9)**2)
        self.emit_eq = self.Cq * self.gamma**2 * self.I5 / self.I2 # geometrical equilibrium emittance
        self.epsnx_eq = self.emit_eq * self.gamma # normalized equilibrium emittance X
        self.epsny_eq = self.epsnx_eq * 2e-3 # normalized equilibrium emittance Y
        self.eta = 1/self.gamma**2-self.alpha # momentum compaction

# =======#
# inputs #
# ====== #
bunch_intensity = 4.5e10
n_macroparticles = 1000
n_turns = 6#60_000
# RF parameters (set manually)
vrf = 60.e6
frf = 800.032901502974e6
lag_rf = 180.
M = beam_param2(mode='z')
kernel = 'gpu'#'omp'#sys.argv[1]#'omp' # can be 'cpu', 'omp' or 'gpu'
ctxcpu = xo.ContextCpu()
if kernel=='omp':
    ctxomp = xo.ContextCpu(omp_num_threads="auto")
elif kernel=='gpu':
    ctxgpu = xo.ContextCupy()
ibs = 0#bool(int(sys.argv[2])) # 0 or 1
fodo_json = 'heb_ring_withcav.json'
origin = 'map'#sys.argv[3] #'map' # can be 'map' or 'lattice' for the final calculation
if origin == 'map':
    n_turns2 = 6
else:
    n_turns2 = n_turns

inputs_ = {
    'bunch_intensity' : bunch_intensity,
    'n_macroparticles' : n_macroparticles,
    'n_turns' : n_turns,
    'vrf' : vrf,
    'frf' : frf,
    'lag_rf' : lag_rf,
    'optics_file' : fodo_json,
    'ibs' : ibs,
    'line' : origin,
    'kernel' : kernel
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

line.build_tracker(_context=ctxcpu)
line.configure_radiation(model='mean')

# twiss
tw = line.twiss(method="6d", eneloss_and_damping=True)
df = tw.to_pandas()
index = df.dx.idxmin() # look for where dispersion is minimal

# insert ibs kick where dispersion is minimal
if ibs == True:
    ibs_kick = xf.IBSKineticKick(num_slices=50)
    line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=index, update_every=1)
    ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=50)

# generating matched gaussian bunch
particles = xp.generate_matched_gaussian_bunch(
    num_particles=n_macroparticles,
    nemitt_x=M.epsnx,
    nemitt_y=M.epsny,
    sigma_z=M.sigmaz,
    total_intensity_particles=bunch_intensity,
    line=line,
    _context=ctxcpu,
)    

if origin=='lattice':
    monitor = xt.ParticlesMonitor(_context=ctxcpu,
                            start_at_turn=0, stop_at_turn=n_turns,
                            num_particles=n_macroparticles)
    line.discard_tracker()
    emit_mon = xc.EmittanceMonitor.install(line=line, name="EmittanceMonitor", at=0, stop_at_turn=n_turns)
    line.append('monitor', monitor)
    line.build_tracker()

n_turns = 20
chunk_size = 10
n_chunk = int(np.ceil(n_turns2/chunk_size))
pbar = tqdm(range(n_chunk))
for i_chunk in pbar:
    line.track(particles_omp, num_turns=chunk_size, turn_by_turn_monitor=True, with_progress=False)

if kernel == 'omp':
    line.discard_tracker()
    line.build_tracker(_context=ctxomp)
    particles_omp = particles.copy(_context=ctxomp)
    print('tracking lattice')
    for i_chunk in pbar:
        line.track(particles_omp, num_turns=chunk_size, turn_by_turn_monitor=False, with_progress=False)
        # dump_data(ibs, origin, tw, index, monitor, emit_mon, inputs_)
elif kernel == 'gpu':
    line.discard_tracker()
    line.build_tracker(_context=ctxgpu)
    particles_gpu = particles.copy(_context=ctxgpu)
    for i_chunk in pbar:
        line.track(particles_gpu, num_turns=chunk_size, turn_by_turn_monitor=False, with_progress=False)
        # dump_data(ibs, origin, tw, index, monitor, emit_mon, inputs_)
else:
    for i_chunk in pbar:
        line.track(particles, num_turns=chunk_size, turn_by_turn_monitor=False, with_progress=False)
        # dump_data(ibs, origin, tw, index, monitor, emit_mon, inputs_)

print('finished tracking lattice')
# origin = 'map' # activate both

if origin=='map':
    print('moving on to tracking map')
    # delete monitors
    try:
        del monitor
    except:
        pass
    try:
        del emit_mon
    except:
        pass
    # update inputs
    inputs_ = {
        'bunch_intensity' : bunch_intensity,
        'n_macroparticles' : n_macroparticles,
        'n_turns' : n_turns,
        'vrf' : vrf,
        'frf' : frf,
        'lag_rf' : lag_rf,
        'optics_file' : fodo_json,
        'ibs' : ibs,
        'line' : origin,
        'kernel' : kernel
    }
    # damping rates
    damping_rate_emit_h = 2 * tw.damping_constants_turns[0]
    damping_rate_emit_zeta = 2 * tw.damping_constants_turns[2]

    # Compute gaussian noise amplitudes to model quantum excitation
    gauss_noise_ampl_px = np.sqrt(tw.eq_gemitt_x * damping_rate_emit_h / tw.betx[index])
    gauss_noise_ampl_x = tw.betx[index] * gauss_noise_ampl_px
    gauss_noise_ampl_py = 0.
    gauss_noise_ampl_y = 0.
    gauss_noise_ampl_delta = np.sqrt(2 * tw.eq_gemitt_x * damping_rate_emit_zeta / tw.bets0)

    # linear RF for now
    ring_map = xt.LineSegmentMap(
        length=tw.s[-1],
        qx=tw.qx,
        qy=tw.qy,
        dqx=tw.dqx,
        dqy=tw.dqy,
        momentum_compaction_factor=tw.momentum_compaction_factor,
        voltage_rf=vrf,
        frequency_rf=frf,
        lag_rf=lag_rf,
        betx=tw.betx[index],
        bety=tw.bety[index],
        alfx=tw.alfx[index],
        alfy=tw.alfy[index],
        damping_rate_x=tw.damping_constants_turns[1],#[0],
        damping_rate_px=tw.damping_constants_turns[1],#[0],
        damping_rate_y=tw.damping_constants_turns[1],
        damping_rate_py=tw.damping_constants_turns[1],
        # In longitudinal all damping goes on the momentum
        damping_rate_zeta=0.0,
        damping_rate_pzeta=tw.damping_constants_turns[2] * 2,
        gauss_noise_ampl_x=gauss_noise_ampl_x,
        gauss_noise_ampl_px=gauss_noise_ampl_px,
        gauss_noise_ampl_y=gauss_noise_ampl_y,
        gauss_noise_ampl_py=gauss_noise_ampl_py,
        gauss_noise_ampl_zeta=0.0,
        gauss_noise_ampl_pzeta=gauss_noise_ampl_delta,
    )

    env = line.env
    env.elements['ring_map'] = ring_map

    if ibs==True:
        line_map = env.new_line(name='line_map', components=['ibskick', 'ring_map'])
    else:
        line_map = env.new_line(name='line_map', components=['ring_map'])
    line_map.particle_ref = line.particle_ref.copy()

    line_map._needs_rng = True

    monitor2 = xt.ParticlesMonitor(_context=ctxcpu,
                                start_at_turn=0, stop_at_turn=n_turns,
                                num_particles=n_macroparticles)
    line_map.append('monitor2', monitor2)
    emit_mon2 = xc.EmittanceMonitor.install(line=line_map, 
                                    name="EmittanceMonitor2", 
                                    at=0, stop_at_turn=n_turns)
    line_map.build_tracker()

    ring_map_no_excit = ring_map.copy()
    ring_map_no_excit.gauss_noise_matrix = 0
    lring = xt.Line(elements=[ring_map_no_excit])
    lring._needs_rng = True
    lring.particle_ref = line.particle_ref.copy()

    tw_check = lring.twiss()
    lring.correct_trajectory(twiss_table=lring.twiss4d())

    particles = xp.generate_matched_gaussian_bunch(
        num_particles=n_macroparticles,
        nemitt_x=M.epsnx,
        nemitt_y=M.epsny,
        sigma_z=M.sigmaz,
        total_intensity_particles=bunch_intensity,
        line=lring,
        _context=ctxcpu,
    )    
    chunk_size = 10
    n_chunk = int(np.ceil(n_turns/chunk_size))
    pbar = tqdm(range(n_chunk))
    
    if kernel=='omp':
        line_map.discard_tracker()
        line_map.build_tracker(_context=ctxomp)
        particles_omp = particles.copy(_context=ctxomp)
        for i_chunk in pbar:
            line_map.track(particles_omp,num_turns=chunk_size, turn_by_turn_monitor=False, with_progress=False)
            dump_data(ibs, origin, tw, index, monitor2, emit_mon2, inputs_)
    elif kernel=='gpu':
        line_map.discard_tracker()
        line_map.build_tracker(_context=ctxgpu)
        particles_gpu = particles.copy(_context=ctxgpu)
        for i_chunk in pbar:
            line_map.track(particles_gpu,num_turns=chunk_size, turn_by_turn_monitor=False, with_progress=False)
            dump_data(ibs, origin, tw, index, monitor2, emit_mon2, inputs_)
    else:
        for i_chunk in pbar:
            line_map.track(particles,num_turns=chunk_size, turn_by_turn_monitor=False, with_progress=False)
            dump_data(ibs, origin, tw, index, monitor2, emit_mon2, inputs_)