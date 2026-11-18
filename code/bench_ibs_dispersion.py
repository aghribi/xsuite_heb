"""V23 step 3 check of the betatron-preserving IBS delta kick
(V23_PLAN.md, "Dispersion-independent IBS kick").

One-turn map with the optics of the kick point, linear longitudinal
motion, no radiation, one IBS kick per turn. The bunch starts at the
IBS and SR steady state of xtrack, where the IBS rates are of the
order of the SR damping rates. Kick points P0 (rule B,
dispersion-free) and P1 (the v22 point); correction off and on;
formalisms nagaitsev and kinetic; seeds 1 to 3.

Usage (from code/):
    python bench_ibs_dispersion.py OUT.parquet           # run
    python bench_ibs_dispersion.py --read OUT.parquet    # pass criteria
    python bench_ibs_dispersion.py --diag OUT.parquet    # H1, H2
"""
import copy
import sys
import numpy as np
import pandas as pd
import xtrack as xt
from _classes.ibs_kicks import make_kick

LATTICE = "_inputs/heb_ring_z_v261.json"
POINTS = {"P0": "drift_mb_dis_ss_b.a1.302..3",
          "P1": "mb_dis_exp_a.a1.001..2",
          "P2": "mqd1_half_a.a6.012..exit_map"}   # Dx 9.3 cm, Dpx ~ 0
COUPLING = 0.002   # parameter table
N_BUNCH = 1e11
N_PART = 200_000
TURNS = 5000
UPDATE_EVERY = 50
RECORD_EVERY = 10
N_SLICES_IBS = 50   # utilities62 default
OPTICS = ("betx", "bety", "alfx", "alfy", "dx", "dpx", "dy", "dpy")


def sliced_line():
    """V26.1 lattice sliced as in utilities62 (_set_line)."""
    line = xt.Line.from_json(LATTICE)
    line.slice_thick_elements(slicing_strategies=[
        xt.Strategy(slicing=xt.Teapot(2)),
        xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Bend),
        xt.Strategy(slicing=xt.Teapot(5), element_type=xt.Quadrupole),
        xt.Strategy(slicing=xt.Teapot(3), element_type=xt.Sextupole),
    ])
    line.build_tracker()
    return line


def steady_state(line):
    """IBS and SR steady state of the bunch (xtrack, Nagaitsev)."""
    rad = line.copy()
    rad.build_tracker()
    rad.configure_radiation(model="mean")
    tw = rad.twiss(method="6d", eneloss_and_damping=True)
    ss = tw.get_ibs_and_synrad_emittance_evolution(
        formalism="Nagaitsev", total_beam_intensity=N_BUNCH,
        gemitt_x=tw.eq_gemitt_x, gemitt_y=COUPLING * tw.eq_gemitt_x,
        gemitt_zeta=tw.eq_gemitt_zeta, emittance_coupling_factor=COUPLING,
        verbose=False)
    return dict(ex=ss.gemitt_x[-1], ey=ss.gemitt_y[-1],
                ez=ss.gemitt_zeta[-1], qs=tw.qs, bets=tw.bets0,
                kx_ss=ss.Kx[-1])


def emittance(u, pu, d_u, d_pu, delta):
    """rms emittance of the betatron part of (u, pu)."""
    ub, pb = u - d_u * delta, pu - d_pu * delta
    ub, pb = ub - ub.mean(), pb - pb.mean()
    return float(np.sqrt(np.mean(ub**2) * np.mean(pb**2)
                         - np.mean(ub * pb)**2))


def kick_at(line, point, formalism):
    """IBS kick configured at a point, its optics there, its Twiss."""
    lk = line.copy()
    kick = make_kick(formalism, N_SLICES_IBS, None)
    lk.configure_radiation(model=None)
    lk.configure_intrabeam_scattering(
        element=kick, name="ibskick",
        index=lk.element_names.index(POINTS[point]),
        update_every=UPDATE_EVERY)
    tw = kick._twiss
    o = {k: float(tw[k, "ibskick"]) for k in OPTICS}
    return kick, o, tw


