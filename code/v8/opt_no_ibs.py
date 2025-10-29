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
import datetime
import h5py
import xtrack as xt
import xpart as xp
import xfields as xf
import xobjects as xo
import xcoll as xc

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
n_macroparticles = 100
n_turns = 20000
# RF parameters (set manually)
vrf = 60.e6
frf = 800.032901502974e6
lag_rf = 180.
M = beam_param2(mode='z')
fodo_json = 'heb_ring_withcav.json'

inputs_ = {
    'bunch_intensity' : bunch_intensity,
    'n_macroparticles' : n_macroparticles,
    'n_turns' : n_turns,
    'vrf' : vrf,
    'frf' : frf,
    'lag_rf' : lag_rf,
    'optics_file' : fodo_json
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

context = xo.ContextCpu()
line.build_tracker()
line.configure_radiation(model='mean')

# twiss
tw = line.twiss(method="6d", eneloss_and_damping=True)
df = tw.to_pandas()
index = df.dx.idxmin() # look for where dispersion is minimal

# insert ibs kick where dispersion is minimal
# ibs_kick = xf.IBSKineticKick(num_slices=50)
# line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=index, update_every=1)
# ibs_kick = xf.IBSAnalyticalKick(formalism="nagaitsev", num_slices=50)

# generating matched gaussian bunch
particles = xp.generate_matched_gaussian_bunch(
    num_particles=n_macroparticles,
    nemitt_x=M.epsnx,
    nemitt_y=M.epsny,
    sigma_z=M.sigmaz,
    total_intensity_particles=bunch_intensity,
    line=line,
    _context=context,
)    


chunk_size = 10
beta_x = M.C / (2*np.pi*M.Qx)
beta_y = M.C / (2*np.pi*M.Qy)
alpha_x = np.average(tw.alfx)
alpha_y = np.average(tw.alfy)
gamma_x = (1.0 + alpha_x**2) / beta_x
gamma_y = (1.0 + alpha_y**2) / beta_y
beta_s = tw.bets0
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
    pbar.set_description(f'Tracking turn { particles.at_turn[0]}/{ n_turns}')
    monitor = xt.ParticlesMonitor(_context= context,
                            start_at_turn=i_chunk*chunk_size, stop_at_turn=(i_chunk+1)*chunk_size,
                            num_particles= n_macroparticles)
    line.track( particles,num_turns=chunk_size, turn_by_turn_monitor=monitor, with_progress=False)
    # compute statistics
    mean_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.x,axis=0)
    mean_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.y,axis=0)
    mean_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = np.average(monitor.zeta,axis=0)
    sigma_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.x,axis=0)
    sigma_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.y,axis=0)
    sigma_z[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.zeta,axis=0)
    sigma_e[i_chunk*chunk_size:(i_chunk+1)*chunk_size]  = np.std(monitor.delta,axis=0)
    emit_x[i_chunk*chunk_size:(i_chunk+1)*chunk_size]   = 0.5 * (
                                                             gamma_x * monitor.x ** 2
                                                            + 2 *  alpha_x *
                                                            monitor.x * monitor.px[0, :]
                                                            +  beta_x * monitor.px ** 2
                                                            ).mean(axis=0)
    emit_y[i_chunk*chunk_size:(i_chunk+1)*chunk_size]       = 0.5 * (
                                                                 gamma_y * monitor.y ** 2
                                                                + 2 *  alpha_y *
                                                                monitor.y * monitor.py[0, :]
                                                                +  beta_y * monitor.py ** 2
                                                                ).mean(axis=0)
    emit_nx[i_chunk*chunk_size:(i_chunk+1)*chunk_size]      = 0.5 * (
                                                             gamma_x * monitor.x ** 2
                                                            + 2 *  alpha_x *
                                                            monitor.x * monitor.px[0, :]
                                                            +  beta_x * monitor.px ** 2
                                                            ).mean(axis=0) *  M.gamma
    emit_ny[i_chunk*chunk_size:(i_chunk+1)*chunk_size]      = 0.5 * (
                                                                 gamma_y * monitor.y ** 2
                                                                + 2 *  alpha_y *
                                                                monitor.y * monitor.py[0, :]
                                                                +  beta_y * monitor.py ** 2
                                                                ).mean(axis=0) *  M.gamma
    emit_s[i_chunk*chunk_size:(i_chunk+1)*chunk_size]       = 0.5 * (monitor.zeta ** 2 /
                                                                 beta_s +  beta_s * monitor.delta ** 2
                                                                ).mean(axis=0)

# dump data
output = {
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
    'comment' : 'surrogate linesegmentmap with ibs'
}

output_file = 'opt_no_ibs_'+str(datetime.datetime.now())[:-10].replace('-','').replace(':','_').replace(' ','')+'.json'
with open(output_file, 'w') as json_file:
    json.dump(output, json_file)