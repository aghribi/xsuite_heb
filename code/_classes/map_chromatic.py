"""Lattice optics at the particle delta for a thin element on the map
(KNOWN_ISSUES 36). xtrack 0.98 LineSegmentMap keeps beta and alpha at
its ends fixed in delta, so a kick at the map line end acts with
beta(delta_co) for every particle, where the lattice has beta(delta).
"""
from pathlib import Path

import numpy as np
import xobjects as xo
import xtrack as xt


class ChromaticFrame(xt.BeamElement):
    """Thin change of the betatron coordinates (dispersion removed
    as DispersionShift) from the map frame, beta0 and alpha0 at every
    delta, to the frame of beta(delta), alpha(delta): sign +1 to it,
    -1 back. coef holds beta_x, alpha_x, beta_y, alpha_y as quartics
    in delta (increasing powers). zeta takes the term that keeps the
    element symplectic; the pair at the same delta is an exact
    inverse."""

    # Class attributes read by the xtrack BeamElement metaclass
    _xofields = {'coef': xo.Float64[4, 5],  # noqa: RUF012
                 'beta0': xo.Float64[2],
                 'alpha0': xo.Float64[2],
                 'disp': xo.Float64[4],
                 'sign': xo.Float64}
    allow_rot_and_shift = False
    _extra_c_sources = [  # noqa: RUF012 (xtrack API)
        Path(__file__).parent / 'map_chromatic.h']
    _store_in_to_dict = list(_xofields)  # noqa: RUF012 (xtrack API)


def chromatic_frame(fit, delta_co, beta0, alpha0, disp, sign):
    """ChromaticFrame from the quartic fits fit of the lattice optics
    at the element (rows beta_x, alpha_x, beta_y, alpha_y, increasing
    powers of delta). beta is scaled and alpha shifted to the map
    beta0, alpha0 at the closed-orbit delta delta_co: the frame
    changes only with delta - delta_co."""
    coef = np.array(fit, dtype=float, order='C')
    for p in range(2):
        b, a = coef[2 * p], coef[2 * p + 1]
        b *= beta0[p] / np.polyval(b[::-1], delta_co)
        a[0] += alpha0[p] - np.polyval(a[::-1], delta_co)
    return ChromaticFrame(coef=coef, beta0=beta0, alpha0=alpha0,
                          disp=disp, sign=sign)