def bunch(ref, eq, o, seed):
    """Gaussian bunch matched to the optics o at the emittances eq."""
    g = np.random.default_rng(seed).standard_normal((6, N_PART))
    delta = np.sqrt(eq["ez"] / eq["bets"]) * g[5]
    coord = {}
    for u, e, k in (("x", eq["ex"], 0), ("y", eq["ey"], 2)):
        b, a = o["bet" + u], o["alf" + u]
        w = np.sqrt(e * b) * g[k]
        coord[u] = w + o["d" + u] * delta
        coord["p" + u] = (-a / b * w + np.sqrt(e / b) * g[k + 1]
                          + o["dp" + u] * delta)
    return xt.Particles(
        p0c=ref.p0c[0], mass0=ref.mass0, q0=ref.q0,
        zeta=np.sqrt(eq["ez"] * eq["bets"]) * g[4], delta=delta,
        weight=N_BUNCH / N_PART, **coord)


def correction_error(kick, o, p):
    """Corrected minus uncorrected kick, same random numbers, against
    (Dx, Dpx, Dy, Dpy) d(delta); largest error over the rms of the
    coordinate."""
    rng = np.random.default_rng(0)
    out = []
    for corrected in (False, True):
        q = p.copy()
        kick.rng, kick.betatron_delta_kick = copy.deepcopy(rng), corrected
        kick.track(q)
        out.append(q)
    d_delta = out[1].delta - p.delta
    return max(np.abs(getattr(out[1], u) - getattr(out[0], u)
                      - o[d] * d_delta).max() / getattr(p, u).std()
               for u, d in (("x", "dx"), ("px", "dpx"), ("y", "dy"),
                            ("py", "dpy")))


def run(kick, o, ring, p, corrected, seed):
    """Track TURNS turns of map then kick; emittances every few turns."""
    err = correction_error(kick, o, p)
    kick.rng = np.random.default_rng(np.random.SeedSequence([seed, 0, 1]))
    kick.betatron_delta_kick = corrected
    rows, dd2 = [], 0.0
    for turn in range(TURNS):
        p.at_turn[:] = turn   # xfields recomputes rates on at_turn
        ring.track(p)
        d0 = p.delta.copy()
        kick.track(p)
        dd2 += float(np.mean((p.delta - d0)**2))   # delta is a linked array
        if turn % RECORD_EVERY == 0 or turn == TURNS - 1:
            rows.append(dict(
                turn=turn, dd2_sum=dd2,
                ex=emittance(p.x, p.px, o["dx"], o["dpx"], p.delta),
                ey=emittance(p.y, p.py, o["dy"], o["dpy"], p.delta),
                sigma_delta=float(p.delta.std())))
    return pd.DataFrame(rows).assign(betatron_err=err)


CASES = [(f, pt, c) for f in ("nagaitsev", "kinetic")
         for pt in ("P0", "P1") for c in (False, True)]
# H1: nagaitsev, rates frozen at turn 0; H2: kinetic at P2 (V23_PLAN.md)
DIAG = [("nagaitsev", "P0", True), ("nagaitsev", "P1", False),
        ("kinetic", "P0", True), ("kinetic", "P2", True)]


