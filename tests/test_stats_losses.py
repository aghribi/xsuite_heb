"""Bunch statistics with lost particles, over two ranks (V23 step 9, B9b).

_compute_statistics on monitor-shaped arrays per rank, with state 0
for 30 % of the particles on one rank from turn 10, then
_combine_statistics, against numpy on the alive particles pooled;
f_out_window, the fraction outside the wake window (KNOWN_ISSUES 42);
no per-particle tune for a lost particle (KNOWN_ISSUES 48).

    PYTHONPATH=code python tests/test_stats_losses.py
"""
import sys
from types import SimpleNamespace

import nafflib as nl
import numpy as np
from _classes.utilities62 import _collective_

TURNS, N, LOST_FROM, TOL = 40, 4000, 10, 1e-12
BETA_S, ORDER = 3.9, 4
CUTS = (-6e-3, 8e-3)   # wake window, cuts inside the bunch tails
KEYS = ("x", "px", "y", "py", "zeta", "delta")


def rank_monitor(rng, lost_fraction):
    """Correlated 6d coordinates per turn; lost rows zero, state 0."""
    scale = np.array([1e-4, 1e-5, 2e-5, 1e-6, 4e-3, 1e-3])
    mix = np.eye(6) + 0.3 * rng.standard_normal((6, 6))
    u = np.einsum("ij,njt->nit", mix, rng.standard_normal((N, 6, TURNS)))
    u = u * scale[None, :, None] + 0.1 * scale[None, :, None]
    state = np.ones((N, TURNS), dtype=np.int64)
    state[: int(lost_fraction * N), LOST_FROM:] = 0
    u *= state[:, None, :]
    mon = {k: u[:, i, :] for i, k in enumerate(KEYS)}
    ones = np.ones((N, TURNS))
    return SimpleNamespace(**mon, state=state, beta0=ones, gamma0=ones)


def reference(mons):
    """Moments of the alive particles of all ranks, per turn."""
    ref = {k: [] for k in ("mean_x", "sigma_x", "sigma_z", "sigma_e",
                           "emit_x", "emit_y", "emit_s", "mom_x", "mom_y",
                           "f_out_window")}
    for t in range(TURNS):
        a = {k: np.concatenate([getattr(m, k)[m.state[:, t] > 0, t]
                                for m in mons]) for k in KEYS}
        cov = lambda p, q: np.mean(p * q) - np.mean(p) * np.mean(q)
        ref["mean_x"].append(np.mean(a["x"]))
        ref["sigma_x"].append(np.std(a["x"]))
        ref["sigma_z"].append(np.std(a["zeta"]))
        ref["sigma_e"].append(np.std(a["delta"]))
        for p, q, e in (("x", "px", "emit_x"), ("y", "py", "emit_y")):
            ref[e].append(np.sqrt(cov(a[p], a[p]) * cov(a[q], a[q])
                                  - cov(a[p], a[q]) ** 2))
        ref["emit_s"].append(0.5 * (np.var(a["zeta"]) / BETA_S
                                    + BETA_S * np.var(a["delta"])))
        ref["f_out_window"].append(np.mean((a["zeta"] < CUTS[0])
                                           | (a["zeta"] > CUTS[1])))
        for p in ("x", "y"):
            # per-rank centring of z, as the code (one rank's <z>)
            rows = []
            for m in mons:
                live = m.state[:, t] > 0
                z = m.zeta[live, t] - m.zeta[live, t].mean()
                rows.append((live.sum(), [np.sum(getattr(m, p)[live, t] * z ** i)
                                          for i in range(ORDER + 1)]))
            n = sum(r[0] for r in rows)
            ref[f"mom_{p}"].append(np.sum([r[1] for r in rows], axis=0) / n)
    return {k: np.array(v) for k, v in ref.items()}


def main():
    rng = np.random.default_rng(1)
    mons = [rank_monitor(rng, 0.3), rank_monitor(rng, 0.0)]
    sim = object.__new__(_collective_)
    sim.__dict__.update(beta_s=BETA_S, gamma=1.0, compute_tunes=False,
                        compute_moments=True, max_mom_order=ORDER,
                        initial_cut_tail_z=CUTS[0], initial_cut_head_z=CUTS[1])
    got = sim._combine_statistics([sim._compute_statistics(m, TURNS) for m in mons])
    ref = reference(mons)
    fails = 0
    for k, r in ref.items():
        err = np.max(np.abs(got[k] - r) / np.maximum(np.abs(r), 1e-300))
        fails += not err < TOL
        print(f"  {'PASS' if err < TOL else 'FAIL'}  {k:8s} max rel diff {err:.1e}")
    alive = 2 * N - int(0.3 * N)
    ok = got["n_alive"][0] == 2 * N and np.all(got["n_alive"][LOST_FROM:] == alive)
    fails += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  n_alive  {got['n_alive'][[0, -1]]}")
    # per-particle tunes: none for a particle lost in the chunk
    sim.__dict__.update(compute_tunes=True, seed=1)
    tunes = sim._compute_statistics(mons[0], TURNS)
    picked = np.random.default_rng(seed=1).choice(N, size=1000, replace=False)
    lost = picked < int(0.3 * N)
    ok = True
    for q, k in (("qx", "x"), ("qy", "y")):
        naff = np.array([np.abs(nl.get_tune(getattr(mons[0], k)[i]))
                         for i in picked[~lost]])
        ok &= bool(np.all(np.isnan(tunes[q][lost])) and np.array_equal(
            tunes[q][~lost, 0], naff, equal_nan=True))
    fails += not ok
    print(f"  {'PASS' if ok else 'FAIL'}  tunes    NaN for the "
          f"{lost.sum()} lost of {lost.size} sampled, NAFF for the rest")
    print(f"{fails} failure(s)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
