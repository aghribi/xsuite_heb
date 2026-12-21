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

The dipolar columns are the ring wake weighted to the average beta of
the model (KNOWN_ISSUES 12): RF and BPM wakes times beta_i / <beta>,
resistive wall and bellows at <beta>, with <beta> the length-weighted
mean beta over the resistive-wall pipes of the V26.1 lattice
(fcc_ee_booster_pywit_model 8d4b40e, `beta_x_avg`, `beta_y_avg`; same
lattice file as `heb_ring_z_v261.json`). A thin kick at beta_local
carries <beta> / beta_local of the table (code/V23_PLAN.md step 6).
"""
import hashlib

import numpy as np
import pandas as pd
from astropy.io import ascii

COLUMNS = ("longitudinal", "dipole_x", "dipole_y")

_V26_1 = (58.21849821124, 68.09186383445)
# <beta> [m] of the dipolar columns, by sha256 of the table; the
# wake_scaled tables are built by rf_scaling.py from the same
# beta-weighted components.
BETA_AVG = {
    "e77c7d6949d33da4a95cf16052dfaae29ae4c9ef8eb29628d88f4001249e4df0":
        _V26_1,  # heb_wake_total.csv
    "fada579eae999acf9ba3d5fc052cc15f772074f2125501b89dbabde0d6ebf530":
        _V26_1,  # wake_scaled/heb_wake_rf600_same_count.csv
    "6f3a55961b62645ad082a1a1561473a14e799a98de020a1cca3ae3905e6c2a2b":
        _V26_1,  # wake_scaled/heb_wake_rf600_same_gradient.csv
    "edd6578c6f4f29da677d5919e00fb5920b7e154ac37dc33eda399e7ae0d49186":
        _V26_1,  # wake_scaled/heb_wake_rf650_same_count.csv
    "0f25496c408d3e45e67fa4f9ec00981762f20429b9b46217c0e42bca9607c2e1":
        _V26_1,  # wake_scaled/heb_wake_rf650_same_gradient.csv
    "489cf70b08b0396eac40a49009cbe97715a5c63ba0d53deb9049bffff089b0c6":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref.csv
    "482f9c905147c67457787cedb1fd2a22b887255690531cf792c281714c5c5c31":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_s0.6.csv
}


def beta_avg(path):
    """<beta_x>, <beta_y> [m] to which the dipolar columns of the table
    at path are weighted; KeyError for a table without a known one."""
    with open(path, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    if sha not in BETA_AVG:
        raise KeyError(f"{path}: no <beta> known for this wake table "
                       f"(sha256 {sha}); add it to wake_table.BETA_AVG "
                       f"from the source of the table")
    return BETA_AVG[sha]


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
