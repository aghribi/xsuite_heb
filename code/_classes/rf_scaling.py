"""
rf_scaling.py — RF-frequency scaling of the HEB longitudinal parameters and impedance model (v22).

Two parts:
  1. RF / longitudinal beam parameters vs RF frequency at fixed total voltage
     (harmonic number, synchronous phase, Qs, matched bunch length, bucket acceptance).
  2. Wake model built from the upstream per-component wakes, with the RF-cavity term
     replaced by a geometrically scaled 800 MHz cavity.

Geometric scaling of the cavity: every length is multiplied by lam = f_ref / f_new (> 1 for
600/650 MHz). For a point-charge wake this gives exactly
    W_par_new(s)  = W_par_old(s / lam) / lam        [Z_par_new(w)  = Z_par_old(lam w)]
    W_perp_new(s) = W_perp_old(s / lam) / lam**2    [Z_perp_new(w) = Z_perp_old(lam w) / lam]
The upstream wakes are 0.4 mm-bunch wake potentials, so the scaled cavity term carries a
0.4*lam mm smoothing. That is still << sigma_z (>= 2.6 mm), and the effective-quantity
routines below account for it.

Cavity-count variants at fixed total voltage:
  'same_gradient' : n_cav = 112 / lam   (scaled cavity gives lam x more voltage)
  'same_count'    : n_cav = 112         (each cavity runs at 1/lam of the gradient)

Upstream conventions (verified against the published totals, rel. error ~3e-5):
  longitudinal files are per element      -> total = RW + 112*RF + 2720*BPM + bellows(x10000 incl.)
  transverse '_bw' files include n*beta/<beta> already -> total = RW + RF + BPM + bellows
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.constants import c, e, m_e
from scipy.ndimage import gaussian_filter1d

ME_EV = m_e * c**2 / e
F_REF = 800e6
N_RF_REF = 112
N_BPM = 2720
SIGMA_SMOOTH_MM = 0.4
# RW walls: the upstream NEG 150 nm on Cu, and the fcc-impedance
# wall_variants (two-layer model, heb-rw-short-bunch-wakes)
WALL_REF = "neg150nm"
WALLS = ("neg150nm", "cu", "neg50nm", "neg300nm")
# grid of the written tables: upstream total wake (0.030 mm) or the RW
# source files (0.003 mm), which keeps the RW term unresampled
GRID_FILES = {"upstream": "W_total_long.txt", "rw": "W_rw_long.txt"}
# Upstream longitudinal wake potentials are negative for energy loss; effective quantities use
# the usual "positive = loss" convention. Written ECSV files keep the upstream convention.
LONG_SIGN = -1.0

_CODE_DIR = Path(__file__).resolve().parents[1]
INPUTS = _CODE_DIR / "_inputs"
COMPONENTS = INPUTS / "wake_components"


# ── 1. Parameters and RF ───────────────────────────────────────────────────────

def load_params(mode: str = "z", path: Path | None = None) -> dict:
    path = path or INPUTS / "Booster_parameter_table.json"
    return json.loads(Path(path).read_text())[mode]


def rf_point(f_rf: float, V: float, E: float, U0: float, p: dict,
             sigma_delta: float, integer_h: bool = True) -> dict:
    """Small-amplitude longitudinal quantities at one energy.

    phis is the principal value arcsin(U0/V) (the table convention 180 - phis is used above
    transition). Qs, matched sigma_z (linear bucket) and the separatrix half-height delta_max.
    """
    C = p["CIRCUMFERENCE"]
    gamma = E / ME_EV
    beta = np.sqrt(1 - 1 / gamma**2)
    eta = p["ALPHA_P"] - 1 / gamma**2
    h_exact = f_rf * C / (beta * c)
    h = np.rint(h_exact) if integer_h else h_exact
    phis = np.arcsin(U0 / V)
    Qs = np.sqrt(h * abs(eta) * V * np.cos(phis) / (2 * np.pi * beta**2 * E))
    sigma_z = abs(eta) * C * sigma_delta / (2 * np.pi * Qs)
    # separatrix half-height: delta_max^2 = eV/(pi beta^2 E h |eta|) * |2 cos phis - (pi - 2 phis) sin phis|
    Y2 = abs(2 * np.cos(phis) - (np.pi - 2 * phis) * np.sin(phis))
    delta_max = np.sqrt(V / (np.pi * beta**2 * E * h * abs(eta)) * Y2)
    return {"f_rf": f_rf, "h_exact": h_exact, "h": h, "V": V, "E": E, "U0": U0,
            "phis_deg": np.degrees(phis), "phis_table_deg": 180 - np.degrees(phis),
            "Qs": Qs, "sigma_z": sigma_z, "sigma_delta": sigma_delta,
            "delta_max": delta_max,
            "quantum_xi": delta_max**2 / (2 * sigma_delta**2), "eta": eta,
            "gamma": gamma}


def operating_points(mode: str, f_rf: float, p: dict | None = None) -> dict:
    """Injection (linac sigma_delta) and extraction (SR equilibrium sigma_delta) at fixed V."""
    p = p or load_params(mode)
    inj = rf_point(f_rf, p["RF_VOLTAGE_INJECTION"], p["ENERGY_INJECTION"],
                   p["ENERGY_LOSS_SR_INJECTION"], p, p["ENERGY_SPREAD_INJECTION"])
    ext = rf_point(f_rf, p["RF_VOLTAGE_EXTRACTION"], p["ENERGY_EXTRACTION"],
                   p["ENERGY_LOSS_SR_EXTRACTION"], p, p["EQ_ENERGY_SPREAD_EXTRACTION"])
    return {"injection": inj, "extraction": ext}


def filamentation_growth(sigma_z_inj: float, sigma_z_matched: float) -> float:
    """Longitudinal emittance ratio after filamentation of a Gaussian with the right sigma_delta
    but the wrong sigma_z in a linear bucket: eps_f/eps_0 = (r + 1/r)/2, with r = sigma_z_inj / sigma_z_matched."""
    r = sigma_z_inj / sigma_z_matched
    return 0.5 * (r + 1 / r)


def bucket_grid_spacing_ns(f_booster: float, f_collider: float) -> float:
    """Smallest bunch spacing that is a whole number of buckets in both rings (1/gcd of frequencies)."""
    g = np.gcd(round(f_booster), round(f_collider))
    return 1e9 / g


# ── 2. Wake model ─────────────────────────────────────────────────────────────

def _load(name: str) -> tuple[np.ndarray, np.ndarray]:
    d = np.loadtxt(COMPONENTS / name, comments="#")
    return d[:, 0], d[:, 1]


@dataclass
class WakeSet:
    """Wake potentials on a common grid s [mm]; W_long [V/pC], W_x/W_y [V/pC/m] (ring-integrated, beta-weighted)."""
    s_mm: np.ndarray
    W_long: np.ndarray
    W_x: np.ndarray
    W_y: np.ndarray
    smooth_mm: float = SIGMA_SMOOTH_MM   # smallest bunch length among the summed terms
    label: str = ""

    def __add__(self, other: WakeSet) -> WakeSet:
        assert np.array_equal(self.s_mm, other.s_mm)
        return WakeSet(self.s_mm, self.W_long + other.W_long, self.W_x + other.W_x,
                       self.W_y + other.W_y, min(self.smooth_mm, other.smooth_mm),
                       f"{self.label}+{other.label}")

    def smoothed(self, to_mm: float) -> WakeSet:
        """Wake potentials of a longer Gaussian bunch: convolution with a Gaussian of
        sqrt(to_mm^2 - smooth_mm^2) on the uniform grid (zero outside it)."""
        ds = np.diff(self.s_mm)
        assert np.allclose(ds, ds[0]) and to_mm > self.smooth_mm
        sig = np.sqrt(to_mm**2 - self.smooth_mm**2) / ds[0]
        f = lambda w: gaussian_filter1d(w, sig, mode="constant")
        return WakeSet(self.s_mm, f(self.W_long), f(self.W_x), f(self.W_y), to_mm,
                       f"{self.label}_s{to_mm:g}")

    def cut(self, at_mm: float) -> WakeSet:
        """The same wake set zero beyond at_mm behind the source (wake
        tables that end inside the bunch; V23_PLAN.md diagnostic K)."""
        keep = self.s_mm <= at_mm
        return WakeSet(self.s_mm, self.W_long * keep, self.W_x * keep,
                       self.W_y * keep, self.smooth_mm,
                       f"{self.label}_c{at_mm:g}")

    def write_ecsv(self, path: Path, comment: str = "") -> Path:
        """Same format as heb_wake_total.csv: time [ns], longitudinal [V/pC], dipole_x/y [V/pC/m]."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        t_ns = self.s_mm * 1e-3 / c * 1e9
        header = (
            "# %ECSV 1.0\n# ---\n# datatype:\n"
            "# - {name: time, datatype: float64}\n# - {name: longitudinal, datatype: float64}\n"
            "# - {name: dipole_x, datatype: float64}\n# - {name: dipole_y, datatype: float64}\n"
            "# meta: !!omap\n# - {origin: rf_scaling.py from fcc_ee_booster_pywit_model components}\n"
            f"# - {{comments: {json.dumps(comment or self.label)}}}\n"
            f"# - {{wake_sigma_m: {self.smooth_mm * 1e-3!r}}}\n# schema: astropy-2.0\n"
            "time longitudinal dipole_x dipole_y\n"
        )
        body = np.column_stack([t_ns, self.W_long, self.W_x, self.W_y])
        with open(path, "w") as f:
            f.write(header)
            np.savetxt(f, body, fmt="%.16e")
        return path


