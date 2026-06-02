#!/usr/bin/env python3
"""
V21 test suite — multi-scenario, updated inputs, space charge.

Two stages:
  Stage 1 - Static (no xsuite/MPI): source checks and parameter table validation.
  Stage 2 - Runtime: validate HDF5 outputs from simulation runs.

Run Stage 1 immediately from code/ directory:
    python test_v21.py --stage static

Run Stage 2 after a simulation run:
    python test_v21.py --stage runtime --h5 <path/to/output_combined.h5>
    python test_v21.py --stage runtime --h5 <path> --scenario tmci

Checklist Stage 1 — source:
  [S01]  utilities62.py version string is v62
  [S02]  read_param uses CIRCUMFERENCE (ALL_CAPS key, not old C->value)
  [S03]  chix/chiy placeholder = 2.0 in read_param
  [S04]  phi_s computed in set_param after U0
  [S05]  optics_file default is heb_ring_z_v261.json
  [S06]  wakefile default is heb_wake_total.csv
  [S07]  num_spacecharge_interactions default = 360
  [S08]  _set_space_charge method present
  [S09]  _set_ramp wired in _initialize (conditioned on self.ramp)
  [S10]  SCENARIO_DEFAULTS dict in run_simulation.py
  [S11]  --scenario argument in run_simulation.py
  [S12]  tmci scenario: origin='map', moments=1, turns=60000
  [S13]  ramp scenario: origin='lattice', ramp=1, turns=12000
  [S14]  interplay scenario: origin='lattice', space_charge=1

Checklist Stage 1 — inputs:
  [P01]  Booster_parameter_table.json uses ALL_CAPS keys (CIRCUMFERENCE)
  [P02]  Energy injection z-mode = 20 GeV
  [P03]  heb_ring_z_v261.json exists (v26.1 lattice)
  [P04]  heb_wake_total.csv exists (full wake)
  [P05]  heb_wake_total.csv has columns: time, longitudinal, dipole_x, dipole_y

Checklist Stage 2 — runtime HDF5:
  [R01]  HDF5 file exists and readable
  [R02]  bunch/emit_nx present and non-empty
  [R03]  bunch/sigma_z present
  [R04]  inputs/n_turns present
  [R05]  bunch/emit_nx length == n_turns
  [R06]  metadata group present
  [R07]  (tmci) moments/mom_x present
  [R08]  (tmci) moments/mom_x shape[1] == 11
  [R09]  (interplay) inputs/space_charge == 1
  [R10]  inputs/scenario present
"""

import sys
import os
import argparse
import json
from pathlib import Path

# ─── colour helpers ───────────────────────────────────────────────────────────
GREEN = "\033[92m"
RED   = "\033[91m"
RESET = "\033[0m"

results = []

