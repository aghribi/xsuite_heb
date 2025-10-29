# 4.46it/s for 1000 particles on HPC 32 CPUs
# 1.43it/s for 10000 particles on HPC 32 CPUs
# 2.56it/s for 1000 particles on GPU V100 80Gb
# 2.14it/s for 10000 particles on GPU V100 80Gb | for 100000 out of memory
# srun -p htc_interactive -t 0-08:00 --mem 100G --ntasks 1 --cpus-per-task 32 --pty bash -i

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


def dump_data(ibs, origin, tw, index, monitor, emit_mon, inputs_, filename):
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
    # output_file = 'test.json'
    with open(filename, 'w') as json_file:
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
        input_dir = '_inputs/'#parent_dir + '/input_data/'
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

n_turns = 60000
chunk_size = 10
bunch_intensity = 4.5e10
n_macroparticles = 10000
vrf = 60.e6
frf = 800.032901502974e6
lag_rf = 180.
n_chunk = int(np.ceil(n_turns/chunk_size))
# ctx = xo.ContextCpu(omp_num_threads="auto")
ctx = xo.ContextCupy()
M = beam_param2(mode='z')
fodo_json = '_inputs/heb_ring_withcav.json'
ibs = 1
origin = 'map'
kernel = 'gpu'
filename = '_outputs/' + origin + '_ibs_' + str(int(ibs)) + '_bis45.json'#str(datetime.datetime.now())[:-10].replace('-','').replace(':','_').replace(' ','')+'.json'

inputs_ = {
    'bunch_intensity' : bunch_intensity,
    'n_macroparticles' : n_macroparticles,
    'optics_file' : fodo_json,
    'ibs' : ibs,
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
    gauss_noise_ampl_x=gauss_noise_ampl_x,
    gauss_noise_ampl_px=gauss_noise_ampl_px,
    gauss_noise_ampl_y=gauss_noise_ampl_y,
    gauss_noise_ampl_py=gauss_noise_ampl_py,
    gauss_noise_ampl_zeta=0.0,
    gauss_noise_ampl_pzeta=gauss_noise_ampl_delta,
    energy_increment           = -1 * tw.eneloss_turn,#M.U0,
    longitudinal_mode          = 'nonlinear', #'linear_fixed_rf', # needs to be commented for 4D tracking + uncomment betas/qs
    # momentum_compaction_factor = M.alpha, # needs to be commented for 4D tracking + uncomment betas/qs
    voltage_rf                 = [M.Vtot],#length], # needs to be commented for 4D tracking + uncomment betas/qs
    frequency_rf               = [M.freq], # needs to be commented for 4D tracking + uncomment betas/qs
    lag_rf                     = [180 - np.rad2deg(np.arcsin(tw.eneloss_turn/M.Vtot))], # needs to be commented for 4D tracking + uncomment betas/qs
)

env = line.env
env.elements['ring_map'] = ring_map
line_map = env.new_line(name='line_map', components=['ring_map', 'ibskick'])
# line_map = env.new_line(name='line_map', components=['ring_map'])

line_map.particle_ref = line.particle_ref.copy()


line_map._needs_rng = True

# monitor = xt.ParticlesMonitor(_context=ctx,
#                             start_at_turn=0, stop_at_turn=n_turns,
#                             num_particles=n_macroparticles)
# line_map.append('monitor', monitor)
emit_mon = xc.EmittanceMonitor.install(line=line_map, 
                                name="EmittanceMonitor", 
                                at=0, stop_at_turn=n_turns)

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
    _context=xo.ContextCpu(),
)    
particles_ctx = particles.copy(_context=ctx)
line_map.build_tracker(_context=ctx)
print('tracking')
pbar = tqdm(range(n_chunk))
for i_chunk in pbar:
    monitor = xt.ParticlesMonitor(_context= ctx,
                        start_at_turn=i_chunk*chunk_size, 
                        stop_at_turn=(i_chunk+1)*chunk_size,
                        num_particles=n_macroparticles)
    line_map.track(particles_ctx, num_turns=chunk_size, turn_by_turn_monitor=monitor, with_progress=False)
    dump_data(ibs, origin, tw, index, monitor, emit_mon, inputs_, filename)