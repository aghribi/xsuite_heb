"""V23 step 5 benchmark (V23_PLAN.md): sign of the longitudinal wake.

A, loss: one pass of a Gaussian bunch through the wake element built
from `read_wake_table`. U = -<d delta> p0c beta0 against e N k_W (the
table) and e N k_Z (Re Z of the same model).

B, haissinski: the map RF of a recorded run (SR, noise and transverse
wake off) and the longitudinal wake. The bunch is sampled from the
Haissinski solution of that RF and wake for SIGMA_DELTA and tracked;
any function of H is stationary, so mean_z and sigma_z must stay. The
turn is split into SUBSTEPS map segments, each followed by the wake
scaled by 1 / SUBSTEPS: with one kick per turn the stationary bunch of
the map differs from the continuous one by O((pi Qs)^2) in sigma_z and
eta L <F_w> / 4 in mean_z at the monitor. One run per call; `read`
judges the runs of a folder.

The map (`linesegmentmap.h`, nonlinear mode) per turn: half drift
dz = -eta L delta / 2, RF kick dE = V sin(lag - 2 pi f zeta / (beta0
c)), half drift; then energy_increment and the wake. In the continuous
limit H = -eta L delta^2 / 2 - int F dz with F the kick per turn in
delta, and the stationary bunch is Gaussian in delta with
rho(z) ~ exp(-int F dz / (eta L sigma_delta^2)).

Usage (from code/, in the simulation environment):
    mpirun -n R python bench_wake_sign.py loss
    mpirun -n R python bench_wake_sign.py haissinski INPUTS_H5 N SEED OUT
        [--old-sign] [--substeps K]
    python bench_wake_sign.py read INPUTS_H5 DIR
"""
import argparse
import glob

import h5py
import numpy as np
import xtrack as xt
import xwakes as xw
from mpi4py import MPI
from scipy.constants import c, e

from _classes.wake_ranks import sum_slices_over_ranks
from _classes.wake_table import read_wake_table

WAKE_FILE = "_inputs/heb_wake_total.csv"
Z_FILE = "_inputs/wake_components/Z_total_long.txt"
LOSS_N = 1e11
LOSS_SIGMAS = (2e-3, 4e-3, 6e-3)
LOSS_PARTICLES = 400_000
LOSS_P0C = 20e9    # U = -<d delta> p0c beta0 does not depend on it
LOSS_SLICES = (500, 1000)
SIGMA_DELTA = 1e-3
PARTICLES = 200_000
TURNS = 2000
WINDOW = slice(500, 2000)
ZETA_RANGE = (-0.03, 0.03)
NUM_SLICES = 500
GRID = (-0.04, 0.04, 2001)      # z grid of the Haissinski solution
SUBSTEPS = 10   # map and wake per turn: one-kick bias (pi Qs / K)^2
SEEDS = (1, 2, 3)

comm = MPI.COMM_WORLD


def wake_element(old_sign, num_slices, zeta_range, scale=1.0):
    """Longitudinal wake from the table times scale, slices summed over
    ranks."""
    table = read_wake_table(WAKE_FILE)
    table["longitudinal"] *= -scale if old_sign else scale
    wf = xw.WakeFromTable(table, ["longitudinal"])
    wf.configure_for_tracking(zeta_range=zeta_range, num_slices=num_slices)
    sum_slices_over_ranks(wf._wake_tracker.slicer, comm)
    return wf


def table_wake(old_sign=False):
    """Time [s] and longitudinal wake [V/C] as tracked."""
    table = read_wake_table(WAKE_FILE)
    sign = -1 if old_sign else 1
    return table["time"].values, sign * table["longitudinal"].values


def global_moments(u):
    s = comm.allreduce(np.array([u.size, u.sum(), (u * u).sum()]))
    mean = s[1] / s[0]
    return mean, np.sqrt(s[2] / s[0] - mean**2)


def my_share(n):
    return slice(comm.Get_rank(), n, comm.Get_size())


