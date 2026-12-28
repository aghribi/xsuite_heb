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
from astropy import units as u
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
    "c89e1000a1ccc1f2e5a0c5c47aee58803c989875a1f90725e6dc7a02f3fd06ea":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_c20.csv
    "35686fd6488094f1cace0eb21e842fadfc94ba602d4509663b7b01e073a75316":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_rw0.2.csv
    "c945738ee6142ef1871a18f0aa9843075756d966e53a2b9c8f3f379acebb57cc":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_rw0.1.csv
    "310f0a2a6fa3160c02424df0791864c25140f4fcd7dc843e107f428356e6c9d1":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_cu.csv
    "1982c07a4dd79a123835cc39b5556a4e2b3886680e01767977ef771deb6f231f":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_cu_rw0.1.csv
    "0c8fa2bd38b3067f4629df4b5af47d69ecae42ebf6ee63873f17fa78cc114ed1":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_cu_rw0.2.csv
    "5f50811d1d8728673220a415b98f8d1452bf028e5ee22cd022e760ed9b58d921":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_cu_rwonly.csv
    "520db6a9cd89ef619c89b7f370a510f2e41d73e6aa88e0d34783853bdafc52f2":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_cu_rwonly_rw0.1.csv
    "97ab9d5a51b84244a7661d5378207ea2075c6ff8b0a5913780e2f3dcdc74d1a0":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_cu_rwonly_rw0.2.csv
    "e69b733e9b4fb91a60adff80ba0d0a2142d4eeb7bd2cb190745df2e2256a1cdb":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg300nm.csv
    "92b3c94b0848c748d1f914a4e33dbdb844d70eda9edefa59463df8078097a8fd":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg300nm_rw0.1.csv
    "a44b96ebd85d630b6b2b74de9c48520f2e262ae23a51a0c82b9f9953621e895c":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg300nm_rw0.2.csv
    "9304e11880319dbb444abfdae321b29edf2d6d555cb1723bcb0ea72e262e0fb3":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg300nm_rwonly.csv
    "ec2bcd6c13b32847b4d86dd2781b7b35cff52a51646e8ec8be9c6cd11d384c12":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg300nm_rwonly_rw0.1.csv
    "7901bf1f8bfc5dbdfd1aa19becac85e6eedde9e2cfd08ce352b048b195145799":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg300nm_rwonly_rw0.2.csv
    "2e8550ac26687565926a3cfd992f9e7084e32d3231dae3b31d00aae671abb4db":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg50nm.csv
    "9a8d7b245d7cb0c37d9591e444bd102f7ac53e6550b3df1277fedd07e1b96124":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg50nm_rw0.1.csv
    "9f07f065c0e65def511448751c2cdc843a19b32afc1eaa81009e1e69ade86ab9":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg50nm_rw0.2.csv
    "cc5a4c76b0acc280c20bf3a8e88362444e15dfbb63bcb0bdcd29958b752c7dab":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg50nm_rwonly.csv
    "482a1688025ea997e8666d7a0439c0a78464d72c48774ddfa3806304e33eca11":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg50nm_rwonly_rw0.1.csv
    "d675c40c08c6373a5bf9e04d69562dacd07b1a175e8e611403715337767038ff":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_neg50nm_rwonly_rw0.2.csv
    "4fe80918d0b03c28f6947148714c5d971e3b7708ad43a3115447add67cf3d709":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_rwonly.csv
    "9d5f4d82fa1bf7ecfc0459c1dc3c2c639972198423a45b82062800a025018333":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_rwonly_rw0.1.csv
    "9ea9dc0ef7a407503dbff44fabcaae5aa81667d4177a663c6765d211a5b2e7f7":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_rwonly_rw0.2.csv
    "0a3b562931a341677eed89f3c87357166f2e12540b48d0355189360ffe446e58":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_rw0.2_grw.csv
    "986b41970569bd026130aa3c1383a00b50a4c8cb0605c47aa73849b7cf368380":
        _V26_1,  # wake_scaled/heb_wake_rf800_ref_rw0.1_grw.csv
}