def common_grid(grid: str = "upstream") -> np.ndarray:
    s, _ = _load(GRID_FILES[grid])
    return s


def component(name: str, s_mm: np.ndarray | None = None,
              sigma_mm: float = SIGMA_SMOOTH_MM,
              wall: str = WALL_REF) -> WakeSet:
    """'rw', 'rf', 'bpm', 'bellows' at upstream multiplicity (RF = 112 x 800 MHz cavities).

    sigma_mm: bunch length of the RW wake potentials; other than 0.4 mm, the
    `_s<sigma>` files (fcc-impedance, heb-rw-short-bunch-wakes, from the IW2D
    point-charge wakes). wall: RW wall, WALL_REF or a `_<wall>` file set of
    the same branch (wall_variants). The other components exist at 0.4 mm
    only (CST).
    """
    s_mm = common_grid() if s_mm is None else s_mm
    if name != "rw" and (sigma_mm != SIGMA_SMOOTH_MM or wall != WALL_REF):
        raise ValueError(f"{name}: wake potentials at {SIGMA_SMOOTH_MM} mm "
                         f"and for {WALL_REF} only")
    if wall not in WALLS:
        raise ValueError(f"wall {wall!r} not in {WALLS}")
    tag = ("" if wall == WALL_REF else f"_{wall}") + (
        "" if sigma_mm == SIGMA_SMOOTH_MM else f"_s{sigma_mm:g}")
    files = {
        "rw": (f"W_rw_long{tag}.txt", f"W_rw_dipx{tag}.txt", f"W_rw_dipy{tag}.txt", 1),
        "rf": ("W_rf_single_long.txt", "W_rf_single_dipx_bw.txt", "W_rf_single_dipy_bw.txt", N_RF_REF),
        "bpm": ("W_bpm_single_long.txt", "W_bpm_single_dipx_bw.txt", "W_bpm_single_dipy_bw.txt", N_BPM),
        "bellows": ("W_bellows_long.txt", "W_bellows_dipx.txt", "W_bellows_dipy.txt", 1),
    }[name]
    out = []
    for i, fn in enumerate(files[:3]):
        si, wi = _load(fn)
        w = np.interp(s_mm, si, wi, left=0.0, right=0.0)
        # Component grids stop 0.0025 mm short of the 200 mm end of the
        # total grid: extrapolate the last step there instead of zero.
        end = (s_mm > si[-1]) & (s_mm <= 2 * si[-1] - si[-2])
        w[end] = wi[-1] + (wi[-1] - wi[-2]) * (s_mm[end] - si[-1]) / (si[-1] - si[-2])
        out.append(w * files[3] if i == 0 else w)   # transverse '_bw' files already include n
    return WakeSet(s_mm, *out, smooth_mm=sigma_mm, label=f"{name}{tag}")


