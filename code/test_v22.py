#!/usr/bin/env python3
"""
V22 test suite — runs the V21 suite plus the RF-frequency override checks.

Run from code/ directory:
    python test_v22.py --stage static
    python test_v22.py --stage physics          # xtrack, ~2 min: lattice vs map vs analytic Qs
    python test_v22.py --stage runtime --h5 <path/to/output_combined.h5> [--rf_freq 600e6]

Checklist Stage 1 — source (in addition to S01–S14, P01–P05 of test_v21):
  [V01]  run_simulation.py has --rf_freq and --sigmaz, forwarded as rf_freq_override / sigmaz_override
  [V02]  _set_params rescales Qs ∝ sqrt(f) when the RF frequency is overridden
  [V03]  _set_line_param drives the lattice RF knobs (f_rev, harmonic_number, rf_voltage, rf_lag)
  [V04]  experiment ID carries an _f{MHz} tag when the RF frequency is overridden
  [V05]  scaled wake files exist for 800 / 650 / 600 MHz (same_gradient, same_count)

Checklist Stage 3 — physics (xtrack, no MPI):
  [X01]  lattice 6D Qs == map Qs within 0.5 % at 800 / 650 / 600 MHz
  [X02]  lattice 6D Qs == analytic Qs within 0.5 %
  [X03]  lattice closed-orbit zeta within 0.1 mm (U0-compensating lag)

Checklist Stage 2 — runtime HDF5 (in addition to R01–R10):
  [V10]  inputs/freq == --rf_freq (when given)
  [V11]  moments/Q_s == table Qs * sqrt(f / 800 MHz) (when given)
"""
import sys
import argparse
from pathlib import Path

import test_v21 as t21
from test_v21 import check, summary

F_TABLE = 800e6


def run_static_checks_v22():
    t21.run_static_checks()
    print("\n--- Stage 1c: v22 RF-frequency override ---")
    u = Path("_classes/utilities62.py").read_text()
    r = Path("run_simulation.py").read_text()
    em = Path("_classes/experiment_manager.py").read_text()

    check("V01  --rf_freq/--sigmaz CLI forwarded as overrides",
          all(s in r for s in ["'--rf_freq'", "'--sigmaz'", "'rf_freq_override': args.rf_freq",
                               "'sigmaz_override': args.sigmaz",
                               "'rf_freq_override': config.get('rf_freq_override')"]))
    check("V02  Qs rescaled ∝ sqrt(f) on RF override",
          "self.Qs = self.Qs * np.sqrt(self.freq / f_table)" in u)
    check("V03  lattice RF knobs driven from run parameters",
          all(s in u for s in ["line.vars['f_rev']", "line.vars['harmonic_number']",
                               "line.vars['rf_voltage']", "line.vars['rf_lag']"]))
    check("V04  exp_id has _f{MHz} tag on RF override", "rf_tag" in em and "_f{int(round(rf_freq / 1e6))}" in em)
    wake_dir = Path("_inputs/wake_scaled")
    expected = ["heb_wake_rf800_ref.csv"] + [f"heb_wake_rf{f}_{v}.csv" for f in (650, 600)
                                             for v in ("same_gradient", "same_count")]
    missing = [n for n in expected if not (wake_dir / n).exists()]
    check("V05  scaled wake files present", not missing, "missing: " + ", ".join(missing) if missing else "5 files")


