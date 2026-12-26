"""Equilibrium start with the wake (KNOWN_ISSUES 44, V23_PLAN B44a).

Booster injection parameters (mode z) and the 0.2 mm production wake
table. Checks: without wake the rms is the RF-matched sigma_z0 and the
mean is the nonlinear-RF shift k tan(a) sigma_z0^2 / 2 (derived); with
the wake the Green function convolution equals a full pass of the
wake element, the stationary energy balance <V sin(lag - k z) - U0> =
U_w holds, and the iteration converges up to 5e11; the solution does
not depend on the sign of the charge; a sampled bunch reproduces the
density and loses U_w in one pass of the wake element at the run
window and slice count.

    PYTHONPATH=code python tests/test_haissinski.py
"""
import json
import sys
import time

import numpy as np
import xtrack as xt
from _classes import haissinski
from _classes.wake_table import read_wake_table
from scipy.constants import c as C_LIGHT
from scipy.signal import fftconvolve
from scipy.special import ndtr

N_P, N_SAMPLE = 1e11, 1_000_000
TABLE = "code/_inputs/wake_scaled/heb_wake_rf800_ref_rw0.2.csv"
WINDOW, SLICES = 10.0, 2000        # run window (sigma_z0) and slices

with open("code/_inputs/Booster_parameter_table.json") as f:
    p = json.load(f)["z"]
V, U0 = p["RF_VOLTAGE_INJECTION"], p["ENERGY_LOSS_SR_INJECTION"]
F_RF, SZ0 = p["RF_FREQUENCY"], p["BUNCH_LENGTH_INJECTION"]
K = 2 * np.pi * F_RF / C_LIGHT
A = np.arcsin(U0 / V)
LAG = 180 - np.rad2deg(A)
WAKE = read_wake_table(TABLE)[["time", "longitudinal"]]


def ref(q0):
    return xt.Particles(p0c=p["ENERGY_INJECTION"],
                        mass0=xt.ELECTRON_MASS_EV, q0=q0)


def moments(z, lam):
    w = lam / lam.sum()
    m = (z * w).sum()
    return m, np.sqrt(((z - m) ** 2 * w).sum())


failures = []


def check(name, value, target, tol):
    ok = abs(value - target) <= tol
    print(f"{'ok  ' if ok else 'FAIL'} {name}: {value:.6g} "
          f"(target {target:.6g}, tol {tol:.3g})")
    if not ok:
        failures.append(name)


z, lam = haissinski.solve(0, None, ref(-1), V, U0, F_RF, LAG, SZ0)
m, s = moments(z, lam)
check("no wake rms / sigma_z0", s / SZ0, 1.0, 5e-3)
check("no wake mean [um]", m * 1e6, K * np.tan(A) * SZ0**2 / 2 * 1e6,
      0.05 * K * np.tan(A) * SZ0**2 / 2 * 1e6)

t0 = time.time()
z, lam = haissinski.solve(N_P, WAKE, ref(-1), V, U0, F_RF, LAG, SZ0)
print(f"     solve 1e11: {time.time() - t0:.3f} s")
dz = z[1] - z[0]
lam_n = lam / (lam.sum() * dz)
de = haissinski.wake_energy_change(z, lam_n, N_P, WAKE, ref(-1))
conv = fftconvolve(N_P * lam_n * dz, haissinski.green(z, WAKE, ref(-1)))
check("Green function against a full pass",
      np.abs(conv[z.size - 1:2 * z.size - 1] - de).max()
      / np.abs(de).max(), 0.0, 1e-9)
u_w = -(de * lam_n).sum() * dz
balance = ((V * np.sin(np.deg2rad(LAG) - K * z) - U0) * lam_n).sum() * dz
check("energy balance / U_w", balance / u_w, 1.0, 1e-4)
m, s = moments(z, lam)
print(f"     1e11: mean {m * 1e3:.3f} mm, rms {s * 1e3:.3f} mm, U_w "
      f"{u_w / 1e6:.3f} MeV")

z5, lam5 = haissinski.solve(5e11, WAKE, ref(-1), V, U0, F_RF, LAG, SZ0)
print(f"     5e11: mean {moments(z5, lam5)[0] * 1e3:.3f} mm, rms "
      f"{moments(z5, lam5)[1] * 1e3:.3f} mm (converged)")

_, lam_pos = haissinski.solve(N_P, WAKE, ref(1), V, U0, F_RF, LAG, SZ0)
check("charge sign, max |d lambda| / max lambda",
      np.abs(lam_pos - lam).max() / lam.max(), 0.0, 1e-9)

rng = np.random.default_rng(1)
zz = haissinski.sample(z, lam, ndtr(rng.standard_normal(N_SAMPLE)))
check("sampled mean [mm]", zz.mean() * 1e3, m * 1e3,
      3 * s / np.sqrt(N_SAMPLE) * 1e3)
check("sampled rms [mm]", zz.std() * 1e3, s * 1e3,
      3 * s / np.sqrt(2 * N_SAMPLE) * 1e3)

wf = haissinski.xw.WakeFromTable(WAKE, ["longitudinal"])
wf.configure_for_tracking(zeta_range=(-WINDOW * SZ0, WINDOW * SZ0),
                          num_slices=SLICES)
part = xt.Particles(p0c=p["ENERGY_INJECTION"], mass0=xt.ELECTRON_MASS_EV,
                    q0=-1, zeta=zz, weight=N_P / N_SAMPLE)
e0 = part.energy.copy()
wf.track(part)
check("sampled one-pass loss / U_w", -(part.energy - e0).mean() / u_w,
      1.0, 5e-3)

print("PASS" if not failures else f"FAIL: {failures}")
sys.exit(bool(failures))
