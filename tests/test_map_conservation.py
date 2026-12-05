"""Map against lattice on the toy ring, M-cuts 1 and 8: closed
orbit, Qs, damping times and equilibrium emittances (V23_PLAN.md, map
correction hunt). No tracking: the run code's setup runs, _track is
replaced by the analysis.

Map side: closed orbit by Newton on the one-turn map, Qs and damping
from the eigenvalues of the one-turn Jacobian (finite differences),
equilibrium from per-element Jacobians and noise covariances (discrete
Lyapunov), normal-mode emittances through the lattice W at the start.
Lattice side: 6d twiss with mean radiation, as the run code.

Tolerances: orbit, Qs and damping as written in the plan before the
results; emittances within the lattice's own spread between its two
equilibrium methods (kick_as_co and full), per plane.

Run from code/: python ../tests/test_map_conservation.py
"""
import os
import sys
import tempfile

import numpy as np
import xobjects as xo
import xtrack as xt
from scipy.linalg import solve_discrete_lyapunov

sys.path.insert(0, ".")
import run_simulation  # noqa: E402 (code/ on sys.path first)
from _classes import utilities62  # noqa: E402 (same)
from _classes.map_dispersion import DispersionShift  # noqa: E402 (same)
from _classes.map_linear import SegmentLinear  # noqa: E402 (same)
from _classes.quad_radiation import QuadRadiationLoss  # noqa: E402 (same)

COORDS = ("x", "px", "y", "py", "zeta", "delta")
# Central differences; steps on the plateau of the toy 11-segment map
# (tau_x within 0.02 turn from 1e2 to 1e3 times these; 1e-9 m in x is
# in round-off, 1.7 turns off)
H = 300 * np.array([1e-9, 1e-11, 1e-9, 1e-11, 1e-8, 1e-8])
CUTS = ("", ":".join(f"qf_entry.{i}"  # M-cuts 1 and 8
                     for i in (11, 24, 37, 50, 63, 76, 85)))
TOL_ORBIT, TOL_QS, TOL_TAU = 0.5e-6, 5e-7, 0.1


def one_turn(line, v):
    p = line.build_particles(**dict(zip(COORDS, v.T)))
    line.track(p)
    o = np.argsort(p.particle_id)
    return np.array([getattr(p, c)[o] for c in COORDS]).T


def jacobian(line, v):
    out = one_turn(line, np.vstack([v, v + np.diag(H), v - np.diag(H)]))
    return out[0], ((out[1:7] - out[7:]) / (2 * H[:, None])).T


def noise_off(line):
    """Noise flags off for the Jacobians (the matrices are kept)."""
    for e in line.elements:
        if isinstance(e, xt.LineSegmentMap):
            e.uncorrelated_gauss_noise = e.correlated_gauss_noise = 0


def linear(line):
    """Closed orbit, Qs and amplitude damping times in turns."""
    v = np.zeros(6)
    for _ in range(20):
        out, jac = jacobian(line, v)
        step = np.linalg.solve(jac - np.eye(6), out - v)
        v = v - step
        if abs(step[4]) < 1e-12:
            break
    lam, vec = np.linalg.eig(jac)
    lx, ly, lz = (lam[np.argmax(np.abs(vec[i:i + 2]).sum(0))]
                  for i in (0, 2, 4))
    return v, abs(np.angle(lz)) / (2 * np.pi), [
        -1 / np.log(abs(m)) for m in (lx, ly, lz)]


def equilibrium(line, v, w0):
    """Normal-mode emittances at the line start."""
    m, d = np.eye(6), np.zeros((6, 6))
    for e in line.elements:
        sub = xt.Line(elements=[e.copy()])
        sub.particle_ref = line.particle_ref.copy()
        sub.build_tracker()
        v, jac = jacobian(sub, v)
        m, d = jac @ m, jac @ d @ jac.T
        if isinstance(e, xt.LineSegmentMap):
            # The kernel adds the noise before the exit dispersion
            g = np.array(e.gauss_noise_matrix)
            j = np.eye(6)
            for row, f in ((0, "dx"), (1, "dpx"), (2, "dy"), (3, "dpy")):
                j[row, 5] = getattr(e, f)[1]
            d = d + j @ g @ g.T @ j.T
    wi = np.linalg.inv(w0)
    s = wi @ solve_discrete_lyapunov(m, d) @ wi.T
    return np.array([(s[i, i] + s[i + 1, i + 1]) / 2 for i in (0, 4)])


def check(sim):
    lt = xt.Line.from_dict(sim.line.to_dict(),
                           classes=(QuadRadiationLoss, DispersionShift,
                                    SegmentLinear))
    lt.particle_ref = sim.line.particle_ref.copy()
    lt.build_tracker(_context=xo.ContextCpu())
    lt.configure_radiation(model="mean")
    tw = lt.twiss(method="6d", eneloss_and_damping=True)
    full = lt.twiss(method="6d", eneloss_and_damping=True,
                    radiation_method="full")
    line = sim.line_map
    noise_off(line)
    v, qs, tau = linear(line)
    eq = equilibrium(line, v, tw.W_matrix[0])
    ref = np.array([tw.eq_gemitt_x, tw.eq_gemitt_zeta])
    tol_eq = np.abs(np.array([full.eq_gemitt_x, full.eq_gemitt_zeta])
                    / ref - 1)
    err = {"orbit": v[4] - tw.zeta[0], "qs": qs - tw.qs,
           "tau": np.array(tau) - 1 / tw.damping_constants_turns,
           "eq": eq / ref - 1}
    print(f"   {len(sim.map_segments)} segments: " + ", ".join(
        f"{k} " + " ".join(f"{x:+.2e}" for x in np.atleast_1d(e))
        for k, e in err.items()) + f", eq tolerance {tol_eq}")
    assert abs(err["orbit"]) < TOL_ORBIT, err
    assert abs(err["qs"]) < TOL_QS, err
    assert np.all(np.abs(err["tau"]) < TOL_TAU), err
    assert np.all(np.abs(err["eq"]) < tol_eq), err
    return float("inf")  # run_simulation compares it with n_turns


def main():
    utilities62._collective_._track = lambda self, *a, **k: check(self)
    for cuts in CUTS:
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["XSH_RUN_STATE"] = os.environ["XSH_RESULTS"] = tmp
            sys.argv = [
                "run_simulation.py", "--mode", "toy",
                "--optics_file", "_inputs/toy_ring.json",
                "--param_file", "_inputs/toy_parameter_table.json",
                "--wake", "0", "--ibs", "0", "--damper", "0",
                "--moments", "0", "--compute_tunes", "0",
                "--chromaticity", "1", "--bunch", "matched", "--seed", "1",
                "--kernel", "cpu", "--gaussian_noise", "1",
                "--origin", "map", "--turns", "10", "--particles", "1000",
                f"--map_cuts={cuts}"]
            # main() catches the check's AssertionError, returns 1
            if run_simulation.main():
                sys.exit(f"map conservation: failed at map_cuts={cuts!r}")
    print("map conservation: ok")


if __name__ == "__main__":
    main()
