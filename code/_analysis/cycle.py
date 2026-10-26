"""
cycle.py: the machine cycle of a run, per turn (energy, RF voltage, synchronous phase, dipole field, time),
from the ramp file the run records (index columns input_ramp_path, input_ramp_sha256).

The file is read from this clone, or from git at the run's commits when the clone's copy differs from the
recorded sha256. The simulation feeds energy_ramp_eV to xtrack as kinetic energy (utilities62.py, EnergyProgram).
"""
from __future__ import annotations

import hashlib
import json
import pickle
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.constants import c, physical_constants

CODE = Path(__file__).resolve().parents[1]
ELECTRON_MASS_EV = physical_constants["electron mass energy equivalent in MeV"][0] * 1e6
QUANTITIES = {  # name: (key in the file, axis label, scale to the label unit)
    "energy": ("energy_ramp_eV", "E [GeV]", 1e-9),
    "voltage": ("voltage_ramp_V", "V_RF [MV]", 1e-6),
    "phi_s": ("phi_s", "φs [rad]", 1.0),
    "field": ("magnetic_field_T", "B [T]", 1.0),
}
REGION_TOL_EV = 50e6   # energy change that marks the start of the ramp and of the flat top (as analysis_ramp.ipynb)


def _git_show(commit: str, path: str) -> bytes | None:
    try:
        return subprocess.run(["git", "-C", str(CODE), "show", f"{commit}:code/{path}"], capture_output=True,
                              timeout=60, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def input_bytes(path: str, sha256: str | None = None, commits=()) -> bytes | None:
    """Content of an input file (path relative to code/) from this clone or the given commits, the first copy that
    matches sha256; None when none does."""
    def candidates():
        f = CODE / path
        if f.is_file():
            yield f.read_bytes()
        for c in commits:
            if isinstance(c, str) and c and c != "unknown":
                yield _git_show(c, path)
    sha256 = sha256 if isinstance(sha256, str) else None
    return next((d for d in candidates() if d is not None and (sha256 is None or hashlib.sha256(d).hexdigest() == sha256)), None)


def run_commits(row) -> list:
    get = (lambda k: row.get(k)) if hasattr(row, "get") else (lambda k: getattr(row, k, None))
    method = get("input_method")
    era = method.split()[-1] if isinstance(method, str) and method.startswith("reconstructed:era") else None
    return [get("code_commit"), era]


def params_circumference(row) -> float | None:
    """Ring circumference [m] in the run's parameter table (V26.1: <mode>/CIRCUMFERENCE, PA31-3.0: C/value), None
    when the table is not found."""
    get = (lambda k: row.get(k)) if hasattr(row, "get") else (lambda k: getattr(row, k, None))
    path = get("input_params_path")
    data = input_bytes(path, get("input_params_sha256"), run_commits(row)) if isinstance(path, str) else None
    if not data:
        return None
    t = json.loads(data)
    mode = get("mode") if isinstance(get("mode"), str) else "z"
    return float(t[mode]["CIRCUMFERENCE"] if "OPERATION_MODES" in t else t["C"]["value"])


def load(path: str, sha256: str | None = None, commits=()) -> dict | None:
    """Per-turn arrays of the cycle file at path (relative to code/), or None when no copy matches sha256."""
    data = input_bytes(path, sha256, commits)
    if data is None:
        return None
    # pickle: the repo's own tracked input (the simulation reads it the same way), accepted only with the sha256
    # the run recorded; never a file from elsewhere.
    t = pickle.loads(data)["turn"]
    n = len(t["turn_ramp"])
    out = {k: np.asarray(v, float) for k, v in t.items() if np.ndim(v) == 1 and len(v) == n}
    out["sha256"] = hashlib.sha256(data).hexdigest()
    return out


def for_run(row) -> dict | None:
    """Cycle of a ramp run (a row of the run index or summaries), None for fixed-energy runs or when no copy of
    its ramp file matches the recorded sha256."""
    get = (lambda k: row.get(k)) if hasattr(row, "get") else (lambda k: getattr(row, k, None))
    ramp, path = get("ramp"), get("input_ramp_path")
    if ramp is None or ramp is pd.NA or not bool(ramp) or not isinstance(path, str):
        return None
    return load(path, get("input_ramp_sha256"), run_commits(row))


def at(cyc: dict, key: str, turns) -> np.ndarray:
    """Value of a per-turn cycle array at the given turns; turns past the end of the cycle take its last value."""
    a = cyc[key]
    return a[np.clip(np.asarray(turns, int), 0, len(a) - 1)]


def monitor_index(cyc: dict, turns, circumference: float) -> np.ndarray:
    """Cycle index (fractional) of the reference energy the bunch monitor records at each turn. xtrack's
    EnergyProgram maps turns to time with the tracked line length (turn = integral of beta c dt / circumference),
    the cycle file with its own revolution period; the monitor records the reference energy of the previous turn.
    Reproduces the monitor beta0 gamma0 of job 62492044 (xtrack 0.98.12) within 2.6e-5."""
    g = 1 + cyc["energy_ramp_eV"] / ELECTRON_MASS_EV
    beta = np.sqrt(1 - 1 / g ** 2)
    turn_at_sample = np.concatenate([[0.0], np.cumsum(0.5 * (beta[1:] + beta[:-1]) * c * np.diff(cyc["time_ramp_s"])
                                                      / circumference)])
    return np.interp(np.asarray(turns, float), turn_at_sample, np.arange(len(g))) - 1


def beta_gamma(cyc: dict, turns, circumference: float | None = None) -> np.ndarray:
    """beta gamma at the given turns: at the monitor's cycle index when the line circumference is known, else at
    cycle index = turn (up to 2.9e-3 off during the ramp of cycle_Z_overshoot_no_wigglers)."""
    if circumference:
        e = np.interp(monitor_index(cyc, turns, circumference), np.arange(len(cyc["energy_ramp_eV"])), cyc["energy_ramp_eV"])
    else:
        e = at(cyc, "energy_ramp_eV", turns)
    gamma = 1 + e / ELECTRON_MASS_EV
    return np.sqrt(gamma ** 2 - 1)


def regions(cyc: dict) -> list[tuple[str, int, int]]:
    """(name, first turn, end turn) of the plateau, ramp, overshoot and flat top, from the energy program:
    the ramp starts when E leaves its initial value, ends when E first reaches its final value; the overshoot
    lasts until E stays at its final value (within REGION_TOL_EV)."""
    e = cyc["energy_ramp_eV"]
    n = len(e)
    up = np.flatnonzero(e > e[0] + REGION_TOL_EV)
    if not len(up):
        return [("plateau", 0, n)]
    i1 = int(up[0])
    reach = np.flatnonzero((np.arange(n) >= i1) & (e >= e[-1] - REGION_TOL_EV))
    i2 = int(reach[0]) if len(reach) else n
    off = np.flatnonzero(np.abs(e - e[-1]) > REGION_TOL_EV)
    i3 = max(i2, int(off[-1]) + 1) if len(off) else i2
    return [r for r in [("plateau", 0, i1), ("ramp", i1, i2), ("overshoot", i2, i3), ("flat top", i3, n)] if r[2] > r[1]]
