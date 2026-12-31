"""Wake over n kick points (KNOWN_ISSUES 46, B46.1).

wake_kick_points: one point is the line end with weight 1; the
weights of n points sum to 1 and follow the lengths. Linearity: n
wake elements with the tables of the kick points at one place give
the kick of one element with the full table, and the local table with
the rest gives the full table, every column, within 1e-12.

    PYTHONPATH=code python tests/test_wake_kicks.py
"""
import sys
from pathlib import Path

import numpy as np
import xpart as xp
import xwakes as xw
from _classes.utilities62 import scaled_wake, wake_kick_points, wake_tables
from _classes.wake_table import COLUMNS, read_wake_table

SCALED = Path(__file__).parent.parent / "code" / "_inputs" / "wake_scaled"
TABLE = SCALED / "heb_wake_rf800_ref.csv"
LOCAL = SCALED / "heb_wake_rf800_ref_rfonly.csv"
N, SIGMA_Z, SLICES, TOL = 20000, 3.943e-3, 1000, 1e-12
KICKS = ("px", "py", "delta")


def bunch():
    """Gaussian bunch with offsets correlated with zeta."""
    rng = np.random.default_rng(1)
    zeta = SIGMA_Z * rng.standard_normal(N)
    return {
        "p0c": 20e9, "mass0": xp.ELECTRON_MASS_EV, "q0": -1, "zeta": zeta,
        "x": 1e-4 * rng.standard_normal(N) + 20e-3 * zeta,
        "y": 2e-5 * rng.standard_normal(N) - 5e-3 * zeta,
        "weight": 1e11 / N}


def kick(tables):
    """Change of px, py, delta through wake elements of the tables."""
    part = xp.Particles(**bunch())
    start = {k: getattr(part, k).copy() for k in KICKS}
    for table in tables:
        wake = xw.WakeFromTable(table, list(COLUMNS))
        wake.configure_for_tracking(
            zeta_range=(-10 * SIGMA_Z, 10 * SIGMA_Z), num_slices=SLICES)
        wake.track(part)
    return {k: getattr(part, k) - start[k] for k in KICKS}


def worst(got, ref):
    """Largest difference over the largest kick, over the planes."""
    return max(np.max(np.abs(got[k] - ref[k])) / np.max(np.abs(ref[k]))
               for k in KICKS)


def main():
    """Run the checks of B46.1; exit 1 on a failure."""
    fails = 0

    def report(ok, text):
        nonlocal fails
        fails += not ok
        print(f"  {'PASS' if ok else 'FAIL'}  {text}")

    s = np.sort(np.r_[0.0, np.random.default_rng(2).uniform(0, 9e4, 500),
                      9.064484e4])
    idx, w = wake_kick_points(s, 1)
    report(idx == [len(s) - 1] and w.tolist() == [1.0],
           "one point: the line end, weight exactly 1")
    for n in (8, 16, 32):
        idx, w = wake_kick_points(s, n)
        at = s[-1] * np.arange(1, n + 1) / n
        ok = (abs(w.sum() - 1) < 1e-15 and np.all(s[idx] >= at)
              and np.all(s[np.array(idx[:-1]) - 1] < at[:-1])
              and np.allclose(w, np.diff(np.r_[0, s[idx]]) / s[-1],
                              rtol=0, atol=1e-16))
        report(ok, f"{n} points: first element at or after k C / n, "
                   f"weights sum to 1 ({w.min():.4f} to {w.max():.4f})")

    full = read_wake_table(TABLE)
    ref = kick([full])
    report(all(np.max(np.abs(ref[k])) > 0 for k in KICKS),
           "reference kick not zero in px, py, delta")
    for n in (8, 32):
        _, w = wake_kick_points(s, n)
        err = worst(kick([scaled_wake(full, [f] * 3) for f in w]), ref)
        report(err < TOL, f"{n} elements of weights w_k against one: "
                          f"{err:.1e}")
    tables = wake_tables(full, read_wake_table(LOCAL))
    err = worst(kick([tables[True], tables[False]]), ref)
    report(err < TOL, f"local and the rest against the full table: "
                      f"{err:.1e}")
    _, w = wake_kick_points(s, 16)
    err = worst(kick([tables[True]] + [scaled_wake(tables[False], [f] * 3)
                                       for f in w]), ref)
    report(err < TOL, f"local and 16 elements of the rest against the "
                      f"full table: {err:.1e}")
    print(f"{fails} failure(s)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
