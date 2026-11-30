"""Quadrupole radiation of off-axis particles for the map (V23_PLAN.md
step 7, HQ): the lattice loses per turn the extra energy
K (S_x J_x + S_y J_y + S_D (delta - delta_co)^2), which the map's
constant loss and linear damping lack.
"""
from pathlib import Path

import numpy as np
import xobjects as xo
import xtrack as xt
from scipy.constants import e, epsilon_0, pi


class QuadRadiationLoss(xt.BeamElement):
    """Thin energy loss -(cx J_x + cy J_y + cd (delta - delta_co)^2)
    [eV], J the betatron actions [m] about the closed orbit (x_co, ...,
    delta_co) from the local optics. Quadratic about that orbit: the
    lattice damping rates of the map hold the linear part already."""

    # Class attributes read by the xtrack BeamElement metaclass
    _xofields = {k: xo.Float64 for k in (  # noqa: RUF012
        'betx', 'alfx', 'bety', 'alfy', 'dx', 'dpx', 'dy', 'dpy',
        'x_co', 'px_co', 'y_co', 'py_co', 'delta_co', 'cx', 'cy', 'cd')}
    allow_rot_and_shift = False
    _extra_c_sources = [  # noqa: RUF012 (xtrack API)
        Path(__file__).parent / 'quad_radiation.h']
    _store_in_to_dict = list(_xofields)  # noqa: RUF012 (xtrack API)


def radiation_constant(particle_ref):
    """C_gamma E^4 / (2 pi) [eV m]: energy radiated per unit of the
    integral of the squared curvature, 2 r_c E^4 / (3 m^3)."""
    mass0 = particle_ref.mass0
    r_c = particle_ref.q0**2 * e / (4 * pi * epsilon_0 * mass0)
    return 2 * r_c * particle_ref.energy0[0]**4 / (3 * mass0**3)


def quad_sums(line, tw):
    """Per-element S_x, S_y, S_D summands [m^-1 ...] of the thick
    elements, optics at the element centre (twiss tw of line):
    |B|^2 (1 + h x) to second order in x, y."""
    tab = line.get_table(attr=True)
    length = np.asarray(tab.length[:-1], dtype=float)
    thick = length > 0
    safe = np.where(thick, length, 1)

    def per_m(col):
        return np.where(thick, np.asarray(tab[col][:-1], float) / safe, 0)

    k0, k1, k1s, h = (per_m(c) for c in ('k0l', 'k1l', 'k1sl', 'angle_rad'))
    gy = k1**2 + k1s**2
    gx = gy + 2 * h * k0 * k1

    def centre(col):
        v = np.asarray(tw[col], dtype=float)
        return (v[:-1] + v[1:]) / 2

    sx = length * gx * centre('betx')
    sy = length * gy * centre('bety')
    sd = length * (gx * centre('dx')**2 + gy * centre('dy')**2)
    i2 = np.sum(length * k0**2)
    return sx, sy, sd, i2