def n_cav(f_rf: float, variant: str) -> float:
    lam = F_REF / f_rf
    return {"same_gradient": N_RF_REF / lam, "same_count": float(N_RF_REF)}[variant]


def scaled_rf(f_rf: float, variant: str = "same_gradient", s_mm: np.ndarray | None = None) -> WakeSet:
    """RF-cavity term for geometrically scaled 800 MHz cavities at f_rf, n_cav from `variant`."""
    s_mm = common_grid() if s_mm is None else s_mm
    lam = F_REF / f_rf
    ref = component("rf", s_mm)
    scale_n = n_cav(f_rf, variant) / N_RF_REF
    W_long = np.interp(s_mm / lam, s_mm, ref.W_long, left=0.0, right=0.0) / lam
    W_x = np.interp(s_mm / lam, s_mm, ref.W_x, left=0.0, right=0.0) / lam**2
    W_y = np.interp(s_mm / lam, s_mm, ref.W_y, left=0.0, right=0.0) / lam**2
    return WakeSet(s_mm, W_long * scale_n, W_x * scale_n, W_y * scale_n,
                   smooth_mm=SIGMA_SMOOTH_MM * lam,
                   label=f"rf{f_rf/1e6:.0f}_{variant}_n{n_cav(f_rf, variant):.0f}")


