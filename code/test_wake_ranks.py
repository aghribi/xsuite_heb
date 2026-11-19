"""KNOWN_ISSUES 9: wake and damper kicks on a bunch split over MPI ranks
against the same bunch on one rank.

Each rank takes every size-th particle of one Gaussian bunch. Rank 0
also tracks the whole bunch with COMM_SELF. The kicks (change of px,
py, delta over a few turns of a one-turn map, a resonator wake and the
damper) are gathered by particle id and compared. Pass: the largest
difference over the rms kick is below 1e-9 with the rank sums; the
plain xwakes elements are printed for comparison.

Usage (from code/): mpirun -n 4 python test_wake_ranks.py
"""
import numpy as np
import xtrack as xt
import xwakes as xw
from mpi4py import MPI

from _classes.wake_ranks import BunchDamper, sum_slices_over_ranks

N_BUNCH = 1e11
N_PART = 20_000
TURNS = 5
ZETA_RANGE = (-0.03, 0.03)
NUM_SLICES = 100
GAIN = 0.05
P0C = 20e9


def bunch(ids):
    """Particles ids of one Gaussian bunch (seed 1)."""
    g = np.random.default_rng(1).standard_normal((6, N_PART))[:, ids]
    return xt.Particles(
        mass0=xt.ELECTRON_MASS_EV, p0c=P0C,
        x=1e-4 * g[0], px=1e-5 * g[1], y=1e-5 * g[2], py=1e-6 * g[3],
        zeta=4e-3 * g[4], delta=1e-3 * g[5],
        weight=N_BUNCH / N_PART, particle_id=ids)


def line(comm):
    """Map, resonator wake and damper; comm None: plain xwakes."""
    wake = xw.WakeResonator(kind=["longitudinal", "dipolar_x", "dipolar_y"],
                            r=1e8, q=1, f_r=2e9)
    wake.configure_for_tracking(zeta_range=ZETA_RANGE,
                                num_slices=NUM_SLICES)
    kw = {"gain_x": GAIN, "gain_y": GAIN, "zeta_range": ZETA_RANGE,
          "num_slices": NUM_SLICES}
    if comm is None:
        damper = xw.TransverseDamper(**kw)
    else:
        sum_slices_over_ranks(wake._wake_tracker.slicer, comm)
        damper = BunchDamper(comm, **kw)
    ring = xt.LineSegmentMap(length=90e3, qx=0.225, qy=0.29, betx=50,
                             bety=50, qs=0.03, bets=1.0,
                             longitudinal_mode="linear_fixed_qs")
    ln = xt.Line(elements=[ring, wake, damper])
    ln.build_tracker()
    return ln


def kicks(comm, ids):
    p = bunch(ids)
    p0 = {u: getattr(p, u).copy() for u in ("px", "py", "delta")}
    line(comm).track(p, num_turns=TURNS)
    order = np.argsort(p.particle_id)
    return ids, np.array([getattr(p, u)[order] - p0[u][order]
                          for u in ("px", "py", "delta")])


def main():
    comm = MPI.COMM_WORLD
    rank, size = comm.Get_rank(), comm.Get_size()
    ids = np.arange(rank, N_PART, size)
    split = {}
    for name, c in (("rank sums", comm), ("plain xwakes", None)):
        got = comm.gather(kicks(c, ids), root=0)
        if rank == 0:
            k = np.zeros((3, N_PART))
            for i, d in got:
                k[:, i] = d
            split[name] = k
    if rank != 0:
        return
    _, ref = kicks(MPI.COMM_SELF, np.arange(N_PART))
    ok = True
    for name, k in split.items():
        err = max(np.abs(k[j] - ref[j]).max() / ref[j].std()
                  for j in range(3))
        print(f"{size} ranks, {name}: max |kick - 1-rank kick| / rms "
              f"{err:.2e}")
        ok &= err < 1e-9 or name == "plain xwakes"
    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    main()
