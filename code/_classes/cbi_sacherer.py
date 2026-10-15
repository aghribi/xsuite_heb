"""
cbi_sacherer.py — coupled-bunch growth rates (Sacherer, rigid dipole modes) for the HEB (v22).

1. Transverse, broadband impedance (resistive wall dominated).
   Impedance: the upstream beta-weighted total (pywit model, K.H. Kim) above 12.5 MHz, joined to the
   legacy IW2D round-Cu 30 mm curve below (the upstream files start at ~10 MHz, the dangerous lines
   are at kHz). In the 12.5-100 MHz overlap the two agree to 1-5 %.
   Growth rate of coupled-bunch mode mu (M equally spaced bunches, zero chromaticity):
       1/tau_mu = -(I_tot <beta> f0 / (2 E/e)) * sum_p Re Z_perp(f_p) G(f_p),
       f_p = (p M + mu + Q) f0,   G = exp(-x^2) I0(x^2),  x = 2 pi f_p sigma_z / c.
   With <beta> = R/Q this is the formula of analysis_cbi.ipynb; here <beta> is the lattice average,
   which is the normalisation of the beta-weighted impedance.

2. Longitudinal, fundamental cavity mode.
   n_cav resonators (circuit R_c = (R/Q)_c Q_L), detuned for reactive beam-loading compensation.
   Reverse-phasing operation (RPO): every cavity runs at |V_cav|; N_f focusing and N_d defocusing
   cavities with (N_f - N_d) V_cav = V_tot. With the beam at zero crossing in each cavity (U0 << V_tot)
   the loading is purely reactive and the compensating detuning is
       delta_f = f_rf / (2 Q_L) * I_DC R_l / V_cav     (R_l = 2 R_c, linac convention),
   below f_rf for focusing cavities (Robinson-stable above transition), above f_rf for defocusing ones.
   All cavities in phase is the limit V_cav = V_tot / n_cav.
   Growth rate of the mode whose upper line sits k revolution harmonics from f_rf (point bunches):
       1/tau_k = I_DC eta / (2 (E/e) T0 omega_s) [ w+ Re Z(w+) - w- Re Z(w-) ],
       w+ = w_rf + k w0 + w_s,  w- = w_rf - k w0 - w_s.
   No LLRF feedback is included (direct / comb feedback lowers the effective impedance).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.constants import c
from scipy.special import i0e

_CODE = Path(__file__).resolve().parents[1]
INPUTS = _CODE / "_inputs"
F_JOIN = 12.5e6


# ── 1. Transverse, broadband ─────────────────────────────────────────────────

def transverse_impedance(plane: str = "x", circumference: float = 90644.83599992811):
    """Return Re Z_perp(f) [Ohm/m, ring-integrated, beta-weighted] as a callable valid for f of any sign."""
    new = np.loadtxt(INPUTS / f"wake_components/Z_total_dip{plane}_bw.txt", comments="#")
    f_new, re_new = new[:, 0] * 1e9, new[:, 1]
    import pandas as pd
    old = pd.read_csv(INPUTS / "legacy/impedance_Cu_Round_30.0mm.csv", delimiter="\t")
    col = "dipole Hor real" if plane == "x" else "Dipole Ver real"
    f_old, re_old = old["freq"].to_numpy(), old[col].to_numpy() * circumference
    k_join = np.interp(F_JOIN, f_new, re_new) / np.exp(np.interp(np.log(F_JOIN), np.log(f_old), np.log(re_old)))
    sel = f_new >= F_JOIN

    def re_z(f):
        f = np.asarray(f, float)
        a = np.abs(f)
        low = k_join * np.exp(np.interp(np.log(np.maximum(a, 1e-5)), np.log(f_old), np.log(re_old)))
        high = np.interp(a, f_new[sel], re_new[sel], right=re_new[-1])
        return np.sign(f) * np.where(a < F_JOIN, low, high)

    re_z.k_join = k_join
    return re_z


def transverse_growth(re_z, I_tot, E, Q, beta_avg, f0, M, sigma_z, f_max=40e9):
    """Growth rate [1/s] of every coupled-bunch mode mu = 0..M-1 (positive = unstable)."""
    q = Q % 1.0
    p_max = int(f_max / (M * f0)) + 1
    p = np.arange(-p_max, p_max + 1)
    rates = np.empty(M)
    for mu in range(M):
        fp = (p * M + mu + q) * f0
        x = 2 * np.pi * fp * sigma_z / c
        G = i0e(x**2)                      # exp(-x^2) I0(x^2)
        rates[mu] = -(I_tot * beta_avg * f0 / (2 * E)) * np.sum(re_z(fp) * G)
    return rates


# ── 2. Longitudinal, fundamental mode ────────────────────────────────────────

def resonator_re(f, f_r, R_c, Q_L):
    return R_c / (1 + (Q_L * (f / f_r - f_r / f)) ** 2)


def fundamental_mode(f_rf, n_cav, V_tot, V_cav, I_dc, R_over_Q_linac, Q_L, eta, E, f0, Qs, k_max=8):
    """Fastest fundamental-mode coupled-bunch growth rate (RPO model above). Returns a dict."""
    V_cav = max(V_cav, V_tot / n_cav)             # in-phase limit
    n_net = V_tot / V_cav
    N_f, N_d = (n_cav + n_net) / 2, (n_cav - n_net) / 2
    R_c = R_over_Q_linac / 2 * Q_L
    R_l = 2 * R_c
    delta = f_rf / (2 * Q_L) * I_dc * R_l / V_cav  # compensating detuning [Hz]
    groups = [(N_f, f_rf - delta), (N_d, f_rf + delta)]

    def re_z(f):
        return sum(N * resonator_re(f, fr, R_c, Q_L) for N, fr in groups if N > 0)

    fs = Qs * f0
    T0 = 1 / f0
    w_s = 2 * np.pi * fs
    ks = np.arange(-k_max, k_max + 1)
    rates = []
    for k in ks:
        fp, fm = f_rf + k * f0 + fs, f_rf - k * f0 - fs
        rates.append(I_dc * eta / (2 * E * T0 * w_s) * 2 * np.pi * (fp * re_z(fp) - fm * re_z(fm)))
    rates = np.array(rates)
    i = int(np.argmax(rates))
    return dict(rate=float(rates[i]), k=int(ks[i]), rates=rates, ks=ks, delta_f=delta,
                N_f=N_f, N_d=N_d, V_cav=V_cav, fs=fs, R_c=R_c, perturbative=bool(rates[i] < 0.5 * w_s))
