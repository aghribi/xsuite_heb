"""Symplectic change between physical and betatron coordinates for
the map segments. xtrack 0.98 LineSegmentMap shifts x, px, y, py by the
dispersion times delta without the zeta term (commented out in
linesegmentmap.h), so a segment is not symplectic in x-z and an energy
change inside it moves the physical x.
"""
from pathlib import Path

import numpy as np
import xobjects as xo
import xtrack as xt


class DispersionShift(xt.BeamElement):
    """Thin shift x += sign dx delta, px += sign dpx delta (same in y),
    with zeta -= sign (dpx x - dx px + dpy y - dy py) / rvv from the
    coordinates before the shift: sign -1 to betatron coordinates, +1
    back. The pair at the same dispersion is an exact inverse."""

    # Class attributes read by the xtrack BeamElement metaclass
    _xofields = {k: xo.Float64 for k in (  # noqa: RUF012
        'dx', 'dpx', 'dy', 'dpy', 'sign')}
    allow_rot_and_shift = False
    _extra_c_sources = [  # noqa: RUF012 (xtrack API)
        Path(__file__).parent / 'map_dispersion.h']
    _store_in_to_dict = list(_xofields)  # noqa: RUF012 (xtrack API)


def to_betatron(dx, dpx, dy, dpy):
    """Linear matrix of DispersionShift with sign -1 (rvv = 1)."""
    t = np.eye(6)
    t[:4, 5] = [-dx, -dpx, -dy, -dpy]
    t[4, :4] = [dpx, -dx, dpy, -dy]
    return t
