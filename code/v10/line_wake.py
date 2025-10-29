#=====
#import libraries
import pandas as pd
from _classes.utilities import dump_data, beam_param2#, make_unique
import numpy as np
from astropy import units as u
import os
from tqdm import tqdm
import warnings
import sys
import xtrack as xt
import xpart as xp
import xfields as xf
import xobjects as xo
import xcoll as xc
import xwakes as xw
import json
if not sys.warnoptions:
    warnings.simplefilter("ignore")
xp.enable_pyheadtail_interface()
import sys

def dump_data2(inputs_, emit_mon, monitor, filename):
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
            'value': list(np.average(monitor.x,axis=0)),
            'label' : r'$\bar{x}$'
        },
        'meany' : {
            'value': list(np.average(monitor.y,axis=0)),
            'label' : r'$\bar{y}$'
        },
        'meanz' : {
            'value': list(np.average(monitor.zeta,axis=0)),
            'label' : r'$\bar{z}$'
        },
        'sigmax' : {
            'value': list(np.std(monitor.x,axis=0)),
            'label' : r'$\sigma_x$'
        },
        'sigmay' : {
            'value': list(np.std(monitor.y,axis=0)),
            'label' : r'$\sigma_y$'
        },
        'sigmaz' : {
            'value': list(np.std(monitor.zeta,axis=0)),
            'label' : r'$\sigma_z$'
        },
        'sigmae' : {
            'value' : list(np.std(monitor.delta,axis=0)),
            'label' : r'$\sigma_e$'
        },
        'inputs' : inputs_,
        'comment' : 'surrogate linesegmentmap with ibs'
    }
    with open(filename, 'w') as json_file:
        json.dump(output, json_file)
        
# input parameters
n_turns = 60000
chunk_size = 10
bunch_intensity = 2.5e10#float(sys.argv[1]) * 1e10#
n_macroparticles = int(1e6)
vrf = 60.e6
frf = 800.032901502974e6
lag_rf = 180.
n_chunk = int(np.ceil(n_turns/chunk_size))
ctx = xo.ContextCpu(omp_num_threads="auto")
# ctx = xo.ContextCpu()
M = beam_param2(mode='z')
sigma_z=M.sigmaz
fodo_json = '_inputs/heb_ring_withcav.json'
ibs = int(sys.argv[1])
wake = int(sys.argv[2])

detuning = 0
dispersion = 0
origin = 'line'
kernel = 'omp'
# filename = '_outputs/test.json'
# filename = '_outputs/' + origin + '_xw' + str(wake) + '_det' + str(detuning) + '_disp' + str(dispersion) + '_np' + str(bunch_intensity*1e-10).replace('.','_') + '_alt2.json'#str(datetime.datetime.now())[:-10].replace('-','').replace(':','_').replace(' ','')+'.json'
f_map = '_outputs/'+origin+'_xw'+str(wake)+'_ibs'+str(ibs)+'.json'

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
    'comment': ''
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
betax = closest.betx[index] #betax_0#
betay = closest.bety[index] #betay_0#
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

env = line.env
    
if wake == 1:
    n_slices_wakes = 500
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
    line.discard_tracker()
    # line.append('wake_field', wf_xw)
    line.insert_element('wake-field', wf_xw, index=index)

# emittance monitor
emit_mon = xc.EmittanceMonitor.install(line=line, 
                                name="EmittanceMonitor", 
                                at=0, stop_at_turn=n_turns)

# Creating and saving particles
# uncomment to generate new distribution
# particles = xp.generate_matched_gaussian_bunch(
#     num_particles=n_macroparticles,
#     nemitt_x=M.epsnx,
#     nemitt_y=M.epsny,
#     sigma_z=M.sigmaz,
#     total_intensity_particles=bunch_intensity,
#     line=lring,
#     _context=xo.ContextCpu(),
# )
# # save particles bunch in an external file
# import json
# with open('_inputs/part.json', 'w') as fid:
#     json.dump(particles.to_dict(), fid, cls=xo.JEncoder)

# loading particles
with open('_inputs/part.json', 'r') as fid:
    particles = xp.Particles.from_dict(json.load(fid), _context=ctx)

# building map    
line.build_tracker(_context=ctx)

# tracking
pbar = tqdm(range(n_chunk))
mean_x  = []
mean_y  = []
mean_z  = []
sigma_x = []
sigma_y = []
sigma_z = []
sigma_e = []
for i_chunk in pbar:
    monitor = xt.ParticlesMonitor(_context=ctx,
                        start_at_turn=i_chunk*chunk_size, 
                        stop_at_turn=(i_chunk+1)*chunk_size,
                        num_particles=n_macroparticles)
    line.track(particles, num_turns=chunk_size, 
                   turn_by_turn_monitor=monitor, 
                   with_progress=False)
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
        'eps_zeta' : {
            'value': emit_mon.gemitt_zeta.tolist(),
            'label': r'$\epsilon_s$'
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
        
    dump_data(f_map, output)