"""Lattice linear segment matrix in the map: per segment, the part of
the lattice transport the map segment misses (local radiation damping
and the energy loss linear in the betatron coordinates, placed where
the lattice has them), applied about the map closed orbit.
"""
from itertools import pairwise
from pathlib import Path

import numpy as np
import xobjects as xo
import xtrack as xt


class SegmentLinear(xt.BeamElement):
    """Thin linear map out = co + matrix (in - co) on (x, px, y, py,
    zeta, pzeta). xtrack damping_matrix acts on the coordinates minus
    x_ref only, so with pzeta or zeta terms it moves the orbit."""

    # Class attributes read by the xtrack BeamElement metaclass
    _xofields = {'matrix': xo.Float64[6, 6],  # noqa: RUF012
                 'co': xo.Float64[6]}
    allow_rot_and_shift = False
    _extra_c_sources = [  # noqa: RUF012 (xtrack API)
        Path(__file__).parent / 'map_linear.h']
    _store_in_to_dict = list(_xofields)  # noqa: RUF012 (xtrack API)


def segment_matrices(ebe, idx):
    """Transport between the cuts idx (line end included) from the
    element-by-element matrices ebe."""
    return [ebe[b] @ np.linalg.inv(ebe[a])
            for a, b in pairwise(idx)]