def model(f_rf: float = F_REF, variant: str = "same_gradient",
          rw_sigma_mm: float = SIGMA_SMOOTH_MM, wall: str = WALL_REF,
          rw_only: bool = False,
          grid: str = "upstream") -> dict[str, WakeSet]:
    s = common_grid(grid)
    rw = component("rw", s, rw_sigma_mm, wall)
    if rw_only:
        return {"rw": rw}
    rf = component("rf", s) if f_rf == F_REF else scaled_rf(f_rf, variant, s)
    return {"rw": rw, "rf": rf, "bpm": component("bpm", s),
            "bellows": component("bellows", s)}


def total(parts: dict[str, WakeSet]) -> WakeSet:
    keys = list(parts)
    out = parts[keys[0]]
    for k in keys[1:]:
        out = out + parts[k]
    return out


# ── 3. Effective quantities for a Gaussian bunch ─────────────────────────────────

def _gauss(s, sig):
    return np.exp(-0.5 * (s / sig) ** 2) / (np.sqrt(2 * np.pi) * sig)


def loss_or_kick_factor(ws: WakeSet, sigma_z_m: float, plane: str = "long") -> float:
    """k_par [V/C] or kappa_perp [V/C/m] of a Gaussian bunch of rms length sigma_z_m.

    k = (W_point * g_{sqrt2 sigma})(0) = integral W_smooth(s) g_{sqrt(2 sigma^2 - sigma_smooth^2)}(s) ds.
    """
    W = {"long": LONG_SIGN * ws.W_long, "x": ws.W_x, "y": ws.W_y}[plane] * 1e12   # V/C(/m)
    s = ws.s_mm * 1e-3
    sig = np.sqrt(2 * sigma_z_m**2 - (ws.smooth_mm * 1e-3) ** 2)
    return float(np.trapz(W * _gauss(s, sig), s))


