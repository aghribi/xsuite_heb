"""Ramp cycle of a target ring scaled from a reference cycle
(V23_PLAN.md, rung 2), and the target parameter table at its injection
energy.

scaled_cycle() holds no machine constant: from a reference cycle and
its parameter table it writes the target cycle with
  (a) energy: E(t) / E(0) of the reference, from the target injection
      energy;
  (b) time: every phase keeps its length in longitudinal damping times.
      Both rings scale tau_s as E^-3 over the same energy ratio, so one
      factor, tau_s(inj) target / reference in turns, stretches the
      whole cycle;
  (c) voltage: Qs(t) / Qs(inj) of the reference. Qs^2 is proportional
      to eta V cos(phi_s) / E, so V cos(phi_s) = (V cos(phi_s))(inj)
      (E / E(inj)) (Qs / Qs(inj))^2 eta(inj) / eta, from the table
      voltage at injection, and V = sqrt((V cos(phi_s))^2
      + (U0(E) + dE / turn)^2), U0 = C_gamma E^4 I2 / (2 pi);
  phi_s = pi - arcsin((U0 + dE) / V), the convention of the other cycle
  files (not read by the simulation). Format and turn timing as
  make_cycle_v261.py (kinetic energy, turn n at the time of its start).

main() builds the toy cycle from cycle_Z_v261_hold4s.pickle: toy table
at 5 GeV x 20 / 45.6, tapered once at injection as the simulation does,
and checks the result against xtrack twiss (Qs, tau_s) at both ends.

    cd code && ../venv/bin/python _inputs/make_ramp_cycle.py [--plot DIR]
"""
import argparse
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import scipy.constants as cons
import xtrack as xt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_toy_ring import (  # noqa: E402
    BOOSTER_TABLE,
    OUT_LATTICE,
    OUT_TABLE,
    SLICING,
    parameter_table,
    set_rf,
)

REF_CYCLE = '_inputs/cycle_Z_v261_hold4s.pickle'
OUT_CYCLE = '_inputs/cycle_toy_ramp.pickle'
OUT_RAMP_TABLE = '_inputs/toy_ramp_parameter_table.json'
MASS = xt.ELECTRON_MASS_EV
# C_gamma = 4 pi r_e / (3 (m c^2)^3) [m / eV^3]
C_GAMMA = (4 * np.pi * cons.physical_constants['classical electron radius'][0]
           / (3 * MASS**3))


def energy_loss(energy, i2):
    """Energy loss per turn [eV] at total energy [eV], from I2 [1/m]."""
    return C_GAMMA * energy**4 * i2 / (2 * np.pi)


def turn_period(energy, circumference):
    """Revolution period [s] at total energy [eV]."""
    return circumference / (cons.c * np.sqrt(1 - (MASS / energy)**2))


def harmonic(table, energy):
    """Harmonic number of a table's RF at total energy [eV]."""
    return round(table['RF_FREQUENCY']
                 * turn_period(energy, table['CIRCUMFERENCE']))


def synchrotron(energy, volt, table):
    """Qs and sin(phi_s) along a cycle, linear bucket, from energy,
    voltage and the table's alpha_p, I2 and RF."""
    gain = np.gradient(energy)
    sin_phi = (energy_loss(energy, table['I2']) + gain) / volt
    eta = table['ALPHA_P'] - (MASS / energy)**2
    h = harmonic(table, energy[0])
    qs = np.sqrt(h * eta * volt * np.sqrt(1 - sin_phi**2)
                 / (2 * np.pi * energy))
    return qs, sin_phi


def damping_turns(table, energy):
    """Longitudinal damping time in turns at total energy [eV], from the
    table value at injection, scaled as E^-3."""
    e0 = table['ENERGY_INJECTION']
    return (table['DAMPING_TIME_LONG_INJECTION']
            / turn_period(e0, table['CIRCUMFERENCE'])
            * (e0 / energy)**3)


