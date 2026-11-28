"""Build the toy ring for fast debugging (V23_PLAN.md step 7, A).

A ring with the booster's synchrotron tune, the booster's slip fraction
between the cavity and the line start (so the same longitudinal tilt
there), and its injected bunch (sigma_z, sigma_delta, emittances, N),
but damping in about 500 turns: sin(phi_s) 0.3 and 400 MHz (user
choice, 2026-11-27). Never used for a physics verdict.

The lattice is tapered (TAPER): magnets scaled to the local energy,
which the fast damping needs (U0 / E 2.3e-3 per turn).

Layout: straight A (line start at its centre), arc 1, straight B (the
cavity at its centre), arc 2. Arcs are 90 degree FODO cells, a multiple
of four per arc, so each arc is a first-order achromat and the
straights are dispersion-free. Straight cells have their own quads,
set for the fractional tunes. Knob names are those of the booster
lattice (TUNE_KNOBS, CHROMA_PAIRS, RF knobs).

The bending radius solves U0 = sin(phi_s) V with V from Qs; every
value of the parameter table comes from the 6d twiss of the ring
sliced as the simulation slices it.

    cd code && ../venv/bin/python _inputs/make_toy_ring.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import scipy.constants as cons
import xtrack as xt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _classes.utilities62 import SLICING  # noqa: E402

BOOSTER_TABLE = '_inputs/Booster_parameter_table.json'
BOOSTER_LATTICE = '_inputs/heb_ring_z_v261.json'
OUT_LATTICE = '_inputs/toy_ring.json'
OUT_TABLE = '_inputs/toy_parameter_table.json'

SIN_PHI_S = 0.3        # user choice, 2026-11-27
F_RF = 400e6           # Hz, user choice, 2026-11-27
N_ARC = 256            # arc cells in total; sets alpha_p with the radius
N_STRAIGHT = 12        # cells per straight
# Fractional tunes, from the straight cells. The booster 0.225 / 0.290,
# lowered 0.004 by the toy sawtooth, put 2 Qx + 2 Qy on 265 (y blow-up
# with quantum excitation, pilot 3407686): away from lines to 4th order.
Q_FRAC = (0.12, 0.27)
DQ = 2.0               # Q' of the booster lattice (V23_PLAN.md step 6)
LQ, LS, LD = 0.5, 0.2, 0.3   # m: quadrupole, sextupole, drift
K1_ARC = 4 * np.sin(np.pi / 8)  # thin-lens 90 degrees, start of the match
C_GAMMA = 8.846e-5     # m / GeV^3


def booster_slip_fraction():
    """(C - s_cavity) / C of the booster: slip from the cavity to the
    line end over the turn (uniform slip, V23_PLAN.md step 7)."""
    line = xt.Line.from_json(BOOSTER_LATTICE)
    cav = line.get_elements_of_type(xt.Cavity)[1][0]
    s_cav = line.get_s_position(cav)
    return 1 - s_cav / line.get_length()


def build(rho, n_arc2, energy):
    """Ring with bending radius rho [m], n_arc2 cells in arc 2."""
    env = xt.Environment()
    env.particle_ref = xt.Particles(mass0=xt.ELECTRON_MASS_EV, q0=-1,
                                    energy0=energy)
    theta = 2 * np.pi / (2 * N_ARC)
    lb = rho * theta
    lc = 2 * (LQ + LS + 2 * LD + lb)
    v = env.vars
    v['k1f1'] = K1_ARC / (LQ * lc)
    v['k1d1'] = -K1_ARC / (LQ * lc)
    v['k1fs'] = v['k1f1']._value
    v['k1ds'] = v['k1d1']._value
    for k in ('k2f1', 'k2f2', 'k2d1', 'k2d2'):
        v[k] = 0.0
    v['f_rev'] = 1.0
    v['harmonic_number'] = 1.0
    v['rf_voltage'] = 0.0      # MV
    v['rf_lag'] = 0.5
    env.new('mb', xt.Bend, length=lb, angle=theta, k0=theta / lb)
    env.new('db', xt.Drift, length=lb)
    env.new('d', xt.Drift, length=LD)
    env.new('ds', xt.Drift, length=LS)
    env.new('qf', xt.Quadrupole, length=LQ, k1='k1f1')
    env.new('qd', xt.Quadrupole, length=LQ, k1='k1d1')
    env.new('qfs', xt.Quadrupole, length=LQ, k1='k1fs')
    env.new('qds', xt.Quadrupole, length=LQ, k1='k1ds')
    for k in ('f1', 'f2', 'd1', 'd2'):
        env.new(f's{k}', xt.Sextupole, length=LS, k2=f'k2{k}')
    env.new('cavity', xt.Cavity, frequency='harmonic_number * f_rev',
            voltage='rf_voltage * 1e6', lag='rf_lag * 360')
    env.new('start', xt.Marker)

    def arc_cell(fam):
        return ['qf', f'sf{fam}', 'd', 'mb', 'd', 'qd', f'sd{fam}', 'd',
                'mb', 'd']

    straight = ['qfs', 'ds', 'd', 'db', 'd', 'qds', 'ds', 'd', 'db', 'd']
    half = N_STRAIGHT // 2
    arc1 = [e for k in range(N_ARC - n_arc2)
            for e in arc_cell(1 + k % 2)]
    arc2 = [e for k in range(n_arc2) for e in arc_cell(1 + k % 2)]
    comps = (['start'] + straight * half + arc1 + straight * half
             + ['cavity'] + straight * half + arc2 + straight * half)
    cell = env.new_line(name='cell', components=arc_cell(1))
    cell.particle_ref = env.particle_ref.copy()
    cell.build_tracker()
    # 90 degrees exactly: each arc (a multiple of four cells) an achromat
    cell.match(method='4d', vary=xt.VaryList(['k1f1', 'k1d1'], step=1e-8),
               targets=xt.TargetSet(qx=0.25, qy=0.25, tol=1e-10))
    line = env.new_line(name='toy', components=comps)
    line.particle_ref = env.particle_ref.copy()
    return line


def tune_and_chroma(line):
    """Fractional tunes from the straight quads, Q' from the sextupoles
    (f1 = f2, d1 = d2)."""
    t = line.twiss4d()
    targets = (int(t.qx) + Q_FRAC[0], int(t.qy) + Q_FRAC[1])
    line.match(method='4d', vary=xt.VaryList(['k1fs', 'k1ds'], step=1e-8),
               targets=xt.TargetSet(qx=targets[0], qy=targets[1],
                                    tol=1e-6))
    line.vars['k2f2'] = line.vars['k2f1']
    line.vars['k2d2'] = line.vars['k2d1']
    line.match(method='4d', vary=xt.VaryList(['k2f1', 'k2d1'], step=1e-6),
               targets=xt.TargetSet(dqx=DQ, dqy=DQ, tol=1e-4))
    for k in ('k2f2', 'k2d2'):
        line.vars[k] = line.vars[k]._value


def set_rf(line, qs, energy):
    """Harmonic, voltage and lag giving Qs and sin(phi_s); returns the
    voltage needed [V] (eta = alpha_p - 1 / gamma^2)."""
    t = line.twiss4d()
    gamma = energy / xt.ELECTRON_MASS_EV
    eta = t.momentum_compaction_factor - 1 / gamma**2
    f_rev = cons.c * line.particle_ref.beta0[0] / t.circumference
    h = round(F_RF / f_rev)
    cos_phi = np.sqrt(1 - SIN_PHI_S**2)
    volt = 2 * np.pi * energy * qs**2 / (h * eta * cos_phi)
    line.vars['f_rev'] = f_rev
    line.vars['harmonic_number'] = h
    line.vars['rf_voltage'] = volt / 1e6
    line.vars['rf_lag'] = 0.5 - np.arcsin(SIN_PHI_S) / (2 * np.pi)
    return volt


def main():
    table = json.load(open(BOOSTER_TABLE))['z']
    e_inj = table['ENERGY_INJECTION']
    qs = table['QS_INJECTION']
    frac = booster_slip_fraction()
    n_arc2 = 4 * round(frac * N_ARC / 4)
    print(f'Booster slip fraction cavity -> start {frac:.4f}; toy '
          f'{n_arc2 / N_ARC:.4f} ({n_arc2} of {N_ARC} arc cells)')

    rho = 300.0
    for it in range(30):
        line = build(rho, n_arc2, e_inj)
        line.build_tracker()
        volt = set_rf(line, qs, e_inj)
        u0 = SIN_PHI_S * volt
        rho_new = C_GAMMA * (e_inj / 1e9)**4 / (u0 / 1e9)
        print(f'  iteration {it}: rho {rho:.3f} m -> {rho_new:.3f} m, '
              f'V {volt / 1e6:.3f} MV')
        if abs(rho_new / rho - 1) < 1e-6:
            break
        rho = rho_new
    else:
        raise RuntimeError('bending radius did not converge')
    tune_and_chroma(line)
    volt = set_rf(line, qs, e_inj)

    sliced = line.copy()
    sliced.slice_thick_elements(slicing_strategies=SLICING)
    sliced.replace_all_repeated_elements()
    sliced.build_tracker()
    t4 = sliced.twiss4d(radiation_integrals=True)
    # Tapered as the simulation tapers it (TAPER): without it the
    # sawtooth orbit (U0 / E 2e-3) drives Jx below zero
    sliced.configure_radiation(model='mean')
    sliced.compensate_radiation_energy_loss()
    tw = sliced.twiss(method='6d', eneloss_and_damping=True)
    t_rev = tw.circumference / (cons.c * line.particle_ref.beta0[0])
    jx, _, js = tw.partition_numbers
    q = volt / tw.eneloss_turn
    acc = np.sqrt(2 * tw.eneloss_turn / (np.pi * tw.momentum_compaction_factor
                  * line.vars['harmonic_number']._value * e_inj)
                  * 2 * (np.sqrt(q**2 - 1) - np.arccos(1 / q)))
    e_ext = table['ENERGY_EXTRACTION']
    toy = {
        'CIRCUMFERENCE': tw.circumference,
        'NUMBER_BUNCHES': table['NUMBER_BUNCHES'],
        'BUNCH_POPULATION_FILLING': table['BUNCH_POPULATION_FILLING'],
        'ENERGY_INJECTION': e_inj,
        'ENERGY_EXTRACTION': e_ext,
        'NORM_EMITTANCE_X_INJECTION': table['NORM_EMITTANCE_X_INJECTION'],
        'NORM_EMITTANCE_Y_INJECTION': table['NORM_EMITTANCE_Y_INJECTION'],
        'BUNCH_LENGTH_INJECTION': table['BUNCH_LENGTH_INJECTION'],
        'ENERGY_SPREAD_INJECTION': table['ENERGY_SPREAD_INJECTION'],
        'EQ_EMITTANCE_X_EXTRACTION': tw.eq_gemitt_x * (e_ext / e_inj)**2,
        'QX': t4.qx, 'QY': t4.qy,
        'ALPHA_P': tw.momentum_compaction_factor,
        'I2': t4.rad_int_i2, 'I3': t4.rad_int_i3, 'I5': t4.rad_int_i5x,
        'RF_ENERGY_ACCEPTANCE_INJECTION': acc,
        'DAMPING_TIME_X_INJECTION': 2 * e_inj * t_rev / (jx * tw.eneloss_turn),
        'DAMPING_TIME_LONG_INJECTION': 2 * e_inj * t_rev / (js * tw.eneloss_turn),
        'RF_FREQUENCY': (line.vars['harmonic_number']._value
                         * line.vars['f_rev']._value),
        'RF_VOLTAGE_INJECTION': volt,
        'QS_INJECTION': tw.qs,
        'COUPLING': table['COUPLING'],
        'TAPER': 1,
    }
    toy = {k: float(v) for k, v in toy.items()}
    meta = {'description': 'Toy ring for fast debugging, from '
            '_inputs/make_toy_ring.py; not a physics model of the booster'}
    Path(OUT_TABLE).write_text(json.dumps({'metadata': meta, 'toy': toy},
                                          indent=1) + '\n')
    line.to_json(OUT_LATTICE)

    sig = toy['BUNCH_LENGTH_INJECTION']
    bets = tw.bets0
    print(f'C {tw.circumference:.2f} m, rho {rho:.2f} m, h '
          f'{line.vars["harmonic_number"]._value:.0f}, V {volt / 1e6:.3f} MV, '
          f'U0 {tw.eneloss_turn / 1e6:.3f} MeV (sin phi_s '
          f'{tw.eneloss_turn / volt:.4f}), Qs {tw.qs:.5f}')
    print(f'Q {t4.qx:.4f} / {t4.qy:.4f}, Q\' {t4.dqx:.3f} / {t4.dqy:.3f}, '
          f'alpha_p {tw.momentum_compaction_factor:.4e}')
    print(f'Damping (turns, amplitude) x {1 / tw.damping_constants_turns[0]:.0f}, '
          f's {1 / tw.damping_constants_turns[2]:.0f}; eq gemitt x '
          f'{tw.eq_gemitt_x:.3e} m, sigma_delta eq '
          f'{np.sqrt(tw.eq_gemitt_zeta / abs(bets)):.3e}')
    print(f'beta_s at start {bets:.4f} m: matched sigma_delta for sigma_z '
          f'{sig * 1e3:.1f} mm is {sig / abs(bets):.3e} (table '
          f'{toy["ENERGY_SPREAD_INJECTION"]:.3e}); sigma_z / lambda '
          f'{sig * toy["RF_FREQUENCY"] / cons.c:.4f}')
    print(f'Written {OUT_LATTICE}, {OUT_TABLE}')


if __name__ == '__main__':
    main()