def loss():
    t, w = table_wake()
    zf = np.loadtxt(Z_FILE, comments="#")
    om = 2 * np.pi * zf[:, 0] * 1e9
    for sigma in LOSS_SIGMAS:
        z = np.linspace(-6 * sigma, 6 * sigma, 1201)
        lam = np.exp(-z**2 / 2 / sigma**2) / np.sqrt(2 * np.pi) / sigma
        dz = z[1] - z[0]
        tt = (z[None, :] - z[:, None]) / c
        k_w = np.sum(lam[:, None] * lam[None, :]
                     * np.interp(tt, t, w, left=0, right=0)) * dz * dz
        k_z = np.trapezoid(zf[:, 1] * np.exp(-(om * sigma / c)**2), om) / np.pi
        u = {}
        for seed in SEEDS:
            for n_sl in LOSS_SLICES:
                g = np.random.default_rng(seed).standard_normal(LOSS_PARTICLES)
                p = xt.Particles(mass0=xt.ELECTRON_MASS_EV, p0c=LOSS_P0C,
                                 zeta=sigma * g[my_share(LOSS_PARTICLES)],
                                 weight=LOSS_N / LOSS_PARTICLES)
                d0 = p.delta.copy()
                wake_element(False, n_sl, (-6 * sigma, 6 * sigma)).track(p)
                dd = comm.allreduce(float(np.sum(p.delta - d0)))
                u[seed, n_sl] = -dd / LOSS_PARTICLES * p.p0c[0] * p.beta0[0]
        if comm.Get_rank():
            continue
        u0 = u[1, LOSS_SLICES[0]]
        e_n = (abs(u[1, LOSS_SLICES[1]] - u0)
               + np.ptp([u[s, LOSS_SLICES[0]] for s in SEEDS]))
        ref_w, ref_z = e * LOSS_N * k_w, e * LOSS_N * k_z
        ok = (u0 > 0 and abs(u0 / ref_w - 1) <= e_n / u0
              and abs(u0 / ref_z - 1) <= abs(k_w / k_z - 1) + e_n / u0)
        print(f"sigma {sigma * 1e3:.0f} mm, {comm.Get_size()} ranks: U [eV] "
              f"{u0!r}")
        print(f"sigma {sigma * 1e3:.0f} mm, {comm.Get_size()} ranks: U "
              f"{u0 / 1e6:.6f} MeV; e N k_W {ref_w / 1e6:.6f}, e N k_Z "
              f"{ref_z / 1e6:.6f} MeV; U / eNk_W - 1 {u0 / ref_w - 1:+.2e},"
              f" U / eNk_Z - 1 {u0 / ref_z - 1:+.2e}, k_W / k_Z - 1 "
              f"{k_w / k_z - 1:+.2e}, e_n / U {e_n / u0:.1e}: "
              f"{'pass' if ok else 'FAIL'}")


def ring(inputs):
    """Map RF parameters of a recorded run."""
    with h5py.File(inputs, "r") as f:
        p = {k: float(f["inputs"][k][()])
             for k in ("C", "U0", "gamma", "Vtot", "freq", "alpha")}
    p["lag"] = 180 - np.rad2deg(np.arcsin(p["U0"] / p["Vtot"]))
    p["p0c"] = xt.ELECTRON_MASS_EV * np.sqrt(p["gamma"]**2 - 1)
    p["beta0"] = np.sqrt(1 - 1 / p["gamma"]**2)
    p["eta"] = p["alpha"] - 1 / p["gamma"]**2
    return p


def haissinski_profile(p, n_bunch, old_sign, grid=GRID):
    """rho(z) on the grid: RF and wake of N particles, SIGMA_DELTA."""
    z = np.linspace(*grid)
    dz = z[1] - z[0]
    e0 = p["p0c"] * p["beta0"]
    f_rf = (p["Vtot"] * np.sin(np.deg2rad(p["lag"]) - 2 * np.pi * p["freq"]
                               * z / (p["beta0"] * c)) - p["U0"]) / e0
    t, w = table_wake(old_sign)
    green = np.interp((z[None, :] - z[:, None]) / (p["beta0"] * c), t, w,
                      left=0, right=0)
    scale = p["eta"] * p["C"] * SIGMA_DELTA**2
    rho = np.exp(-z**2 / 2 / 4e-3**2)
    rho /= rho.sum() * dz
    for _ in range(10_000):
        f_w = -n_bunch * e * green @ rho * dz / e0
        phi = np.concatenate(([0], np.cumsum((f_rf + f_w)[1:]
                                             + (f_rf + f_w)[:-1]) * dz / 2))
        new = np.exp(-(phi - phi.min()) / scale)
        new /= new.sum() * dz
        if np.max(np.abs(new - rho)) < 1e-10 * rho.max():
            return z, new
        rho = 0.5 * rho + 0.5 * new
    raise RuntimeError("Haissinski iteration did not converge")


def moments(z, rho):
    w = rho / rho.sum()
    mean = np.sum(w * z)
    return mean, np.sqrt(np.sum(w * (z - mean)**2))