# Slices per bunch length of the wake potentials: the late state does
# not move from m 5.3 to 10.5 at 0.2 and 0.1 mm (V23_PLAN.md study 3,
# T1; KNOWN_ISSUES 42).
M_SLICES = 5.3
# Smallest bunch length [m] among the wake potentials of a table, by
# sha256, where it is not the 0.4 mm of the other BETA_AVG tables:
# `_s0.6` (all terms), `_rw0.2` and `_rw0.1` (resistive-wall term).
WAKE_SIGMA = {
    "482f9c905147c67457787cedb1fd2a22b887255690531cf792c281714c5c5c31":
        0.6e-3,
    "0c8fa2bd38b3067f4629df4b5af47d69ecae42ebf6ee63873f17fa78cc114ed1":
        0.2e-3,
    "97ab9d5a51b84244a7661d5378207ea2075c6ff8b0a5913780e2f3dcdc74d1a0":
        0.2e-3,
    "a44b96ebd85d630b6b2b74de9c48520f2e262ae23a51a0c82b9f9953621e895c":
        0.2e-3,
    "7901bf1f8bfc5dbdfd1aa19becac85e6eedde9e2cfd08ce352b048b195145799":
        0.2e-3,
    "9f07f065c0e65def511448751c2cdc843a19b32afc1eaa81009e1e69ade86ab9":
        0.2e-3,
    "d675c40c08c6373a5bf9e04d69562dacd07b1a175e8e611403715337767038ff":
        0.2e-3,
    "35686fd6488094f1cace0eb21e842fadfc94ba602d4509663b7b01e073a75316":
        0.2e-3,
    "0a3b562931a341677eed89f3c87357166f2e12540b48d0355189360ffe446e58":
        0.2e-3,
    "9ea9dc0ef7a407503dbff44fabcaae5aa81667d4177a663c6765d211a5b2e7f7":
        0.2e-3,
    "1982c07a4dd79a123835cc39b5556a4e2b3886680e01767977ef771deb6f231f":
        0.1e-3,
    "520db6a9cd89ef619c89b7f370a510f2e41d73e6aa88e0d34783853bdafc52f2":
        0.1e-3,
    "92b3c94b0848c748d1f914a4e33dbdb844d70eda9edefa59463df8078097a8fd":
        0.1e-3,
    "ec2bcd6c13b32847b4d86dd2781b7b35cff52a51646e8ec8be9c6cd11d384c12":
        0.1e-3,
    "9a8d7b245d7cb0c37d9591e444bd102f7ac53e6550b3df1277fedd07e1b96124":
        0.1e-3,
    "482a1688025ea997e8666d7a0439c0a78464d72c48774ddfa3806304e33eca11":
        0.1e-3,
    "c945738ee6142ef1871a18f0aa9843075756d966e53a2b9c8f3f379acebb57cc":
        0.1e-3,
    "986b41970569bd026130aa3c1383a00b50a4c8cb0605c47aa73849b7cf368380":
        0.1e-3,
    "9d5f4d82fa1bf7ecfc0459c1dc3c2c639972198423a45b82062800a025018333":
        0.1e-3,
}


def _sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def beta_avg(path):
    """<beta_x>, <beta_y> [m] to which the dipolar columns of the table
    at path are weighted: from the table header (budget v26_2 tables,
    `beta_reference_x_m`, `beta_reference_y_m`), else by the sha256 of
    the file; KeyError for a table without a known one."""
    meta = ascii.read(path).meta
    if "beta_reference_x_m" in meta:
        return (float(meta["beta_reference_x_m"]),
                float(meta["beta_reference_y_m"]))
    sha = _sha256(path)
    if sha not in BETA_AVG:
        raise KeyError(f"{path}: no <beta> known for this wake table "
                       f"(sha256 {sha}); add it to wake_table.BETA_AVG "
                       f"from the source of the table")
    return BETA_AVG[sha]


def default_dz(path):
    """Default wake slice width [m] of the table at path: the smallest
    bunch length of its wake potentials over M_SLICES. The bunch
    length comes from the table header (`wake_sigma_m`: budget v26_2
    tables and tables written by rf_scaling.py from v23.9.8), else by
    the sha256 of the file; KeyError for a table without a known
    one."""
    meta = ascii.read(path).meta
    if "wake_sigma_m" in meta:
        return float(meta["wake_sigma_m"]) / M_SLICES
    sha = _sha256(path)
    if sha in WAKE_SIGMA:
        return WAKE_SIGMA[sha] / M_SLICES
    if sha in BETA_AVG:
        return 0.4e-3 / M_SLICES
    raise KeyError(f"{path}: no bunch length known for the wake "
                   f"potentials of this table (sha256 {sha}); pass "
                   f"--wake_dz (WAKE_DZ)")


# Units of the tables without unit metadata (heb_wake_total.csv,
# wake_scaled/, legacy/); the budget v26_2 tables declare theirs.
LEGACY_UNITS = {"time": "ns", "longitudinal": "V/pC",
                "dipole_x": "V/(pC m)", "dipole_y": "V/(pC m)"}
SI_UNITS = {"time": "s", "longitudinal": "V/C",
            "dipole_x": "V/(C m)", "dipole_y": "V/(C m)"}


def read_wake_table(path):
    """Wake table in SI units (s, V/C, V/C/m) and xwakes signs.

    Column units from the ECSV header when declared, else LEGACY_UNITS.
    The longitudinal column has the CST sign (gain positive, KNOWN_ISSUES
    11) unless the header names another convention, which is refused.
    """
    table = ascii.read(path)
    convention = table.meta.get("longitudinal_convention", "CST")
    if convention != "CST":
        raise ValueError(f"{path}: longitudinal_convention "
                         f"{convention!r}; only CST tables are read")
    out = {}
    for col, si in SI_UNITS.items():
        unit = table[col].unit or u.Unit(LEGACY_UNITS[col])
        out[col] = (np.asarray(table[col], dtype=np.float64)
                    * unit.to(si))
    out["longitudinal"] = -out["longitudinal"]
    return pd.DataFrame(out)
