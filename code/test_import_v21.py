#!/usr/bin/env python3
"""
test_import_v21.py — Test import of v21 inputs (lattice + parameters) and
basic tracking for both origin='lattice' and origin='map'.

Run from code/ directory (no MPI needed):
    python test_import_v21.py
"""

import sys
import json
import numpy as np
from pathlib import Path

# ── colour helpers ────────────────────────────────────────────────────────────
OK  = lambda s: f"\033[32m✓ {s}\033[0m"
ERR = lambda s: f"\033[31m✗ {s}\033[0m"
WRN = lambda s: f"\033[33m⚠ {s}\033[0m"
HDR = lambda s: f"\n{'='*60}\n  {s}\n{'='*60}"

INPUT_DIR = Path(__file__).parent / '_inputs'
LATTICE   = INPUT_DIR / 'heb_ring_z_v261.json'
PARAMS    = INPUT_DIR / 'Booster_parameter_table.json'

errors = []

# ─────────────────────────────────────────────────────────────────────────────
print(HDR("1 — Parameter table: key mapping check"))
# ─────────────────────────────────────────────────────────────────────────────

with open(PARAMS) as f:
    ptab = json.load(f)

MODE = 'z'
p = ptab[MODE]

# Map new ALL_CAPS keys → variables used by utilities61
KEY_MAP = {
    'C'      : ('CIRCUMFERENCE',              1.0,   'm'),
    'Np'     : ('BUNCH_POPULATION_FILLING',   1.0,   'particles'),
    'Nb'     : ('NUMBER_BUNCHES',             1.0,   ''),
    'E_inj'  : ('ENERGY_INJECTION',           1.0,   'eV'),
    'epsnx'  : ('NORM_EMITTANCE_X_INJECTION', 1e-6,  'm (×1e-6 from μm·rad)'),
    'epsny'  : ('NORM_EMITTANCE_Y_INJECTION', 1e-6,  'm (×1e-6 from μm·rad)'),
    'sigmaz' : ('BUNCH_LENGTH_INJECTION',     1.0,   'm'),
    'sigmae' : ('ENERGY_SPREAD_INJECTION',    1.0,   ''),
    'Qx'     : ('QX',                         1.0,   ''),
    'Qy'     : ('QY',                         1.0,   ''),
    'alpha'  : ('ALPHA_P',                    1.0,   ''),
    'I2'     : ('I2',                         1.0,   ''),
    'I3'     : ('I3',                         1.0,   ''),
    'I5'     : ('I5',                         1.0,   ''),
    'Qs_inj' : ('QS_INJECTION',              1.0,   ''),
    'dpt_inj': ('RF_ENERGY_ACCEPTANCE_INJECTION', 1.0, ''),
    'E_inj_GeV': ('ENERGY_INJECTION',        1e-9,  'GeV'),
    'E_ext_GeV': ('ENERGY_EXTRACTION',       1e-9,  'GeV'),
}

# Keys NOT found in new table (were in old table)
MISSING_KEYS = ['chix', 'chiy']  # chromaticity — check below

params = {}
for name, (key, scale, unit) in KEY_MAP.items():
    if key in p:
        val = p[key] * scale
        params[name] = val
        print(OK(f"{name:12s} = {val:.6g}  [{unit}]  ← {key}"))
    else:
        print(ERR(f"{name:12s} ← '{key}' MISSING"))
        errors.append(f"param key missing: {key}")

# Search for chromaticity
print()
chrom_keys = [k for k in p if 'CHROM' in k or 'XI' in k or 'SEXT' in k.upper()]
if chrom_keys:
    print(WRN(f"Chromaticity-related keys: {chrom_keys}"))
else:
    print(WRN("chix / chiy not found in new parameter table — will use 0 or compute from lattice"))

# ─────────────────────────────────────────────────────────────────────────────
print(HDR("2 — Lattice: load + Twiss (origin='lattice')"))
# ─────────────────────────────────────────────────────────────────────────────

try:
    import xtrack as xt
    print(OK(f"xtrack imported (v{xt.__version__ if hasattr(xt,'__version__') else 'unknown'})"))
except ImportError as e:
    print(ERR(f"xtrack import failed: {e}"))
    sys.exit(1)