def main(out, cases=CASES):
    line = sliced_line()
    eq = steady_state(line)
    print("steady state", {k: f"{v:.4e}" for k, v in eq.items()})
    frames = []
    for formalism in dict.fromkeys(f for f, _, _ in cases):
        for point in dict.fromkeys(pt for f, pt, _ in cases
                                   if f == formalism):
            kick, o, tw = kick_at(line, point, formalism)
            hx = ((1 + o["alfx"]**2) / o["betx"] * o["dx"]**2
                  + 2 * o["alfx"] * o["dx"] * o["dpx"]
                  + o["betx"] * o["dpx"]**2)
            ring = xt.LineSegmentMap(
                length=tw.circumference, qx=tw.qx, qy=tw.qy,
                longitudinal_mode="linear_fixed_qs", qs=eq["qs"],
                bets=eq["bets"], **o)
            for corrected in (c for f, pt, c in cases
                              if (f, pt) == (formalism, point)):
                for seed in (1, 2, 3):
                    p = bunch(line.particle_ref, eq, o, seed)
                    df = run(kick, o, ring, p, corrected, seed).assign(
                        point=point, formalism=formalism,
                        corrected=corrected, seed=seed, hx=hx,
                        t_rev=tw.T_rev0, kx_ss=eq["kx_ss"])
                    frames.append(df)
                    c = ["ex", "ey", "sigma_delta"]
                    g = df[c].iloc[-1] / df[c].iloc[0]
                    print(f"{formalism} {point} corr={corrected} seed={seed}"
                          f" ex {g.ex:.5f} ey {g.ey:.5f}"
                          f" sd {g.sigma_delta:.5f}"
                          f" err {df.betatron_err.iloc[0]:.1e}", flush=True)
    pd.concat(frames).to_parquet(out)


def judge(df):
    """Pass criteria (b) to (d) of the plan; growth = end - start."""
    def growth(g):
        return pd.Series({c: g[c].iloc[-1] - g[c].iloc[0]
                          for c in ("ex", "ey", "sigma_delta")}
                         | {"pred": g.hx.iloc[0] * g.dd2_sum.iloc[-1] / 2,
                            "rate": (g.ex.iloc[-1] / g.ex.iloc[0] - 1)
                            / (g.turn.iloc[-1] * g.t_rev.iloc[0])
                            / (2 * g.kx_ss.iloc[0]),
                            "err": g.betatron_err.iloc[0]})
    keys = ["formalism", "point", "corrected", "seed"]
    gr = df.groupby(keys).apply(growth).reset_index()
    ok = True
    for f, g in gr.groupby("formalism"):
        case = {k: c.sort_values("seed")
                for k, c in g.groupby(["point", "corrected"])}
        ref = case[("P0", True)]
        print(f"{f}: max correction error {g.err.max():.1e}; "
              f"emit_x growth / (2 Kx t) {g.rate.mean():.3f}")
        ok &= g.err.max() <= 1e-12
        for c in ("ex", "ey", "sigma_delta"):
            for k in (("P0", False), ("P1", True), ("P1", False)):
                a = case[k][c].to_numpy()
                b = ref[c].to_numpy()
                lim = 2 * np.sqrt((a.std(ddof=1)**2 + b.std(ddof=1)**2) / 2)
                d = a.mean() - b.mean()
                judged = not (c == "ex" and k == ("P1", False))
                ok &= (abs(d) <= lim) or not judged
                print(f"  {c:11s} {k[0]} corr={k[1]!s:5s} - P0 corr: "
                      f"{d:+.3e} (limit {lim:.1e})"
                      f"{'' if judged else ' (not judged, see excess)'}")
        e = (case[("P1", False)].ex.to_numpy() - ref.ex.to_numpy())
        pred = case[("P1", False)].pred.to_numpy()
        lim = 2 * e.std(ddof=1)
        ok &= abs(e.mean() - pred.mean()) <= lim
        print(f"  excess P1 uncorrected: {e.mean():.3e} +- {e.std(ddof=1):.1e}"
              f", predicted Hx sum(d_delta^2) / 2 = {pred.mean():.3e}")
    print("PASS" if ok else "FAIL")


if __name__ == "__main__":
    if sys.argv[1] == "--read":
        judge(pd.read_parquet(sys.argv[2]))
    elif sys.argv[1] == "--diag":
        UPDATE_EVERY = TURNS + 1   # rates frozen at turn 0 in H1 and H2
        main(sys.argv[2], DIAG)
    else:
        main(sys.argv[1])
