"""
Regenerate voltage_ramp_V in a cycle pickle when the momentum compaction changes.

Context
-------
The HEB ramp cycle (cycle_Z_overshoot_no_wigglers.pickle) was generated with
the old lattice (alpha_c = 7.13e-6).  The v26.1 lattice has alpha_c = 9.238e-6.
Because the RF voltage was originally set to give RF acceptance = 3% at injection
and ~1% at extraction, changing alpha_c at constant acceptance requires a new
voltage profile:

    delta_acc = sqrt( V * A(phi_s) / (pi * h * alpha_c * E) )

where  A(phi_s) = |2*cos(phi_s) + (2*phi_s - pi)*sin(phi_s)|
and    phi_s    = pi - arcsin(U0_SR / V)  (above-transition, SR loss only)

This script solves numerically for V_new(t) such that delta_acc is preserved
turn-by-turn.  The energy ramp (energy_ramp_eV) and all other fields are kept
unchanged.  Only voltage_ramp_V and phi_s are updated.

Physics parameters (ALPHA_C_NEW, C, F_RF, CGAMMA, I2) are read directly from
Booster_parameter_table.json and the same Cgamma/I2 as in utilities62.py, so
the SR loss formula is consistent with the map code.

Usage (run from code/ or code/_inputs/)
----------------------------------------
    python _inputs/remap_voltage_ramp.py
    python _inputs/remap_voltage_ramp.py --alpha_old 7.13e-6
    python _inputs/remap_voltage_ramp.py \\
        --input  _inputs/cycle_Z_overshoot_no_wigglers.pickle \\
        --output _inputs/cycle_Z_overshoot_no_wigglers_v261.pickle

The defaults resolve relative to the directory of this script, so the script
can also be called from any working directory.
"""

import pickle
import copy
import argparse
import json
import os
import numpy as np
from scipy.optimize import brentq

# ──────────────────────────────────────────────────────────────────────────────
# Paths (relative to this file so the script is location-independent)
# ──────────────────────────────────────────────────────────────────────────────
_HERE = os.path.dirname(os.path.abspath(__file__))

_DEFAULT_INPUT  = os.path.join(_HERE, 'cycle_Z_overshoot_no_wigglers.pickle')
_DEFAULT_OUTPUT = os.path.join(_HERE, 'cycle_Z_overshoot_no_wigglers_v261.pickle')
_PARAM_TABLE    = os.path.join(_HERE, 'Booster_parameter_table.json')

# ──────────────────────────────────────────────────────────────────────────────
# Load lattice parameters from parameter table (Z mode)
# ──────────────────────────────────────────────────────────────────────────────
with open(_PARAM_TABLE) as _f:
    _ptab = json.load(_f)['z']

ALPHA_C_NEW = _ptab['ALPHA_P']          # new momentum compaction
C           = _ptab['CIRCUMFERENCE']     # [m]
F_RF        = _ptab['RF_FREQUENCY']      # [Hz]
C_LIGHT     = 299792458.0
H           = F_RF * C / C_LIGHT         # harmonic number (~241 888)

# SR constants — must match utilities62.py
CGAMMA = 8.846e-5                        # [m/GeV^3]
I2     = _ptab['I2']                     # synchrotron integral [1/m]


# ──────────────────────────────────────────────────────────────────────────────
# Physics helpers
# ──────────────────────────────────────────────────────────────────────────────

def sr_loss_eV(E_eV):
    """SR energy loss per turn [eV].  Same formula as in utilities62.py."""
    return CGAMMA * (E_eV * 1e-9)**4 / (2.0 * np.pi) * I2 * 1e9


def bucket_A(phi_s):
    """
    Bucket area function for sinusoidal RF above transition, phi_s in (pi/2, pi).
    Returns |2*cos(phi_s) + (2*phi_s - pi)*sin(phi_s)|.
    Equals 2 for a stationary bucket (phi_s = pi) and 0 at phi_s = pi/2.
    """
    return abs(2.0 * np.cos(phi_s) + (2.0 * phi_s - np.pi) * np.sin(phi_s))


def rf_acceptance(V, phi_s, alpha_c, E_eV):
    """RF bucket half-height  delta_acc = dp/p."""
    return np.sqrt(V * bucket_A(phi_s) / (np.pi * H * alpha_c * E_eV))


def solve_V_new(U0, target_VA, V_guess):
    """
    Find V > U0 such that  V * A(pi - arcsin(U0/V)) = target_VA.

    f(V) = V*A(phi_s(V)) is monotonically increasing from 0 (at V=U0) to
    infinity, so brentq is always guaranteed to converge.
    """
    def f(V):
        phi_s = np.pi - np.arcsin(np.clip(U0 / V, 0.0, 1.0))
        return V * bucket_A(phi_s) - target_VA

    V_lo = U0 * 1.0001
    V_hi = max(V_guess * 5.0, U0 * 200.0)

    if f(V_lo) >= 0:
        raise ValueError(f"Lower bound already positive: f({V_lo:.3e}) = {f(V_lo):.3e}")
    if f(V_hi) <= 0:
        V_hi = U0 * 1e4
        if f(V_hi) <= 0:
            raise ValueError(f"Cannot bracket root at V_hi={V_hi:.3e}")

    return brentq(f, V_lo, V_hi, xtol=1.0, rtol=1e-10)