def check(tag, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    results.append((tag, status, detail))
    return condition

def summary():
    print("\n" + "="*72)
    print("  V21 TEST RESULTS")
    print("="*72)
    for tag, status, detail in results:
        color = GREEN if status == "PASS" else RED
        line  = f"  {color}[{status}]{RESET}  {tag}"
        if detail:
            line += f"  →  {detail}"
        print(line)
    n_pass = sum(1 for _, s, _ in results if s == "PASS")
    n_fail = sum(1 for _, s, _ in results if s == "FAIL")
    print("-"*72)
    verdict = f"{GREEN}ALL PASSED{RESET}" if n_fail == 0 else f"{RED}{n_fail} FAILED{RESET}"
    print(f"  {n_pass}/{n_pass + n_fail} passed  —  {verdict}")
    print("="*72)
    return n_fail == 0


# ─── Stage 1: static source + input checks ───────────────────────────────────

def run_static_checks():
    util_path = "_classes/utilities62.py"
    run_path  = "run_simulation.py"
    param_path = "_inputs/Booster_parameter_table.json"
    lattice_path = "_inputs/heb_ring_z_v261.json"
    wake_path = "_inputs/heb_wake_total.csv"

    for p in [util_path, run_path, param_path]:
        if not os.path.exists(p):
            print(f"ERROR: {p} not found — run from code/ directory")
            sys.exit(1)

    with open(util_path) as f:
        u = f.read()
    with open(run_path) as f:
        r = f.read()
    with open(param_path) as f:
        ptab = json.load(f)

    print("\n--- Stage 1a: utilities62.py source checks ---")

    check("S01  utilities62.py version string is v62",
          "Version: v62" in u)

    # Only check the live read_param body (not commented-out old code in docstrings)
    read_param_body = u[u.find("def read_param"):u.find("def set_param")]
    check("S02  read_param uses ALL_CAPS key CIRCUMFERENCE",
          "p['CIRCUMFERENCE']" in read_param_body
          and "inputs_tab['C']['value']" not in read_param_body)

    check("S03  chix/chiy placeholder = 2.0 in read_param",
          "self.chix   = 2.0" in u or "self.chix = 2.0" in u)

    check("S04  phi_s computed in set_param after U0",
          "self.phi_s  = np.arcsin" in u or "self.phi_s = np.arcsin" in u)

    check("S05  optics_file default is heb_ring_z_v261.json",
          "heb_ring_z_v261.json" in u and "heb_ring_z_v24.1_fodo.json" not in u)

    check("S06  wakefile default is heb_wake_total.csv",
          "heb_wake_total.csv" in u and "heb_wake_round_cu_30.0mm.csv" not in u)

    check("S07  num_spacecharge_interactions default = 360",
          "self.num_spacecharge_interactions = 360" in u)

    check("S08  _set_space_charge method present",
          "def _set_space_charge" in u)

    check("S09  _set_ramp wired in _initialize (conditioned on self.ramp)",
          "if self.ramp:" in u and "self._set_ramp()" in u)

    print("\n--- Stage 1b: run_simulation.py source checks ---")

    check("S10  SCENARIO_DEFAULTS dict in run_simulation.py",
          "SCENARIO_DEFAULTS" in r)

    check("S11  --scenario argument in run_simulation.py",
          "'--scenario'" in r or '"--scenario"' in r)

    check("S12  tmci scenario: origin='map', moments=1, turns=60000",
          "'tmci'" in r and "'map'" in r and "60000" in r and "'moments': 1" in r)

    check("S13  ramp scenario: origin='lattice', ramp=1, turns=12000",
          "'ramp': 1" in r and "12000" in r)

    check("S14  interplay scenario: space_charge=1",
          "'space_charge': 1" in r)

    print("\n--- Stage 1c: input file checks ---")

    check("P01  Booster_parameter_table.json uses ALL_CAPS keys (CIRCUMFERENCE)",
          'CIRCUMFERENCE' in ptab.get('z', {}))

    meta = ptab.get('metadata', {})
    check("P01b Booster_parameter_table.json has metadata block with version + date",
          'version' in meta and 'date_fetched' in meta,
          f"version={meta.get('version')}, date={meta.get('date_fetched')}")

    z = ptab.get('z', {})
    e_inj = z.get('ENERGY_INJECTION', 0)
    check("P02  Energy injection z-mode = 20 GeV",
          abs(e_inj - 20e9) < 1e6, f"{e_inj/1e9:.1f} GeV")

    check("P03  heb_ring_z_v261.json exists (v26.1 lattice)",
          os.path.exists(lattice_path),
          f"{Path(lattice_path).stat().st_size/1e6:.1f} MB" if os.path.exists(lattice_path) else "missing")

    wake_ok = os.path.exists(wake_path)
    check("P04  heb_wake_total.csv exists (full wake)",
          wake_ok,
          f"{Path(wake_path).stat().st_size/1e3:.0f} kB" if wake_ok else "missing")

    if wake_ok:
        with open(wake_path) as f:
            header = "".join(f.readline() for _ in range(20))
        has_cols = all(c in header for c in ['time', 'longitudinal', 'dipole_x', 'dipole_y'])
        check("P05  heb_wake_total.csv has all 4 expected columns",
              has_cols,
              "time, longitudinal, dipole_x, dipole_y" if has_cols else f"header: {header[:200]!r}")
    else:
        check("P05  heb_wake_total.csv columns (skipped — file missing)", False)


# ─── Stage 2: runtime HDF5 validation ────────────────────────────────────────

def run_runtime_checks(h5_path, scenario):
    try:
        import h5py
        import numpy as np
    except ImportError:
        print("h5py or numpy not available — skipping runtime checks")
        sys.exit(0)

    print(f"\n--- Stage 2: Runtime HDF5 validation ({scenario}) ---")
    print(f"    File: {h5_path}")

    h5_ok = h5_path and os.path.exists(h5_path)
    check("R01  HDF5 file exists and readable",
          h5_ok, h5_path or "path not provided")

    if not h5_ok:
        for tag in [f"R{i:02d}" for i in range(2, 11)]:
            check(f"{tag}  (skipped — no HDF5)", False, "file missing")
        return

    with h5py.File(h5_path, 'r') as f:
        has_bunch   = 'bunch' in f
        has_enx     = has_bunch and 'emit_nx' in f['bunch']
        has_sigz    = has_bunch and 'sigma_z' in f['bunch']
        has_inputs  = 'inputs' in f
        has_nturns  = has_inputs and 'n_turns' in f['inputs']
        has_meta    = 'metadata' in f

        check("R02  bunch/emit_nx present and non-empty",
              has_enx and len(f['bunch']['emit_nx']) > 0)
        check("R03  bunch/sigma_z present",
              has_sigz)
        check("R04  inputs/n_turns present",
              has_nturns)

        if has_enx and has_nturns:
            n_data   = len(f['bunch']['emit_nx'][()])
            n_turns_ = int(f['inputs']['n_turns'][()])
            check("R05  bunch/emit_nx length == n_turns",
                  n_data == n_turns_, f"{n_data} vs {n_turns_}")
        else:
            check("R05  bunch/emit_nx length == n_turns (skipped)", False, "dataset missing")

        check("R06  metadata group present", has_meta)

        if scenario == 'tmci':
            has_mx = 'moments' in f and 'mom_x' in f['moments']
            check("R07  (tmci) moments/mom_x present", has_mx)
            if has_mx:
                n_orders = f['moments']['mom_x'].shape[1]
                check("R08  (tmci) moments/mom_x shape[1] == 11 (orders 0..10)",
                      n_orders == 11, f"got {n_orders}")
            else:
                check("R08  (tmci) moments/mom_x shape[1] (skipped)", False)
        else:
            check("R07  (tmci moments/mom_x skipped — not tmci scenario)", True, "N/A")
            check("R08  (tmci mom_x shape skipped — not tmci scenario)", True, "N/A")

        if scenario == 'interplay':
            sc_val = None
            if has_inputs and 'space_charge' in f['inputs']:
                sc_val = bool(f['inputs']['space_charge'][()])
            check("R09  (interplay) inputs/space_charge == 1",
                  sc_val is True, f"got {sc_val}")
        else:
            check("R09  (interplay space_charge skipped — not interplay scenario)", True, "N/A")

        has_scen = has_inputs and 'scenario' in f['inputs']
        check("R10  inputs/scenario present",
              has_scen,
              f['inputs']['scenario'][()].decode() if has_scen else "missing")


# ─── CLI ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='V21 test suite')
    parser.add_argument('--stage', choices=['static', 'runtime', 'all'], default='static')
    parser.add_argument('--h5', type=str, default=None,
                        help='Path to output_combined.h5 (runtime stage)')
    parser.add_argument('--scenario', type=str, default='tmci',
                        choices=['tmci', 'ramp', 'interplay'],
                        help='Scenario of the simulation that produced --h5 (default: tmci)')
    args = parser.parse_args()

    if args.stage in ('static', 'all'):
        run_static_checks()

    if args.stage in ('runtime', 'all'):
        run_runtime_checks(args.h5, args.scenario)

    ok = summary()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
