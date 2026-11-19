"""V23 step 4 benchmark reading (V23_PLAN.md): wake and damper on a
bunch split over MPI ranks.

A, wake: mean_z and sigma_z averaged over turns 1500 to 1999; pass:
4 ranks minus 1 rank (seed means) within 2 pooled seed std. Centroid
spectra: |FFT| of mean_x and mean_y (Hann) in the windows WINDOWS;
pass: at most SPECTRUM_OUT of the bins with 4 ranks minus 1 rank
(seed means) outside 2 pooled seed std.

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
import json
import sys

import h5py
import nafflib
import numpy as np
from scipy.optimize import curve_fit

from _classes.utilities62 import DAMPER_GAIN

TAIL = slice(1500, 2000)
WINDOWS = (slice(0, 500), slice(500, 1500), slice(1500, 2000))
SPECTRUM_OUT = 0.05   # 2 std leaves about 5 % of the bins outside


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
           "sigma_z": lambda s: s["sigma_z"][TAIL].mean()}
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
    for u in ("mean_x", "mean_y"):
        for w in WINDOWS:
            one, four = (np.array([spectrum(by_size[n][k][u][w])
                                   for k in (1, 2, 3)]) for n in (1, 4))
            lim = 2 * np.sqrt((one.var(0, ddof=1)
                               + four.var(0, ddof=1)) / 2)
            out = np.mean(np.abs(four.mean(0) - one.mean(0)) > lim)
            ok &= out <= SPECTRUM_OUT
            print(f"{u} turns {w.start}-{w.stop - 1}: {out:.1%} of "
                  f"{one.shape[1]} bins outside 2 pooled seed std "
                  f"(limit {SPECTRUM_OUT:.0%})")
    print("PASS" if ok else "FAIL")


def spectrum(u):
    """|FFT| of a centroid window, mean removed, Hann window."""
    u = u.astype(np.float64)
    return np.abs(np.fft.rfft((u - u.mean()) * np.hanning(len(u))))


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
    off = {u: np.mean([decay(s["mean_" + u]) for _, _, on, s in rs
                       if not on]) for u in "xy"}
    tau = {}
    for size, _, on, s in rs:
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
