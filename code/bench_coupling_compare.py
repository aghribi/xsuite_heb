"""V23 step 2 benchmark reading (V23_PLAN.md): emit_y and emit_x of each
run against a moment model; flat-top and 20 GeV equilibria against the
targets; 3-seed means and spreads.

Model, per turn n with the energy E_n of the cycle (constant when flat):
eps[n+1] = eps[n] E_n / E_n+1 - r s^3 (eps[n] - eps_eq s^2), s = E_n / E_0,
from eps[0] of the run. r (emittance damping per turn) and eps_eq come
from the Twiss with radiation of the unsliced lattice at E_0, eps_eq,y =
coupling x eq_gemitt_x. The runs use the sliced lattice: 2e-4 on
eq_gemitt_x (V26.1).

Usage: python bench_coupling_compare.py DIR
DIR holds cases.txt (lines "<case> <exp_id>", cases M1, M2, M3, L1, one
line per seed) and, per exp_id, output_combined.h5 copied from the site.
Run from code/: the lattice and cycle files are read at their recorded
paths and checked against their recorded sha256.
"""
import hashlib
import pickle
import sys
from collections import defaultdict

import h5py
import numpy as np
import xtrack as xt

LEVEL = 0.02           # plan level for emit_y, V23_PLAN.md step 2
X_NOISE = 4            # emit_x windows within X_NOISE / sqrt(N): finite-N
                       # noise is 0.9 / sqrt(N) (V23_PLAN.md step 2)
SD_NOISE = 4 * 0.46    # sigma_delta equilibrium mean within SD_NOISE /
                       # sqrt(N) of Twiss: 1 s mean noise 0.46 / sqrt(N)
                       # (V23_PLAN.md step 2)
EQUILIBRIUM = ("M1", "M3", "L1")   # M2: 0.1 s at flat top, windows only
WINDOW_S = 0.1


def checked(path, sha):
    with open(path, "rb") as f:
        data = f.read()
    assert hashlib.sha256(data).hexdigest() == sha, f"{path}: not the file of the run"
    return path


def twiss(path):
    line = xt.Line.from_json(path)
    line.build_tracker()
    line.configure_radiation(model="mean")
    tw = line.twiss(method="6d", eneloss_and_damping=True)
    return dict(E0=line.particle_ref.energy0[0], T0=tw.T_rev0, eq_x=tw.eq_gemitt_x,
                eq_z=tw.eq_gemitt_zeta, bets0=tw.bets0,
                r_x=2 * tw.damping_constants_turns[0], r_y=2 * tw.damping_constants_turns[1])


def model(eps0, energy, r, eq, E0):
    s = energy / E0
    eps = np.empty_like(energy)
    eps[0] = eps0
    for n in range(len(energy) - 1):
        eps[n + 1] = eps[n] * energy[n] / energy[n + 1] - r * s[n] ** 3 * (eps[n] - eq * s[n] ** 2)
    return eps


def read(root, exp, tws):
    with h5py.File(f"{root}/{exp}/output_combined.h5", "r") as f:
        inp, meta = f["inputs"], f["metadata"]
        lat = checked(meta["input_lattice_path"][()].decode(), meta["input_lattice_sha256"][()].decode())
        tw = tws.setdefault(lat, twiss(lat))
        turn = f["turn"][()]
        b = {k: f["bunch"][k][()] for k in ("emit_x", "emit_y", "sigma_e")}
        n = int(inp["n_macroparticles"][()])
        coupling = float(inp["coupling"][()])
        if bool(inp["ramp"][()]):
            ramp = checked(meta["input_ramp_path"][()].decode(), meta["input_ramp_sha256"][()].decode())
            with open(ramp, "rb") as fr:
                cyc = pickle.load(fr)["turn"]
            energy = np.asarray(cyc["energy_ramp_eV"])[turn] + float(inp["Erest"][()])
            t = np.asarray(cyc["time_ramp_s"])[turn]
        else:
            energy = np.full(len(turn), tw["E0"])
            t = turn * tw["T0"]
    return tw, coupling, energy, t, b, n


def windows(t, ratio):
    edges = np.arange(t[0], t[-1], WINDOW_S)
    idx = np.digitize(t, edges)
    return np.array([ratio[idx == i].mean() for i in np.unique(idx)])


def main(root):
    with open(f"{root}/cases.txt") as f:
        cases = [line.split() for line in f if line.strip()]
    tws, res = {}, defaultdict(list)
    for case, exp in cases:
        tw, k, energy, t, b, n = read(root, exp, tws)
        s = energy / tw["E0"]
        my = model(b["emit_y"][0], energy, tw["r_y"], k * tw["eq_x"], tw["E0"])
        mx = model(b["emit_x"][0], energy, tw["r_x"], tw["eq_x"], tw["E0"])
        wy, wx = windows(t, b["emit_y"] / my), windows(t, b["emit_x"] / mx)
        # equilibrium window: last 1 s of a hold cycle, last 2 damping times when flat
        tail = t >= t[-1] - (1.0 if case != "M3" else 2 * tw["T0"] / tw["r_y"])
        target_y = k * tw["eq_x"] * s[tail].mean() ** 2
        sig_eq = np.sqrt(tw["eq_z"] / tw["bets0"]) * s[tail].mean()
        r = dict(y_eq=b["emit_y"][tail].mean() / target_y, sd_eq=b["sigma_e"][tail].mean() / sig_eq,
                 y_win=np.abs(wy - 1).max(), x_lo=wx.min(), x_hi=wx.max(),
                 x_lim=X_NOISE / np.sqrt(n), sd_lim=SD_NOISE / np.sqrt(n))
        res[case].append(r)
        print(f"{case} {exp}: emit_y eq / target {r['y_eq']:.4f} (target {target_y:.4e} m), "
              f"windows |y/model - 1| max {r['y_win']:.4f}, x/model {r['x_lo']:.4f} to {r['x_hi']:.4f} "
              f"(limit 1 +- {r['x_lim']:.4f}), "
              f"sigma_delta eq / Twiss {r['sd_eq']:.4f} (limit 1 +- {r['sd_lim']:.4f})")
    print()
    for case, rs in res.items():
        y = np.array([r["y_eq"] for r in rs])
        ok = ((case not in EQUILIBRIUM or abs(y.mean() - 1) <= LEVEL)
              and (case == "M3" or max(r["y_win"] for r in rs) <= LEVEL)
              and all(1 - r["x_lim"] <= r["x_lo"] and r["x_hi"] <= 1 + r["x_lim"] for r in rs)
              and (case not in EQUILIBRIUM or all(abs(r["sd_eq"] - 1) <= r["sd_lim"] for r in rs)))
        print(f"{case}: {len(rs)} seeds, emit_y eq / target {y.mean():.4f} +- {y.std(ddof=1) if len(y) > 1 else 0:.4f}"
              f"{'' if case in EQUILIBRIUM else ' (not used)'} -> {'PASS' if ok else 'FAIL'}")


if __name__ == "__main__":
    main(sys.argv[1])
