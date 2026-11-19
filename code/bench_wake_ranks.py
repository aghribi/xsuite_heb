"""V23 step 4 benchmark reading (V23_PLAN.md): wake and damper on a
bunch split over MPI ranks.

A, wake: mean_z and sigma_z averaged over turns 1500 to 1999, and the
tune of the largest peak of mean_x and mean_y (NAFF, turns 0 to 1999).
Pass: per observable, 4 ranks minus 1 rank (seed means) within 2
pooled seed std.

B, damper: mean_x and mean_y fitted to A exp(-n / tau) cos(2 pi Q n +
phi), turns 0 to 1999; damper rate 1 / tau(on) - 1 / tau(off). Pass:
damper damping time within 2 fit std of -2 / ln(1 - DAMPER_GAIN), on 1
and 4 ranks, both planes, and 1 and 4 ranks within 2 fit std of each
other.

Usage (from code/, in the simulation environment):
    python bench_wake_ranks.py wake DIR
    python bench_wake_ranks.py damper DIR
DIR holds one folder per run with output_combined.h5 and the
metadata.json of its run-state folder.
"""
import glob
import json
import sys

import h5py
import nafflib
import numpy as np
from scipy.optimize import curve_fit

from _classes.utilities62 import DAMPER_GAIN

TAIL = slice(1500, 2000)


def read(folder):
    """Rank count, seed, damper flag and bunch series of one run."""
    with open(f"{folder}/metadata.json") as f:
        size = json.load(f)["mpi_size"]
    with h5py.File(f"{folder}/output_combined.h5", "r") as f:
        inp = f["inputs"]
        assert len(f["turn"]) == 2000, folder
        series = {k: f["bunch"][k][()] for k in
                  ("mean_x", "mean_y", "mean_z", "sigma_z")}
        return (size, int(inp["seed"][()]),
                bool(inp["transverse_damper"][()]), series)


def runs(root):
    return [read(d) for d in sorted(glob.glob(f"{root}/*/"))]


def wake(root):
    obs = {"mean_z": lambda s: s["mean_z"][TAIL].mean(),
           "sigma_z": lambda s: s["sigma_z"][TAIL].mean(),
           "Q_x": lambda s: nafflib.tune(s["mean_x"] - s["mean_x"].mean()),
           "Q_y": lambda s: nafflib.tune(s["mean_y"] - s["mean_y"].mean())}
    by_size = {}
    for size, seed, _, s in runs(root):
        by_size.setdefault(size, {})[seed] = s
    assert sorted(by_size) == [1, 4], sorted(by_size)
    assert all(sorted(v) == [1, 2, 3] for v in by_size.values())
    ok = True
    for name, f in obs.items():
        one, four = (np.array([f(by_size[n][k]) for k in (1, 2, 3)])
                     for n in (1, 4))
        lim = 2 * np.sqrt((one.var(ddof=1) + four.var(ddof=1)) / 2)
        d = four.mean() - one.mean()
        ok &= abs(d) <= lim
        print(f"{name:8s} 1 rank {one.mean():+.6e} +- {one.std(ddof=1):.1e}"
              f", 4 ranks {four.mean():+.6e} +- {four.std(ddof=1):.1e}, "
              f"4 - 1 {d:+.2e} (limit {lim:.1e})")
    print("PASS" if ok else "FAIL")


def decay(u):
    """1 / tau of a damped oscillation and its fit std."""
    n = np.arange(len(u))
    q = nafflib.tune(u)

    def model(n, a, rate, q, phi):
        return a * np.exp(-rate * n) * np.cos(2 * np.pi * q * n + phi)

    p, cov = curve_fit(model, n, u, p0=(np.abs(u[:50]).max(), 1e-3, q, 0))
    return p[1], np.sqrt(cov[1, 1])


def damper(root):
    expected = -2 / np.log(1 - DAMPER_GAIN)
    rate = {}
    for size, _, on, s in runs(root):
        for u in ("x", "y"):
            rate[on, size, u] = decay(s["mean_" + u])
    ok = True
    for u in ("x", "y"):
        off, s_off = rate[False, 1, u]
        tau = {}
        for size in (1, 4):
            on, s_on = rate[True, size, u]
            r, sr = on - off, np.hypot(s_on, s_off)
            tau[size] = (1 / r, sr / r**2)
            ok &= abs(tau[size][0] - expected) <= 2 * tau[size][1]
            print(f"{u}: {size} rank(s) damper tau {tau[size][0]:.1f} +- "
                  f"{tau[size][1]:.1f} turns (expected {expected:.1f}; "
                  f"radiation-only rate {off:.2e} /turn)")
        d = tau[4][0] - tau[1][0]
        lim = 2 * np.hypot(tau[1][1], tau[4][1])
        ok &= abs(d) <= lim
        print(f"{u}: 4 - 1 ranks {d:+.2f} turns (limit {lim:.1f})")
    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    {"wake": wake, "damper": damper}[sys.argv[1]](sys.argv[2])