def haissinski(inputs, n_bunch, seed, out, old_sign,
               substeps=SUBSTEPS):
    p = ring(inputs)
    z, rho = haissinski_profile(p, n_bunch, False)
    rng = np.random.default_rng(seed)
    cdf = np.cumsum(rho)
    cdf /= cdf[-1]
    zeta = np.interp(rng.random(PARTICLES), cdf, z)
    delta = SIGMA_DELTA * rng.standard_normal(PARTICLES)
    share = my_share(PARTICLES)
    part = xt.Particles(mass0=xt.ELECTRON_MASS_EV, p0c=p["p0c"],
                        zeta=zeta[share], delta=delta[share],
                        weight=n_bunch / PARTICLES)
    elements = []
    for _ in range(substeps):
        elements.append(xt.LineSegmentMap(
            length=p["C"] / substeps, qx=0.225 / substeps,
            qy=0.29 / substeps, betx=1, bety=1,
            momentum_compaction_factor=p["alpha"],
            longitudinal_mode="nonlinear",
            voltage_rf=[p["Vtot"] / substeps], frequency_rf=[p["freq"]],
            lag_rf=[p["lag"]], energy_increment=-p["U0"] / substeps))
        if n_bunch:
            elements.append(wake_element(old_sign, NUM_SLICES, ZETA_RANGE,
                                         1 / substeps))
    line = xt.Line(elements=elements)
    line.particle_ref = xt.Particles(mass0=xt.ELECTRON_MASS_EV, p0c=p["p0c"])
    line.build_tracker()
    series = np.zeros((TURNS, 4))
    for turn in range(TURNS):
        line.track(part)
        alive = part.state > 0
        series[turn] = (*global_moments(part.zeta[alive]),
                        *global_moments(part.delta[alive]))
    if comm.Get_rank() == 0:
        with h5py.File(out, "w") as f:
            for i, k in enumerate(("mean_z", "sigma_z", "mean_delta",
                                   "sigma_delta")):
                f[k] = series[:, i]
            f.attrs.update(N=n_bunch, seed=seed, ranks=comm.Get_size(),
                           old_sign=old_sign, inputs=inputs,
                           substeps=substeps)


def read(inputs, root):
    """Judge the runs of root: SUBSTEPS runs per (N, ranks, sign), seeds
    SEEDS; 2 SUBSTEPS runs of seed 1 (1 rank, new sign) give the substep
    error at each N, used by every group at that N."""
    p = ring(inputs)
    runs, fine_k = {}, {}
    for path in sorted(glob.glob(f"{root}/*.h5")):
        with h5py.File(path, "r") as f:
            a = f.attrs
            r = {k: f[k][WINDOW].mean() for k in ("mean_z", "sigma_z")}
            r["sd_growth"] = (f["sigma_delta"][WINDOW].mean()
                              / f["sigma_delta"][0] - 1)
            key = (float(a["N"]), int(a["ranks"]), bool(a["old_sign"]))
            if int(a["substeps"]) == 2 * SUBSTEPS:
                fine_k[key[0]] = r
            elif int(a["substeps"]) == SUBSTEPS:
                runs.setdefault(key, {})[int(a["seed"])] = r
    for (n, ranks, old), rs in sorted(runs.items()):
        z, rho = haissinski_profile(p, n, False)
        zf, rhof = haissinski_profile(p, n, False,
                                      (GRID[0], GRID[1], 2 * GRID[2] - 1))
        ok = sorted(rs) == list(SEEDS) and n in fine_k
        line = f"N {n:.2e}, {ranks} ranks{', old sign' if old else ''}:"
        sd = np.array([r["sd_growth"] for r in rs.values()])
        for i, k in enumerate(("mean_z", "sigma_z")):
            v = np.array([r[k] for r in rs.values()])
            ref, fine = moments(z, rho)[i], moments(zf, rhof)[i]
            e_k = (abs(fine_k[n][k] - runs[n, 1, False][1][k])
                   if n in fine_k else np.nan)
            lim = 2 * v.std(ddof=1) + abs(fine - ref) + e_k
            ok &= abs(v.mean() - ref) <= lim
            line += (f" {k} {v.mean() * 1e3:+.4f} +- "
                     f"{v.std(ddof=1) * 1e3:.4f} mm, Haissinski "
                     f"{ref * 1e3:+.4f} (diff {(v.mean() - ref) * 1e3:+.4f},"
                     f" limit {lim * 1e3:.4f});")
        line += (f" sigma_delta growth {sd.mean():+.1e} +- "
                 f"{sd.std(ddof=1):.1e}")
        if old:
            print(line, "NOT resolved" if ok else "resolved")
        else:
            print(line, "pass" if ok else "FAIL")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("loss", "haissinski", "read"))
    ap.add_argument("args", nargs="*")
    ap.add_argument("--old-sign", action="store_true")
    ap.add_argument("--substeps", type=int, default=SUBSTEPS)
    a = ap.parse_args()
    if a.mode == "loss":
        loss()
    elif a.mode == "haissinski":
        inputs, n, seed, out = a.args
        haissinski(inputs, float(n), int(seed), out, a.old_sign,
                   a.substeps)
    else:
        read(*a.args)
