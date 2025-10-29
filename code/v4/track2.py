import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
import xcoll as xc
import xfields as xf
import xobjects as xo
import xpart as xp
import xtrack as xt
from classes.utilities import beam_param2
import datetime
import json
import os

# %config InlineBackend.figure_format = "retina"

# Load some parameters, hopefully you trust these
M = beam_param2(mode="z")

parent_dir = os.path.dirname(os.path.dirname(os.getcwd()))
input_dir = parent_dir + '/input_data'
path1 = input_dir + '/optics/pa_31_0/fodo/'
fodo = 'heb_ring_withcav.seq'
fodo_json = 'heb_ring_withcav.json'
path2 = input_dir + '/optics/pa_31_0/hfd/'
hfd = 'heb_ring_withcav-2.seq'
hfd_json = 'heb_ring_withcav-2.json'
optics_file = path1 + fodo_json
line = xt.Line.from_json(optics_file)
particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)
line.particle_ref = particle_ref

# slicing thick elements
line.slice_thick_elements(
    slicing_strategies=[
        # Slicing with thin elements
        xt.Strategy(slicing=xt.Teapot(2)), # (1) Default applied to all elements
        xt.Strategy(slicing=xt.Uniform(8), element_type=xt.Bend), # (2) Selection by element type
        xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Quadrupole),  # (4) Selection by element type
        xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Sextupole),  # (4) Selection by element type
        # xt.Strategy(slicing=xt.Teapot(2), element_type=xt.Drift),  # (4) Selection by element type
        # xt.Strategy(slicing=None)
    ])
line.build_tracker()
line.build_tracker()
line.particle_ref = xp.Particles(mass0=xp.ELECTRON_MASS_EV, q0=-1, gamma0=M.gamma)
line.build_tracker()
# Configure synchrotron radiation mean
line.configure_radiation(model="mean")
tw = line.twiss(method="6d", eneloss_and_damping=True)

df = tw.to_pandas()

n_turns = 60000  # for demonstration purposes
n_macroparticles = int(1e3)
bunch_intensity = int(4.3e10)
context = xo.ContextCpu(omp_num_threads="auto")

particles = xp.generate_matched_gaussian_bunch(
    num_particles=n_macroparticles,
    nemitt_x=M.epsnx,
    nemitt_y=M.epsny,
    sigma_z=M.sigmaz,
    total_intensity_particles=bunch_intensity,
    line=line,
)


line.optimize_for_tracking()

# Creates IBS kick and install it in the line, at the lowest dispersion location
# ibs_kick = xf.IBSAnalyticalKick(formalism="Nagaitsev", num_slices=50)
# line.configure_intrabeam_scattering(element=ibs_kick, name="ibskick", index=df.dx.idxmin(), update_every=1)

# We create and insert monitors for particles positions and bunch emittances (turn by turn)
line.discard_tracker()
emit_mon = xc.EmittanceMonitor.install(line=line, name="EmittanceMonitor", at=0, stop_at_turn=n_turns)
part_mon = xt.ParticlesMonitor(_context=context, start_at_turn=0, stop_at_turn=n_turns, num_particles=n_macroparticles)
line.insert_element(element=part_mon, name="ParticlesMonitor", index=0)
line.build_tracker(_context=context)

# Configure synchrotron radiation
line.configure_radiation(model="quantum")

# And now we can track and let the monitors do their job
line.track(particles, num_turns=n_turns, with_progress=1)

# output_file = 'testx.json'
output_file = str(datetime.datetime.now())[:-10].replace('-','').replace(':','_').replace(' ','')+'.json'

output2 = {
    'epsx' : {
        'value' : emit_mon.gemitt_x.tolist(),
        'label' : r'$\epsilon_x$'
    },
    'epsy' : {
        'value': emit_mon.gemitt_y.tolist(),
        'label': r'$\epsilon_y$'
    },

    'sigmaz' : {
        'value': emit_mon.gemitt_zeta.tolist(),
        'label' : r'$\sigma_z$',
        'legend' : 'Analytic Nagaitsev',
        'comment' : 'configure radiation quantum before tracking + slicing thick elements - bends to 8'
    }
}

with open(output_file, 'w') as json_file:
        json.dump(output2, json_file)