def run_physics_checks():
    """Same knob logic as _set_line_param, checked against the map and the analytic Qs."""
    import json
    import numpy as np
    import xtrack as xt
    from scipy import constants as cons
    sys.path.insert(0, "_classes")
    import rf_scaling as rs

    print("\n--- Stage 3: lattice vs map vs analytic (xtrack) ---")
    p = json.load(open("_inputs/Booster_parameter_table.json"))["z"]
    C, V, E = p["CIRCUMFERENCE"], p["RF_VOLTAGE_INJECTION"], p["ENERGY_INJECTION"]
    U0 = 8.846e-05 * (E * 1e-9) ** 4 / 2 / np.pi * p["I2"] * 1e9
    base = xt.Line.from_json("_inputs/heb_ring_z_v261.json")
    for f in (800e6, 650e6, 600e6):
        line = base.copy()
        f_rev = line.particle_ref.beta0[0] * cons.c / C
        line.vars["f_rev"] = f_rev
        line.vars["harmonic_number"] = f / f_rev
        line.vars["rf_voltage"] = V / 1e6
        line.vars["rf_lag"] = 0.5 - np.arcsin(min(U0 / V, 1.0)) / (2 * np.pi)
        line.build_tracker()
        line.configure_radiation(model="mean")
        tw = line.twiss(method="6d", eneloss_and_damping=True)
        seg = xt.LineSegmentMap(length=C, qx=tw.qx, qy=tw.qy, betx=100, bety=100,
                                momentum_compaction_factor=p["ALPHA_P"], longitudinal_mode="nonlinear",
                                voltage_rf=[V], frequency_rf=[f],
                                lag_rf=[180 - np.rad2deg(np.arcsin(tw.eneloss_turn / V))],
                                energy_increment=-tw.eneloss_turn)
        lm = xt.Line(elements=[seg])
        lm.particle_ref = line.particle_ref.copy()
        lm.build_tracker()
        qs_map = lm.twiss(method="6d").qs
        qs_an = rs.rf_point(f, V, E, U0, p, p["ENERGY_SPREAD_INJECTION"], integer_h=False)["Qs"]
        tag = f"{f/1e6:.0f} MHz"
        check(f"X01  {tag}: lattice Qs == map Qs", abs(tw.qs / qs_map - 1) < 5e-3, f"{tw.qs:.5f} vs {qs_map:.5f}")
        check(f"X02  {tag}: lattice Qs == analytic", abs(tw.qs / qs_an - 1) < 5e-3, f"{tw.qs:.5f} vs {qs_an:.5f}")
        check(f"X03  {tag}: closed-orbit zeta ~ 0", abs(tw.zeta[0]) < 1e-4, f"{tw.zeta[0]*1e3:.4f} mm")


def run_runtime_checks_v22(h5_path, scenario, rf_freq):
    t21.run_runtime_checks(h5_path, scenario)
    if rf_freq is None:
        return
    import h5py
    import numpy as np
    with h5py.File(h5_path, "r") as f:
        freq = float(f["inputs"]["freq"][()]) if "freq" in f["inputs"] else None
        check("V10  inputs/freq == --rf_freq", freq is not None and abs(freq / rf_freq - 1) < 1e-9, f"{freq}")
        if "moments" in f and "Q_s" in f["moments"]:
            qs = float(f["moments"]["Q_s"][()])
            qs_exp = t21_qs_table() * np.sqrt(rf_freq / F_TABLE)
            check("V11  moments/Q_s rescaled", abs(qs / qs_exp - 1) < 1e-6, f"{qs:.5f} vs {qs_exp:.5f}")


def t21_qs_table():
    import json
    return json.load(open("_inputs/Booster_parameter_table.json"))["z"]["QS_INJECTION"]


def main():
    ap = argparse.ArgumentParser(description="V22 test suite")
    ap.add_argument("--stage", choices=["static", "physics", "runtime", "all"], default="static")
    ap.add_argument("--h5", type=str, default=None)
    ap.add_argument("--scenario", type=str, default="tmci", choices=["tmci", "ramp", "interplay"])
    ap.add_argument("--rf_freq", type=float, default=None)
    args = ap.parse_args()

    if args.stage in ("static", "all"):
        run_static_checks_v22()
    if args.stage in ("physics", "all"):
        run_physics_checks()
    if args.stage in ("runtime", "all"):
        run_runtime_checks_v22(args.h5, args.scenario, args.rf_freq)
    sys.exit(0 if summary() else 1)


if __name__ == "__main__":
    main()