def effective_impedance(ws: WakeSet, sigma_z_m: float, plane: str = "long",
                        f_rev: float | None = None, n_pad: int = 2**16) -> complex:
    """Sacherer mode-0 effective impedance: sum Z(w) h(w) / sum h(w), h = exp(-(w sigma_t)^2).

    Longitudinal returns (Z/n)_eff [Ohm]; transverse returns Z_perp,eff [Ohm/m] (beta-weighted, ring-integrated).
    Z_point(w) is obtained from the FFT of the smoothed wake divided by the smoothing Gaussian spectrum.
    """
    W = {"long": LONG_SIGN * ws.W_long, "x": ws.W_x, "y": ws.W_y}[plane] * 1e12
    t = ws.s_mm * 1e-3 / c
    dt = t[1] - t[0]
    Wp = np.zeros(n_pad)
    i0 = int(np.argmin(np.abs(t)))
    Wp[: len(W) - i0] = W[i0:]               # causal part, t >= 0
    Wp[-i0:] = W[:i0] if i0 else Wp[-i0:]    # precursor of the smoothed bunch wraps to negative t
    f = np.fft.rfftfreq(n_pad, dt)
    Z = np.fft.rfft(Wp) * dt                 # Z_par(f) = int W e^{-i w t} dt  [Ohm]
    if plane != "long":
        Z = 1j * Z                           # Z_perp = i int W_perp e^{-i w t} dt / beta [Ohm/m]
    st0 = ws.smooth_mm * 1e-3 / c
    st = sigma_z_m / c
    w = 2 * np.pi * f
    h = np.exp(-((w * st) ** 2))
    # Z_point * h = Z_smooth * exp(+(w st0)^2/2 - (w st)^2): exponents combined, no overflow
    Zh = Z * np.exp(0.5 * (w * st0) ** 2 - (w * st) ** 2)
    if plane == "long":
        if f_rev is None:
            raise ValueError("f_rev needed for Z/n")
        n = f / f_rev
        sel = n > 0
        # Re(Z/n) and Im(Z/n) are both even in f, so the one-sided sum equals the two-sided one
        return complex(np.sum(Zh[sel] / n[sel]) / np.sum(h[sel]))
    return complex(np.sum(Zh) / np.sum(h))


def tmci_estimate(kappa_perp: float, beta_avg: float, Qs: float, E: float) -> float:
    """Mode-0 coherent tune shift per particle and the intensity at which |dQ0| = Qs.

    dQ0 = -N e^2 beta kappa / (4 pi E)   (Gaussian bunch, broadband short-bunch regime).
    Returns N with |dQ0| = Qs, a scaling proxy for the TMCI threshold (the tracking threshold
    differs by an O(1) factor; use it for ratios between configurations).
    """
    dq_per_N = e * beta_avg * abs(kappa_perp) / (4 * np.pi * E)   # E in eV -> e*E in J cancels one e
    return Qs / dq_per_N


def microwave_threshold_Zn(N: float, sigma_z: float, sigma_delta: float, eta: float, E: float) -> float:
    """Boussard/Keil-Schnell |Z/n| threshold [Ohm] for a Gaussian bunch (beta = 1)."""
    I_peak = N * e * c / (np.sqrt(2 * np.pi) * sigma_z)
    return 2 * np.pi * abs(eta) * E * sigma_delta**2 / I_peak


def ibs_rate_ratio(sigma_z_new: float, sigma_z_ref: float, sigma_delta_new: float = 1.0,
                   sigma_delta_ref: float = 1.0) -> float:
    """Bane high-energy scaling 1/T_IBS ~ N / (eps_x^3/4 eps_y^3/4 sigma_z sigma_delta^3), same N and eps."""
    return (sigma_z_ref / sigma_z_new) * (sigma_delta_ref / sigma_delta_new) ** 3


# ── CLI: write simulation-ready wake files ────────────────────────────────────

WAKE_OUT = INPUTS / "wake_scaled"


