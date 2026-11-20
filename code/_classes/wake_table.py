"""HEB wake tables in the xwakes convention.

The tables (`heb_wake_total.csv`, `wake_scaled/`, `legacy/`; CST and
IW2D, K.H. Kim) hold the wake potentials of a 0.4 mm bunch: time [ns],
longitudinal [V/pC], dipole_x and dipole_y [V/pC/m].

xwakes counts a positive longitudinal wake as an energy loss (Xsuite
physics manual, Eq. 16.3.1; Z_s from W_s by Eq. 16.4.2, after N. Mounet,
thesis, 2012, Eq. 1.216). The tables count it as a gain: their loss
factor for a 4 mm bunch is -515 V/pC, and Re Z of the same model gives
+500 V/pC (KNOWN_ISSUES 11). Every component has that sign. The IW2D
resistive-wall tail is -0.96 times the xwakes classic thick-wall wake
(manual Eq. 16.6.5, A. Chao, 1993, ch. 2), which IW2D wakes follow after
a few oscillations (manual, note to Eq. 16.6.5). The dipolar columns
agree with Im Z in the xwakes convention and keep their sign.
"""
import numpy as np
import pandas as pd
from astropy.io import ascii

COLUMNS = ("longitudinal", "dipole_x", "dipole_y")


def read_wake_table(path):
    """Wake table in SI units (s, V/C, V/C/m) and xwakes signs."""
    table = ascii.read(path)
    return pd.DataFrame({
        "time": np.asarray(table["time"], dtype=np.float64) * 1e-9,
        "longitudinal": -np.asarray(table["longitudinal"],
                                    dtype=np.float64) * 1e12,
        "dipole_x": np.asarray(table["dipole_x"], dtype=np.float64) * 1e12,
        "dipole_y": np.asarray(table["dipole_y"], dtype=np.float64) * 1e12,
    })
