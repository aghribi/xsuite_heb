import matplotlib.pyplot as plt
import numpy as np
import pathlib
import h5py

from tqdm import tqdm

import xwakes as xw
import xtrack as xt
import xfields as xf
import xpart as xp

import nafflib
from scipy.constants import e as q_e, m_p, c
import matplotlib as mpl
mpl.rcParams.update({'font.size': 20,
                     'xtick.labelsize': 20,
                     'ytick.labelsize': 20})

from mpi4py import MPI
my_rank = MPI.COMM_WORLD.Get_rank()

# create a resonator wake
wf_resonator_mb = xw.WakeResonator(
    kind='dipolar_x',
    r=1e8, q=100, f_r=1e8)

circumference = 27e3
bunch_spacing_zeta = circumference / 1000
bucket_length = bunch_spacing_zeta / 3
filling_scheme = np.zeros(1000)
filling_scheme[0] = 1
filling_scheme[1] = 1

# build the slicing objects
wf_resonator_mb.configure_for_tracking(
    zeta_range=(-0.5 * bucket_length, 0.5 * bucket_length),
    num_slices=100,
    bunch_spacing_zeta=bunch_spacing_zeta,
    filling_scheme=filling_scheme,
    bunch_selection=[my_rank],
    circumference=circumference
    )

# place particles at the center of each slice
particles_res_mb = xp.Particles(
    p0c=7000e9,
    zeta=wf_resonator_mb.slicer.zeta_centers.flatten(),
    weight=1e12)

if my_rank == 0:
    particles_res_mb.x[50] += 1e-3

line_res_mb = xt.Line(elements=[wf_resonator_mb])
line_res_mb.particle_ref = xt.Particles(p0c=7e12)
line_res_mb.build_tracker()

xw.config_pipeline_for_wakes(particles=particles_res_mb, line=line_res_mb,
                             communicator=MPI.COMM_WORLD)

# track
line_res_mb.track(particles_res_mb)

wake_callable = lambda z: wf_resonator_mb.components[0].function_vs_zeta(z, dzeta=0, beta0=particles_res_mb.beta0[0])

scale = (particles_res_mb.q0**2 * q_e**2 / (particles_res_mb.p0c[0] * particles_res_mb.beta0[0]* q_e) *
         particles_res_mb.weight[0] * 1e-3)

zeta_source = 0.045
plt.plot(particles_res_mb.zeta, particles_res_mb.px, 'x', label='$p_x$')
plt.plot(particles_res_mb.zeta, wake_callable(particles_res_mb.zeta - zeta_source)*scale, label='$\\sim W_x^{1,0,0,0}$')
plt.xlabel('zeta')
plt.ylabel('$p_x$')
plt.ylim(-1.5e-8, 1.5e-8)
plt.legend()
plt.title(f'bunch on processor {my_rank}')
plt.tight_layout()
plt.show()


