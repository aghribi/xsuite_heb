"""V23 step 6 benchmark reading (V23_PLAN.md): dipolar wake weighted to
<beta> and applied at the local beta, map against lattice.

Per run: centroid tunes by NAFF of mean_x, mean_y over turns 0 to 1023,
sigma_z averaged over the same turns, and X = e N kappa / (4 pi p0c
beta0) with kappa the dipolar kick factor of the table at that sigma_z:
xfields kicks dpx = e N kappa x_mean / (p0c beta0) (`convolution.py`),
and a thin kick K x moves the tune by -beta K / (4 pi). Per origin,
plane and seed: beta_eff = -dQ/dX by a linear fit over the runs (N 0 is
the run without wake, shared by FIXED and CONTROL).

--reference longitudinal (e10 runs): dQ = Q(all columns) - Q(longitudinal
column only) at each N, fitted through 0. The longitudinal wake loss,
held to the cavities, shifts the tune through the chromatic optics
(KNOWN_ISSUES 35); this reference keeps the dipolar term alone.

Pass, per plane: |beta_eff(lattice) - beta_eff(map)| within 2 combined
seed std. Control (code before the fix, CONTROL): the same difference
must leave its limit. beta_eff against <beta> is reported only.

Usage (from code/, in the simulation environment):
    python bench_wake_beta.py FIXED [CONTROL] [--reference longitudinal]
FIXED and CONTROL hold one folder per run with output_combined.h5.
"""
import argparse
import glob

import h5py
import nafflib
import numpy as np
from scipy.constants import c, e

from _classes.wake_table import beta_avg, read_wake_table

WAKE_FILE = "_inputs/heb_wake_total.csv"
TURNS = slice(0, 1024)
SEEDS = (1, 2, 3)


def read(folder):
    """Origin, seed, X per plane (0 without wake), tunes, N and wake
    columns of a run."""
    with h5py.File(f"{folder}/output_combined.h5", "r") as f:
        inp, b = f["inputs"], f["bunch"]
        assert len(f["turn"]) >= TURNS.stop, folder
        q = np.array([nafflib.tune(v - v.mean()) for v in (
            b[u][TURNS].astype(np.float64) for u in ("mean_x", "mean_y"))])
        x = np.zeros(2)
        if inp["wake"][()]:
            gamma = float(inp["gamma"][()])
            p0c_beta0 = float(inp["Etot"][()]) * (1 - 1 / gamma**2)
            x = (e * float(inp["Np"][()]) * kick_factor(
                float(b["sigma_z"][TURNS].mean()))
                / (4 * np.pi * p0c_beta0))
        cols = (inp["wake_columns"][()].decode() if "wake_columns" in inp
                else "all")
        return (inp["origin"][()].decode(), int(inp["seed"][()]), x, q,
                float(inp["Np"][()]), cols)


def kick_factor(sigma_z):
    """Dipolar kick factors [V/C/m] of a Gaussian bunch: the table is the
    potential of a 0.4 mm Gaussian, so the bunch kernel has variance
    2 sigma^2 - 0.4 mm^2."""
    w = read_wake_table(WAKE_FILE)
    t = w["time"].to_numpy()
    var = (2 * sigma_z**2 - 0.4e-3**2) / c**2
    g = np.exp(-t**2 / (2 * var)) / np.sqrt(2 * np.pi * var)
    return np.array([np.trapezoid(w[k].to_numpy() * g, t)
                     for k in ("dipole_x", "dipole_y")])


def beta_eff(runs):
    """beta_eff [m] per origin: array (seed, plane)."""
    out = {}
    for origin in ("map", "lattice"):
        rows = []
        for seed in SEEDS:
            rs = sorted(((r[2], r[3]) for r in runs if r[0] == origin
                         and r[1] == seed and r[5] == "all"),
                        key=lambda v: v[0][0])
            x = np.array([v[0] for v in rs])
            assert len(x) >= 2 and not x[0].any(), (origin, seed, x)
            q = np.array([v[1] for v in rs])
            rows.append([-np.polyfit(x[:, i], q[:, i], 1)[0]
                         for i in range(2)])
        out[origin] = np.array(rows)
    return out


def beta_eff_long(runs):
    """beta_eff [m] per origin against the longitudinal-only runs:
    array (seed, plane)."""
    out = {}
    for origin in ("map", "lattice"):
        rows = []
        for seed in SEEDS:
            sel = [r for r in runs if r[0] == origin and r[1] == seed
                   and r[2].any()]
            on = {r[4]: r for r in sel if r[5] == "all"}
            ref = {r[4]: r[3] for r in sel if r[5] == "longitudinal"}
            assert on and on.keys() == ref.keys(), (origin, seed)
            x = np.array([on[n][2] for n in sorted(on)])
            dq = np.array([on[n][3] - ref[n] for n in sorted(on)])
            rows.append(-(x * dq).sum(0) / (x**2).sum(0))
        out[origin] = np.array(rows)
    return out


def judge(b):
    """Lattice minus map per plane, limit 2 combined seed std."""
    d = b["lattice"].mean(0) - b["map"].mean(0)
    lim = 2 * np.sqrt(b["lattice"].var(0, ddof=1) / len(SEEDS)
                      + b["map"].var(0, ddof=1) / len(SEEDS))
    return d, lim


def main(fixed, control=None, reference="wake_off"):
    """Judge the runs of FIXED and CONTROL (their N 0 runs are in
    FIXED)."""
    avg = beta_avg(WAKE_FILE)
    fit = beta_eff_long if reference == "longitudinal" else beta_eff
    fix = [read(d) for d in sorted(glob.glob(f"{fixed}/*/"))]
    sets = [("fixed", fix)]
    if control:
        zero = [r for r in fix if not r[2].any()]
        sets.append(("control", zero + [
            read(d) for d in sorted(glob.glob(f"{control}/*/"))]))
    print(f"reference: {reference}")
    ok = True
    for name, runs in sets:
        b = fit(runs)
        d, lim = judge(b)
        for i, u in enumerate("xy"):
            print(f"{name} {u}: beta_eff map {b['map'][:, i].mean():.3f} +- "
                  f"{b['map'][:, i].std(ddof=1):.3f}, lattice "
                  f"{b['lattice'][:, i].mean():.3f} +- "
                  f"{b['lattice'][:, i].std(ddof=1):.3f} m; lattice - map "
                  f"{d[i]:+.3f} (limit {lim[i]:.3f}); <beta> {avg[i]:.3f} m")
        inside = np.abs(d) <= lim
        if name == "fixed":
            ok &= bool(inside.all())
        else:
            ok &= not inside.any()
            print("control", "NOT resolved" if inside.any() else "resolved")
    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("fixed")
    ap.add_argument("control", nargs="?")
    ap.add_argument("--reference", choices=("wake_off", "longitudinal"),
                    default="wake_off")
    a = ap.parse_args()
    main(a.fixed, a.control, a.reference)
