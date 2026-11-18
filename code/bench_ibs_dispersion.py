"""V23 step 3 check of the betatron-preserving IBS delta kick
(V23_PLAN.md, "Dispersion-independent IBS kick").

One-turn map with the optics of the kick point, linear longitudinal
motion, no radiation, one IBS kick per turn. Kick points P0 (rule B,
dispersion-free) and P1 (the v22 point); correction off and on;
formalisms nagaitsev and kinetic; seeds 1 to 3.

Usage: python bench_ibs_dispersion.py OUT.parquet   (from code/)
"""
import sys
import numpy as np
import pandas as pd
import xtrack as xt
from _classes.ibs_kicks import make_kick

LATTICE = "_inputs/heb_ring_z_v261.json"
POINTS = {"P0": "drift_mb_dis_ss_b.a1.302..3",
          "P1": "mb_dis_exp_a.a1.001..2"}
N_BUNCH = 1e11
N_PART = 200_000
TURNS = 5000
UPDATE_EVERY = 50
RECORD_EVERY = 10
N_SLICES_IBS = 50   # utilities62 default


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


def emittance(u, pu, d_u, d_pu, delta):
    """rms emittance of the betatron part of (u, pu)."""
    ub, pb = u - d_u * delta, pu - d_pu * delta
    ub, pb = ub - ub.mean(), pb - pb.mean()
    return np.sqrt(np.mean(ub**2) * np.mean(pb**2) - np.mean(ub * pb)**2)


def run(line, eq, point, formalism, corrected, seed):
    name = POINTS[point]
    lk = line.copy()
    kick = make_kick(formalism, N_SLICES_IBS, np.random.default_rng(
        np.random.SeedSequence([seed, 0, 1])))
    kick.betatron_delta_kick = corrected
    lk.configure_radiation(model=None)
    lk.configure_intrabeam_scattering(
        element=kick, name="ibskick", index=lk.element_names.index(name),
        update_every=UPDATE_EVERY)
    tw = kick._twiss
    o = {k: float(tw[k, "ibskick"]) for k in
         ("betx", "bety", "alfx", "alfy", "dx", "dpx", "dy", "dpy")}
    ring = xt.LineSegmentMap(
        length=tw.circumference, qx=tw.qx, qy=tw.qy,
        longitudinal_mode="linear_fixed_qs", qs=eq["qs"], bets=eq["bets"],
        **o)
    track = xt.Line(elements=[ring, kick])
    track.particle_ref = line.particle_ref.copy()
    track.build_tracker()

    rng = np.random.default_rng(seed)
    g = rng.standard_normal((6, N_PART))
    sig_d = np.sqrt(eq["ez"] / eq["bets"])
    delta = sig_d * g[5]
    coord = {}
    for u, e, b, a, d, dp, k in (
            ("x", eq["ex"], o["betx"], o["alfx"], o["dx"], o["dpx"], 0),
            ("y", eq["ey"], o["bety"], o["alfy"], o["dy"], o["dpy"], 2)):
        x = np.sqrt(e * b) * g[k]
        coord[u] = x + d * delta
        coord["p" + u] = -a / b * x + np.sqrt(e / b) * g[k + 1] + dp * delta
    ref = track.particle_ref
    p = xt.Particles(
        _context=track._context, p0c=ref.p0c[0], mass0=ref.mass0, q0=ref.q0,
        zeta=np.sqrt(eq["ez"] * eq["bets"]) * g[4], delta=delta,
        weight=N_BUNCH / N_PART, **coord)

    rows, dd2, betatron_err = [], 0.0, 0.0
    for turn in range(TURNS):
        track.track(p, num_turns=1, ele_stop=1)          # map only
        xb, pxb = p.x - o["dx"] * p.delta, p.px - o["dpx"] * p.delta
        d0 = p.delta.copy()
        track.track(p, num_turns=1, ele_start=1)         # kick only
        dd2 += np.mean((p.delta - d0)**2)
        if corrected:
            err = max(np.abs(p.x - o["dx"] * p.delta - xb).max() / xb.std(),
                      np.abs(p.px - o["dpx"] * p.delta - pxb).max()
                      / pxb.std())
            betatron_err = max(betatron_err, err)
        if turn % RECORD_EVERY == 0 or turn == TURNS - 1:
            rows.append(dict(
                turn=turn, dd2_sum=dd2,
                ex=emittance(p.x, p.px, o["dx"], o["dpx"], p.delta),
                ey=emittance(p.y, p.py, o["dy"], o["dpy"], p.delta),
                sigma_delta=p.delta.std()))
    df = pd.DataFrame(rows)
    hx = ((1 + o["alfx"]**2) / o["betx"] * o["dx"]**2
          + 2 * o["alfx"] * o["dx"] * o["dpx"] + o["betx"] * o["dpx"]**2)
    df = df.assign(point=point, formalism=formalism, corrected=corrected,
                   seed=seed, hx=hx, betatron_err=betatron_err,
                   kx_amplitude=float(kick._twiss.get_ibs_growth_rates(
                       formalism="nagaitsev", total_beam_intensity=N_BUNCH,
                       gemitt_x=eq["ex"], gemitt_y=eq["ey"],
                       sigma_delta=sig_d,
                       bunch_length=np.sqrt(eq["ez"] * eq["bets"])).Kx))
    return df


def main(out):
    line = sliced_line()
    rad = line.copy()
    rad.build_tracker()
    rad.configure_radiation(model="mean")
    tw6 = rad.twiss(method="6d", eneloss_and_damping=True)
    eq = dict(ex=tw6.eq_gemitt_x, ey=0.002 * tw6.eq_gemitt_x,
              ez=tw6.eq_gemitt_zeta, qs=tw6.qs, bets=tw6.bets0)
    print("equilibrium", {k: f"{v:.4e}" for k, v in eq.items()})
    frames = []
    for formalism in ("nagaitsev", "kinetic"):
        for point in POINTS:
            for corrected in (False, True):
                for seed in (1, 2, 3):
                    df = run(line, eq, point, formalism, corrected, seed)
                    frames.append(df)
                    c = ["ex", "ey", "sigma_delta"]
                    g = df[c].iloc[-1] / df[c].iloc[0]
                    print(f"{formalism} {point} corr={corrected} seed={seed}"
                          f" ex {g.ex:.5f} ey {g.ey:.5f}"
                          f" sd {g.sigma_delta:.5f}"
                          f" err {df.betatron_err.iloc[0]:.1e}", flush=True)
    pd.concat(frames).to_parquet(out)


if __name__ == "__main__":
    main(sys.argv[1])