def wake_filename(f_rf: float, variant: str, smooth_mm: float = SIGMA_SMOOTH_MM,
                  cut_mm: float | None = None,
                  rw_sigma_mm: float = SIGMA_SMOOTH_MM, wall: str = WALL_REF,
                  rw_only: bool = False, grid: str = "upstream",
                  rf_only: bool = False) -> Path:
    tag = "ref" if f_rf == F_REF else variant
    s = "" if smooth_mm == SIGMA_SMOOTH_MM else f"_s{smooth_mm:g}"
    rw = "" if rw_sigma_mm == SIGMA_SMOOTH_MM else f"_rw{rw_sigma_mm:g}"
    w = "" if wall == WALL_REF else f"_{wall}"
    only = "_rwonly" if rw_only else "_rfonly" if rf_only else ""
    cut = "" if cut_mm is None else f"_c{cut_mm:g}"
    g = "" if grid == "upstream" else f"_g{grid}"
    return WAKE_OUT / f"heb_wake_rf{f_rf/1e6:.0f}_{tag}{s}{w}{only}{rw}{g}{cut}.csv"


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Write HEB total wakes with the RF-cavity term scaled to f_rf.")
    ap.add_argument("--f_rf", type=float, nargs="+", default=[800e6, 650e6, 600e6])
    ap.add_argument("--variant", nargs="+", default=["same_gradient", "same_count"],
                    choices=["same_gradient", "same_count"])
    ap.add_argument("--smooth_mm", type=float, default=SIGMA_SMOOTH_MM,
                    help="bunch length of the written wake potentials [mm] (upstream 0.4)")
    ap.add_argument("--cut_mm", type=float, default=None,
                    help="set the wakes to zero beyond this distance behind the source [mm]")
    ap.add_argument("--rw_sigma_mm", type=float, default=SIGMA_SMOOTH_MM,
                    help="bunch length of the resistive-wall term [mm]; RF, BPM and bellows "
                         "stay at 0.4 mm")
    ap.add_argument("--wall", default=WALL_REF, choices=WALLS,
                    help="resistive wall (default: upstream NEG 150 nm on Cu)")
    ap.add_argument("--rw_only", action="store_true",
                    help="resistive-wall term alone, without RF, BPM, bellows")
    ap.add_argument("--rf_only", action="store_true",
                    help="RF-cavity term alone: the local table of "
                         "run_simulation.py --wake_local (KNOWN_ISSUES 46)")
    ap.add_argument("--grid", default="rw", choices=list(GRID_FILES),
                    help="table grid: RW source files (0.003 mm, default; "
                         "KNOWN_ISSUES 41) or the upstream total wake "
                         "(0.030 mm, the tables written before v23.9.7)")
    args = ap.parse_args()
    if args.rw_sigma_mm != SIGMA_SMOOTH_MM and args.smooth_mm != SIGMA_SMOOTH_MM:
        ap.error("--smooth_mm needs one bunch length for all terms; not with --rw_sigma_mm")
    if args.rf_only and (args.rw_only or args.rw_sigma_mm != SIGMA_SMOOTH_MM
                         or args.wall != WALL_REF):
        ap.error("--rf_only has no resistive-wall term: not with "
                 "--rw_only, --rw_sigma_mm, --wall")
    for f in args.f_rf:
        for var in ([args.variant[0]] if f == F_REF else args.variant):
            parts = model(f, var, args.rw_sigma_mm, args.wall,
                          args.rw_only, args.grid)
            ws = parts["rf"] if args.rf_only else total(parts)
            note = "" if args.wall == WALL_REF else f", RW wall {args.wall}"
            if args.rw_sigma_mm != SIGMA_SMOOTH_MM:
                note += f", RW term at a {args.rw_sigma_mm:g} mm bunch"
                if not args.rw_only:
                    note += f", RF, BPM, bellows at {SIGMA_SMOOTH_MM:g} mm"
            if args.grid != "upstream":
                note += f", grid of {GRID_FILES[args.grid]}"
            if args.smooth_mm != SIGMA_SMOOTH_MM:
                ws = ws.smoothed(args.smooth_mm)
                note += f", smoothed to a {args.smooth_mm:g} mm bunch"
            if args.cut_mm is not None:
                ws = ws.cut(args.cut_mm)
                note += f", zero beyond {args.cut_mm:g} mm"
            rf = (f"RF cavities scaled to {f/1e6:.0f} MHz, {var}, "
                  f"n_cav={n_cav(f, var):.1f}")
            what = ("RW only (upstream)" if args.rw_only else
                    rf + " only" if args.rf_only else
                    "RW+BPM+bellows (upstream) + " + rf)
            out = ws.write_ecsv(wake_filename(f, var, args.smooth_mm, args.cut_mm,
                                              args.rw_sigma_mm, args.wall,
                                              args.rw_only, args.grid,
                                              args.rf_only),
                                comment=what + note)
            print(f"wrote {out.relative_to(_CODE_DIR)}")