print(f"  Loading {LATTICE.name} ({LATTICE.stat().st_size/1e6:.1f} MB)...")
try:
    line = xt.Line.from_json(str(LATTICE))
    print(OK(f"Line loaded: {len(line.element_names)} elements"))
except Exception as e:
    print(ERR(f"Line.from_json failed: {e}"))
    errors.append(str(e))
    sys.exit(1)

# Check particle ref
try:
    pref = line.particle_ref
    print(OK(f"particle_ref: p0c={pref.p0c[0]:.4g} eV  "
             f"mass={pref.mass0:.4g} eV  "
             f"q={pref.q0[0]:.0f}"))
except Exception as e:
    print(WRN(f"particle_ref check: {e}"))

# Twiss
print("  Running Twiss...")
try:
    line.build_tracker()
    tw = line.twiss(method='4d')
    print(OK(f"Twiss 4d: Qx={tw.qx:.6f}  Qy={tw.qy:.6f}  alpha_p={tw.momentum_compaction_factor:.4e}"))
    # Compare with parameter table
    dQx = abs(tw.qx % 1 - params.get('Qx',0) % 1)
    dQy = abs(tw.qy % 1 - params.get('Qy',0) % 1)
    print(f"  Table:  Qx={params.get('Qx','?'):.6g}  Qy={params.get('Qy','?'):.6g}")
    if dQx < 0.05 and dQy < 0.05:
        print(OK(f"Tune fractional parts match table (ΔQx={dQx:.4f} ΔQy={dQy:.4f})"))
    else:
        print(WRN(f"Tune mismatch: ΔQx={dQx:.4f}  ΔQy={dQy:.4f}"))

    # Chromaticity from Twiss
    try:
        tw6 = line.twiss(method='6d', compute_chromatic_properties=True)
        print(OK(f"Twiss 6d: dqx={tw6.dqx:.4f}  dqy={tw6.dqy:.4f}  Qs={tw6.qs:.6f}"))
        params['chix'] = float(tw6.dqx)
        params['chiy'] = float(tw6.dqy)
        print(WRN("chix/chiy derived from Twiss (not in parameter table)"))
    except Exception as e:
        print(WRN(f"6d Twiss failed: {e} — chix/chiy will default to 0"))
        params['chix'] = 0.0
        params['chiy'] = 0.0

except Exception as e:
    print(ERR(f"Twiss failed: {e}"))
    errors.append(str(e))

# ─────────────────────────────────────────────────────────────────────────────
print(HDR("3 — One-turn map (origin='map')"))
# ─────────────────────────────────────────────────────────────────────────────