def scaled_cycle(ref, ref_table, table, source):
    """Cycle of the ring of `table` scaled from cycle `ref` of the ring
    of `ref_table` (see the module docstring). Returns the cycle dict."""
    e_ref = np.asarray(ref['turn']['energy_ramp_eV'], float) + MASS
    v_ref = np.asarray(ref['turn']['voltage_ramp_V'], float)
    qs_ref, _ = synchrotron(e_ref, v_ref, ref_table)

    e_inj = table['ENERGY_INJECTION']
    stretch = (damping_turns(table, e_inj)
               / damping_turns(ref_table, e_ref[0]))
    x = np.arange(round(stretch * (len(e_ref) - 1)) + 1) / stretch
    n_ref = np.arange(len(e_ref))
    energy = e_inj * np.interp(x, n_ref, e_ref) / e_ref[0]
    ratio = np.interp(x, n_ref, qs_ref / qs_ref[0])

    eta = table['ALPHA_P'] - (MASS / energy)**2
    u = energy_loss(energy, table['I2']) + np.gradient(energy)
    v_cos = (np.sqrt(table['RF_VOLTAGE_INJECTION']**2 - u[0]**2)
             * energy / e_inj * ratio**2 * eta[0] / eta)
    volt = np.hypot(v_cos, u)
    period = turn_period(energy, table['CIRCUMFERENCE'])
    turn = {'turn_ramp': np.arange(len(x)),
            'time_ramp_s': np.r_[0.0, np.cumsum(period[:-1])],
            'energy_ramp_eV': energy - MASS,
            'voltage_ramp_V': volt,
            'phi_s': np.pi - np.arcsin(u / volt)}
    meta = {'design': f'scaled from {source}: E / E(0), length in tau_s, '
            'Qs / Qs(0) of the reference', 'source_file': source,
            'stretch_turns': stretch,
            'circumference_m': table['CIRCUMFERENCE'],
            'n_turns': len(x), 'made_by': '_inputs/make_ramp_cycle.py',
            'phi_s': 'pi - arcsin((U0 + dE) / V)'}
    return {'turn': turn, 'meta': meta}


def phases(energy):
    """Turns of the end of the flat bottom and of the ramp."""
    return (int(np.flatnonzero(energy > energy[0] * (1 + 1e-9))[0] - 1),
            int(np.flatnonzero(energy >= energy.max() * (1 - 1e-9))[0]))


def twiss_at(energy, volt, u0, table):
    """Toy line at total energy [eV], voltage [V] and lag from u0 [eV],
    tapered at injection: 6d twiss with mean radiation."""
    line = xt.Line.from_json(OUT_LATTICE)
    line.particle_ref = xt.Particles(mass0=MASS, q0=-1,
                                     energy0=table['ENERGY_INJECTION'])
    line.build_tracker()
    set_rf(line, table['QS_INJECTION'], table['ENERGY_INJECTION'],
           energy_loss(table['ENERGY_INJECTION'], table['I2']))
    sliced = line.copy()
    sliced.slice_thick_elements(slicing_strategies=SLICING)
    sliced.replace_all_repeated_elements()
    sliced.build_tracker()
    sliced.configure_radiation(model='mean')
    sliced.compensate_radiation_energy_loss()
    sliced.configure_radiation(model=None)
    sliced.particle_ref = xt.Particles(mass0=MASS, q0=-1, energy0=energy)
    sliced.vars['rf_voltage'] = volt / 1e6
    sliced.vars['rf_lag'] = 0.5 - np.arcsin(u0 / volt) / (2 * np.pi)
    sliced.configure_radiation(model='mean')
    return sliced.twiss(method='6d', eneloss_and_damping=True)


