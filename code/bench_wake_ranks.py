"""V23 step 4 benchmark reading (V23_PLAN.md): wake and damper on a
bunch split over MPI ranks.

A, wake: mean_z and sigma_z averaged over turns 1500 to 1999, seeds 1
to 3; pass: 4 ranks minus 1 rank (seed means) within 2 pooled seed std.
Centroid spectra, paired by seed (same turn-0 bunch on 1 and 4 ranks):
FFT of mean_x and mean_y in WINDOWS, each window normalised to unit
power. Test 1 on the power spectra (frequency content), test 2 on the
complex spectra (phase and frequency); p from the sign flips of the
pair differences. Pass: p >= P_MIN for both tests, 4 ranks against 1
rank at N 1e11. Control: the same tests, 1 rank, N 0.9e11 against 1e11.

B, damper: mean_x and mean_y fitted to A exp(-n / tau) cos(2 pi Q n +
phi), turns 0 to 1999; damper rate 1 / tau(on) - 1 / tau(off). Pass,
per plane: 4 ranks minus 1 rank (seed means) within 2 pooled seed std,
and the mean of all runs within 2 pooled std / sqrt(runs) of
-2 / ln(1 - DAMPER_GAIN).

Usage (from code/, in the simulation environment):
    python bench_wake_ranks.py wake DIR
    python bench_wake_ranks.py damper DIR
DIR holds one folder per run with output_combined.h5 and the
metadata.json of its run-state folder.
"""
import glob
import itertools
import json
import sys

import h5py
import nafflib
import numpy as np
from scipy.optimize import curve_fit

from _classes.utilities62 import DAMPER_GAIN

TAIL = slice(1500, 2000)
WINDOWS = (slice(0, 500), slice(500, 1500), slice(1500, 2000))
P_MIN = 0.025   # 0.05 over the two spectral tests
N_RANKS = 1e11
N_CONTROL = 0.9e11


def read(folder):
    """Rank count, seed, intensity, damper flag and bunch series."""
    with open(f"{folder}/metadata.json") as f:
        size = json.load(f)["mpi_size"]
    with h5py.File(f"{folder}/output_combined.h5", "r") as f:
        inp = f["inputs"]
        assert len(f["turn"]) == 2000, folder
        series = {k: f["bunch"][k][()] for k in
                  ("mean_x", "mean_y", "mean_z", "sigma_z")}
        return (size, int(inp["seed"][()]), float(inp["Np"][()]),
                bool(inp["transverse_damper"][()]), series)


def runs(root):
    return [read(d) for d in sorted(glob.glob(f"{root}/*/"))]


def spectra(s):
    """Complex FFT of mean_x, mean_y in WINDOWS, unit power each."""
    out = []
    for u in ("mean_x", "mean_y"):
        for w in WINDOWS:
            v = s[u][w].astype(np.float64)
            f = np.fft.rfft((v - v.mean()) * np.hanning(len(v)))
            out.append(f / np.sqrt(np.sum(np.abs(f) ** 2)))
    return np.concatenate(out)


def sign_flip_p(d):
    """p of sum over bins of |mean|^2 / (var / n) under the sign flips
    of the rows (pairs) of d."""
    n = len(d)

    def stat(x):
        m = x.mean(0)
        v = (np.abs(x - m) ** 2).sum(0) / (n - 1)
        keep = v > 0
        return np.sum(np.abs(m[keep]) ** 2 / (v[keep] / n))

    t0 = stat(d)
    flips = np.array(list(itertools.product((1, -1), repeat=n)))
    return np.mean([stat(d * f[:, None]) >= t0 for f in flips])


def paired(a, b):
    """p of tests 1 and 2 for the seed pairs of run groups a, b."""
    seeds = sorted(set(a) & set(b))
    fa = np.array([spectra(a[k]) for k in seeds])
    fb = np.array([spectra(b[k]) for k in seeds])
    power = sign_flip_p(np.abs(fa) ** 2 - np.abs(fb) ** 2)
    phase = sign_flip_p(fa - fb)
    return len(seeds), power, phase


def wake(root):
    obs = {"mean_z": lambda s: s["mean_z"][TAIL].mean(),
           "sigma_z": lambda s: s["sigma_z"][TAIL].mean()}
    group = {}
    for size, seed, n, _, s in runs(root):
        group.setdefault((size, n), {})[seed] = s
    one, four = group[1, N_RANKS], group[4, N_RANKS]
    ok = True
    for name, f in obs.items():
        a, b = (np.array([f(g[k]) for k in (1, 2, 3)]) for g in (one, four))
        lim = 2 * np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
        d = b.mean() - a.mean()
        ok &= abs(d) <= lim
        print(f"{name:8s} 1 rank {a.mean():+.6e} +- {a.std(ddof=1):.1e}"
              f", 4 ranks {b.mean():+.6e} +- {b.std(ddof=1):.1e}, "
              f"4 - 1 {d:+.2e} (limit {lim:.1e})")
    pairs, power, phase = paired(four, one)
    ok &= pairs == 10 and power >= P_MIN and phase >= P_MIN
    print(f"spectra, 4 ranks against 1 rank, {pairs} pairs: p power "
          f"{power:.3f}, p complex {phase:.3f} (pass >= {P_MIN})")
    pairs, power, phase = paired(group[1, N_CONTROL], one)
    print(f"control, N {N_CONTROL:.1e} against {N_RANKS:.1e}, {pairs} "
          f"pairs: p power {power:.3f}, p complex {phase:.3f} (resolved "
          f"if < {P_MIN})")
    print("PASS" if ok else "FAIL")


def decay(u):
    """1 / tau of a damped oscillation."""
    n = np.arange(len(u))

    def model(n, a, rate, q, phi):
        return a * np.exp(-rate * n) * np.cos(2 * np.pi * q * n + phi)

    p0 = (np.abs(u[:50]).max(), 1e-3, nafflib.tune(u), 0)
    return curve_fit(model, n, u, p0=p0)[0][1]


def damper(root):
    expected = -2 / np.log(1 - DAMPER_GAIN)
    rs = runs(root)
    off = {u: np.mean([decay(s["mean_" + u]) for *_, on, s in rs
                       if not on]) for u in "xy"}
    tau = {}
    for size, _, _, on, s in rs:
        for u in "xy" if on else ():
            tau.setdefault((size, u), []).append(
                1 / (decay(s["mean_" + u]) - off[u]))
    ok = True
    for u in "xy":
        one, four = (np.array(tau[n, u]) for n in (1, 4))
        assert len(one) == len(four) == 3, (u, len(one), len(four))
        pooled = np.sqrt((one.var(ddof=1) + four.var(ddof=1)) / 2)
        d = four.mean() - one.mean()
        e = np.concatenate([one, four]).mean() - expected
        lim_e = 2 * pooled / np.sqrt(6)
        ok &= abs(d) <= 2 * pooled and abs(e) <= lim_e
        print(f"{u}: damper tau 1 rank {one.mean():.3f} +- "
              f"{one.std(ddof=1):.3f}, 4 ranks {four.mean():.3f} +- "
              f"{four.std(ddof=1):.3f} turns; 4 - 1 {d:+.3f} (limit "
              f"{2 * pooled:.3f}); mean - expected {expected:.3f}: "
              f"{e:+.3f} (limit {lim_e:.3f}); radiation only "
              f"{1 / off[u]:.0f} turns")
    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    {"wake": wake, "damper": damper}[sys.argv[1]](sys.argv[2])