try:
    print("  Building xt.LineSegmentMap from Twiss + parameter table...")
    # Get Twiss at start of line for beta/alpha/dispersion
    tw_start = tw  # 4d twiss already computed
    idx = 0        # first element (reference point)
    betx  = float(tw_start['betx', 0])
    bety  = float(tw_start['bety', 0])
    alfx  = float(tw_start['alfx', 0])
    alfy  = float(tw_start['alfy', 0])
    dx    = float(tw_start['dx',   0])
    dy    = float(tw_start['dy',   0])

    # Detuning with amplitude from 6d Twiss (use getattr — xdeps table has no .get())
    det_xx = float(getattr(tw6, 'det_xx', 0.0))
    det_xy = float(getattr(tw6, 'det_xy', 0.0))
    det_yx = float(getattr(tw6, 'det_yx', 0.0))
    det_yy = float(getattr(tw6, 'det_yy', 0.0))

    # Damping rates and quantum excitation from SR integrals
    E0_eV    = params['E_inj']
    C        = params['C']
    alpha_p  = params['alpha']
    gamma    = E0_eV / (0.938e9 * 1836 / 1836 + 0.511e6)  # approximate for electrons
    gamma    = E0_eV / 0.511e6                              # relativistic gamma
    eneloss  = 1.0e9 * (params['I2'] * 8.85e-5 * (E0_eV/1e9)**4)  # rough SR energy loss [eV]
    rev_freq = 299792458.0 / C
    Vtot     = p['RF_VOLTAGE_INJECTION']
    freq_rf  = p['RF_FREQUENCY']
    lag_rf   = 180 - np.rad2deg(np.arcsin(eneloss / Vtot)) if Vtot > 0 else 180.0

    dam_x    = 2 / (p.get('DAMPING_TIME_X_INJECTION', 1e6) * rev_freq)
    dam_y    = dam_x  # same partition number assumption
    dam_pz   = 2 / (p.get('DAMPING_TIME_LONG_INJECTION', 1e6) * rev_freq)

    eq_ex = params['I5'] / (params['I2'] * 2 + params['I5'])  # rough equilibrium
    gauss_px  = np.sqrt(2 * dam_x * params['epsnx'] / betx) if betx > 0 else 0.0
    gauss_py  = np.sqrt(2 * dam_y * params['epsny'] / bety) if bety > 0 else 0.0
    gauss_pz  = np.sqrt(2 * dam_pz * params['sigmae']**2 / (alpha_p * params['sigmaz'])) if alpha_p > 0 else 0.0

    lsm = xt.LineSegmentMap(
        length=C,
        qx=params['Qx'],
        qy=params['Qy'],
        dqx=params.get('chix', 0.0),
        dqy=params.get('chiy', 0.0),
        momentum_compaction_factor=alpha_p,
        betx=betx, bety=bety,
        alfx=alfx, alfy=alfy,
        dx=dx,     dy=dy,
        det_xx=det_xx, det_xy=det_xy,
        det_yx=det_yx, det_yy=det_yy,
        damping_rate_x=dam_x,
        damping_rate_y=dam_y,
        damping_rate_zeta=0.0,
        damping_rate_pzeta=dam_pz,
        gauss_noise_ampl_px=gauss_px,
        gauss_noise_ampl_py=gauss_py,
        gauss_noise_ampl_pzeta=gauss_pz,
        energy_increment=-eneloss,
        longitudinal_mode='nonlinear',
        voltage_rf=[Vtot],
        frequency_rf=[freq_rf],
        lag_rf=[lag_rf],
    )
    print(OK(f"LineSegmentMap built: C={C:.0f} m  Qx={params['Qx']}  Vtot={Vtot/1e6:.2f} MV"))

    line_map = xt.Line(elements=[lsm])
    line_map.particle_ref = line.particle_ref.copy()
    line_map.build_tracker()
    print(OK("Map tracker built"))

    # Track 10 turns
    p_map = line_map.build_particles(
        x_norm=np.array([0.1]*5), y_norm=np.array([0.1]*5),
        delta=np.array([0.0]*5),
        nemitt_x=params['epsnx'], nemitt_y=params['epsny']
    )
    line_map.track(p_map, num_turns=10)
    alive = np.sum(p_map.state == 1)
    print(OK(f"Map tracking 10 turns: {alive}/5 alive  x_rms={np.std(p_map.x):.3e}  y_rms={np.std(p_map.y):.3e}"))

except Exception as e:
    print(ERR(f"One-turn map failed: {e}"))
    import traceback; traceback.print_exc()
    errors.append(str(e))

# ─────────────────────────────────────────────────────────────────────────────
print(HDR("4 — Lattice-mode tracking (origin='lattice')"))
# ─────────────────────────────────────────────────────────────────────────────

try:
    # Track a small bunch for 3 turns in lattice mode
    p_lat = line.build_particles(
        x_norm=np.random.randn(10) * 0.1,
        y_norm=np.random.randn(10) * 0.1,
        delta=np.random.randn(10) * params.get('sigmae', 1e-3),
        nemitt_x=params['epsnx'],
        nemitt_y=params['epsny'],
    )
    line.track(p_lat, num_turns=3)
    alive = np.sum(p_lat.state == 1)
    print(OK(f"Lattice tracking 3 turns: {alive}/10 particles alive"))
    if alive < 10:
        print(WRN(f"{10-alive} particles lost — check aperture or RF settings"))
except Exception as e:
    print(ERR(f"Lattice tracking failed: {e}"))
    errors.append(str(e))

# ─────────────────────────────────────────────────────────────────────────────
print(HDR("5 — Summary"))
# ─────────────────────────────────────────────────────────────────────────────

print("\nParameter mapping (utilities62 will use these):")
for k, v in params.items():
    print(f"  {k:12s} = {v:.6g}")

print()
if errors:
    print(f"\033[31m{len(errors)} error(s):\033[0m")
    for e in errors:
        print(f"  - {e}")
    sys.exit(1)
else:
    print(OK("All import tests passed"))