def plot(cyc, ref, ref_table, table, out_dir):
    """Energy, voltage and Qs ratio of both cycles against time in
    longitudinal damping times at injection."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(3, 1, figsize=(8, 7), sharex=True)
    for c, tab, lab in ((ref, ref_table, 'reference'), (cyc, table, 'toy')):
        e = np.asarray(c['turn']['energy_ramp_eV'], float) + MASS
        v = np.asarray(c['turn']['voltage_ramp_V'], float)
        qs, _ = synchrotron(e, v, tab)
        n = np.arange(len(e)) / damping_turns(tab, e[0])
        axes[0].plot(n, e / e[0], label=lab)
        axes[1].plot(n, v / v[0], label=lab)
        axes[2].plot(n, qs / qs[0], '--' if lab == 'toy' else '-',
                     label=lab)
    for ax, y in zip(axes, ('E / E(0)', 'V / V(0)', 'Qs / Qs(0)')):
        ax.set_ylabel(y)
        ax.legend(fontsize=8)
    axes[2].set_xlabel('turn / tau_s(injection)')
    fig.suptitle(f"{cyc['meta']['design']}", fontsize=8)
    fig.tight_layout()
    out = Path(out_dir) / f'{Path(OUT_CYCLE).stem}.png'
    fig.savefig(out, dpi=130)
    print(f'wrote {out}')


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--plot', metavar='DIR', help='also write a figure')
    a = ap.parse_args()

    booster = json.loads(Path(BOOSTER_TABLE).read_text())['z']
    toy_top = json.loads(Path(OUT_TABLE).read_text())['toy']
    # The repository's own cycle file, as the simulation reads it
    ref = pickle.loads(Path(REF_CYCLE).read_bytes())
    e_ref = np.asarray(ref['turn']['energy_ramp_eV'], float) + MASS
    e_inj = toy_top['ENERGY_INJECTION'] * e_ref[0] / e_ref.max()
    e_top = toy_top['ENERGY_INJECTION']

    line = xt.Line.from_json(OUT_LATTICE)
    line.particle_ref = xt.Particles(mass0=MASS, q0=-1, energy0=e_inj)
    line.build_tracker()
    qs = booster['QS_INJECTION']
    volt = set_rf(line, qs, e_inj, energy_loss(e_inj, toy_top['I2']))
    table, tw, _ = parameter_table(line, booster, e_inj, e_top, volt)
    meta = {'description': 'Toy ring at the ramp injection energy (5 GeV '
            'x booster E(0) / E(top)), from _inputs/make_ramp_cycle.py; '
            'not a physics model of the booster'}
    Path(OUT_RAMP_TABLE).write_text(json.dumps({'metadata': meta,
                                                'toy': table}, indent=1)
                                    + '\n')

    cyc = scaled_cycle(ref, booster, table, REF_CYCLE)
    Path(OUT_CYCLE).write_bytes(pickle.dumps(cyc))
    t = cyc['turn']
    e = t['energy_ramp_eV'] + MASS
    v = t['voltage_ramp_V']
    print(f'wrote {OUT_RAMP_TABLE}, {OUT_CYCLE}: {len(e)} turns, '
          f'{t["time_ramp_s"][-1] * 1e3:.2f} ms, E {e[0] / 1e9:.5f} to '
          f'{e.max() / 1e9:.5f} GeV, V {v[0] / 1e6:.3f} to '
          f'{v[-1] / 1e6:.3f} MV, stretch {cyc["meta"]["stretch_turns"]:.4f}')

    # Builder check: (a) energy ratio, (b) phase lengths in tau_s,
    # (c) Qs ratio; Qs and tau_s at both ends from twiss, not from the
    # builder's own formulas.
    print(f'(a) E(top) / E(0): toy {e.max() / e[0]:.6f}, reference '
          f'{e_ref.max() / e_ref[0]:.6f}')
    for lab, ee, tab in (('reference', e_ref, booster), ('toy', e, table)):
        fb, rp = phases(ee)
        ts_i, ts_t = damping_turns(tab, ee[0]), damping_turns(tab, ee.max())
        print(f'(b) {lab:9s}: flat bottom {fb + 1} turns = '
              f'{(fb + 1) / ts_i:.4f} tau_s(inj); ramp {rp - fb} = '
              f'{(rp - fb) / ts_t:.4f} tau_s(top); flat top '
              f'{len(ee) - 1 - rp} = {(len(ee) - 1 - rp) / ts_t:.4f} '
              'tau_s(top)')
    qs_r, _ = synchrotron(e_ref, np.asarray(ref['turn']['voltage_ramp_V'],
                                            float), booster)
    qs_t, _ = synchrotron(e, v, table)
    print(f'(c) Qs(top) / Qs(0): toy {qs_t[-1] / qs_t[0]:.6f}, reference '
          f'{qs_r[-1] / qs_r[0]:.6f}')
    for lab, n in (('injection', 0), ('top', len(e) - 1)):
        u0 = energy_loss(e[n], table['I2'])
        tw = twiss_at(e[n], v[n], u0, table)
        print(f'twiss at {lab:9s}: Qs {tw.qs:.6f} (cycle {qs_t[n]:.6f}), '
              f'tau_s {1 / tw.damping_constants_turns[2]:.0f} turns '
              f'(table scaling {damping_turns(table, e[n]):.0f}), U0 '
              f'{tw.eneloss_turn / 1e3:.3f} keV (I2 {u0 / 1e3:.3f})')
    if a.plot:
        plot(cyc, ref, booster, table, a.plot)


if __name__ == '__main__':
    main()