# ──────────────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--alpha_old', type=float, default=7.13e-6,
                        help='Momentum compaction of the source pickle (default: 7.13e-6)')
    parser.add_argument('--input',  default=_DEFAULT_INPUT,
                        help='Source pickle (default: cycle_Z_overshoot_no_wigglers.pickle)')
    parser.add_argument('--output', default=_DEFAULT_OUTPUT,
                        help='Output pickle (default: cycle_Z_overshoot_no_wigglers_v261.pickle)')
    args = parser.parse_args()

    alpha_c_old = args.alpha_old
    alpha_ratio = ALPHA_C_NEW / alpha_c_old

    print(f'Parameter table : {os.path.basename(_PARAM_TABLE)}')
    print(f'alpha_c  old    = {alpha_c_old:.6e}  (source pickle)')
    print(f'alpha_c  new    = {ALPHA_C_NEW:.6e}  (v26.1 lattice, ratio {alpha_ratio:.4f})')
    print(f'h               = {H:.1f}')
    print(f'I2              = {I2:.6e}  [1/m]')
    print()

    # ── Load ─────────────────────────────────────────────────────────────────
    with open(args.input, 'rb') as f:
        data = pickle.load(f)

    turn      = data['turn']
    energy_eV = np.asarray(turn['energy_ramp_eV'])
    V_old     = np.asarray(turn['voltage_ramp_V'])
    n         = len(energy_eV)
    print(f'Loaded {n} turns from {os.path.basename(args.input)}')

    # ── SR loss (consistent with map code) ───────────────────────────────────
    U0 = np.array([sr_loss_eV(E) for E in energy_eV])

    # ── Old phi_s and bucket area ─────────────────────────────────────────────
    phi_s_old = np.pi - np.arcsin(np.clip(U0 / V_old, 0.0, 1.0))
    A_old     = np.array([bucket_A(p) for p in phi_s_old])

    # delta_acc^2 * pi*h*alpha_c*E = V*A  =>  target = V_old*A_old * (alpha_c_new/alpha_c_old)
    target_VA = V_old * A_old * alpha_ratio

    # ── Solve turn-by-turn ───────────────────────────────────────────────────
    print('Solving V_new turn by turn ...')
    V_new = np.zeros(n)
    for i in range(n):
        V_new[i] = solve_V_new(U0[i], target_VA[i], V_old[i])
        if (i + 1) % 2000 == 0:
            print(f'  {i+1}/{n}  V = {V_new[i]/1e6:.3f} MV')

    phi_s_new = np.pi - np.arcsin(np.clip(U0 / V_new, 0.0, 1.0))

    # ── Acceptance check ─────────────────────────────────────────────────────
    delta_old = np.array([rf_acceptance(V_old[i], phi_s_old[i], alpha_c_old, energy_eV[i])
                          for i in range(n)])
    delta_new = np.array([rf_acceptance(V_new[i], phi_s_new[i], ALPHA_C_NEW, energy_eV[i])
                          for i in range(n)])
    max_err = np.max(np.abs(delta_new - delta_old) / delta_old)

    print()
    print('── Results ──────────────────────────────────────────────────────────')
    print(f'  V    injection:  {V_old[0]/1e6:.3f}  →  {V_new[0]/1e6:.3f} MV')
    print(f'  V    extraction: {V_old[-1]/1e6:.3f}  →  {V_new[-1]/1e6:.3f} MV')
    print(f'  V    max:        {V_old.max()/1e6:.3f}  →  {V_new.max()/1e6:.3f} MV')
    print(f'  phi_s inj [deg]: {np.rad2deg(phi_s_old[0]):.2f}  →  {np.rad2deg(phi_s_new[0]):.2f}')
    print(f'  phi_s ext [deg]: {np.rad2deg(phi_s_old[-1]):.2f}  →  {np.rad2deg(phi_s_new[-1]):.2f}')
    print(f'  acceptance inj:  {delta_old[0]*100:.2f}%  →  {delta_new[0]*100:.2f}%')
    print(f'  acceptance ext:  {delta_old[-1]*100:.2f}%  →  {delta_new[-1]*100:.2f}%')
    print(f'  max relative acceptance error: {max_err:.2e}')
    print()

    # ── Save ─────────────────────────────────────────────────────────────────
    data_new = copy.deepcopy(data)
    data_new['turn']['voltage_ramp_V'] = V_new
    data_new['turn']['phi_s']          = phi_s_new

    with open(args.output, 'wb') as f:
        pickle.dump(data_new, f)

    print(f'Saved: {args.output}')


if __name__ == '__main__':
    main()
