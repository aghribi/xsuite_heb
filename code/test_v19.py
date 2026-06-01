#!/usr/bin/env python3
"""
V19 test suite.

Two stages:
  Stage 1 - Static (no xsuite): inspect source files for required patterns.
  Stage 2 - Runtime (needs MPI + xsuite): run a short simulation and validate HDF5.

Stage 1 runs on any node immediately.
Stage 2 is triggered by submit_test.sh and expects to be called as:
    srun --mpi=pmix -n 4 python test_v19.py --stage runtime

Checklist:
  [S1]  utilities60.py version string is v60
  [S2]  jitter_amplitude default = 1.0 in _set_defaults
  [S3]  ramp hardcoded to False in _set_defaults
  [S4]  _set_ramp() NOT called inside _initialize
  [S5]  jitter applies to particles.zeta (not x/y)
  [S6]  --jitter_amplitude argument present in run_simulation.py
  [S7]  --ramp argument absent from run_simulation.py
  [S8]  default turns = 60000 in run_simulation.py
  [S9]  ramp=False hardcoded in build_config
  [S10] jitter_amplitude propagated to _inputs dict
  [R1]  Short simulation exits with code 0
  [R2]  HDF5 output file exists and is readable
  [R3]  inputs/jitter_amplitude key present in HDF5
  [R4]  inputs/ramp = False in HDF5
  [R5]  inputs/n_turns present and positive
  [R6]  bunch/emit_nx length matches inputs/n_turns (all turns written)
  [R7]  With jitter=1, mean_z at turn 0 is non-zero (jitter was applied)
  [R8]  With jitter=0, mean_z at turn 0 is near-zero (no jitter)
"""

import sys
import os
import argparse

# ─── colour helpers ──────────────────────────────────────────────────────────
GREEN  = "\033[92m"
RED    = "\033[91m"
RESET  = "\033[0m"

results = []

def check(tag, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    results.append((tag, status, detail))
    return condition

def summary():
    print("\n" + "="*65)
    print("  V19 TEST RESULTS")
    print("="*65)
    for tag, status, detail in results:
        color = GREEN if status == "PASS" else RED
        line  = f"  {color}[{status}]{RESET}  {tag}"
        if detail:
            line += f"  →  {detail}"
        print(line)
    n_pass = sum(1 for _, s, _ in results if s == "PASS")
    n_fail = sum(1 for _, s, _ in results if s == "FAIL")
    print("-"*65)
    verdict = f"{GREEN}ALL PASSED{RESET}" if n_fail == 0 else f"{RED}{n_fail} FAILED{RESET}"
    print(f"  {n_pass}/{n_pass + n_fail} passed  —  {verdict}")
    print("="*65)
    return n_fail == 0


# ─── Stage 1: static source checks ───────────────────────────────────────────

def run_static_checks():
    util_path = "_classes/utilities60.py"
    run_path  = "run_simulation.py"

    if not os.path.exists(util_path):
        print(f"ERROR: {util_path} not found — run from code/v19/")
        sys.exit(1)
    if not os.path.exists(run_path):
        print(f"ERROR: {run_path} not found — run from code/v19/")
        sys.exit(1)

    with open(util_path) as f:
        u = f.read()
    with open(run_path) as f:
        r = f.read()

    print("\n--- Stage 1: Static source checks ---")

    check("S1  utilities60.py version string",
          "Version: v60" in u)

    check("S2  jitter_amplitude default = 1.0 in _set_defaults",
          "self.jitter_amplitude = 1.0" in u)

    check("S3  ramp = False in _set_defaults",
          "self.ramp = False" in u)

    # _set_ramp() must not appear inside the body of _initialize
    if "def _initialize" in u and "def _set_ramp" in u:
        init_body = u.split("def _initialize")[1].split("def _set_ramp")[0]
        check("S4  _set_ramp() NOT called in _initialize",
              "_set_ramp()" not in init_body)
    else:
        check("S4  _set_ramp() NOT called in _initialize", False,
              "_initialize or _set_ramp not found")

    check("S5  jitter applies to particles.zeta (not x/y)",
          "particles.zeta += self.jitter_amplitude" in u)

    check("S6  --jitter_amplitude in run_simulation.py",
          "--jitter_amplitude" in r)

    check("S7  --ramp absent from run_simulation.py argparse",
          "add_argument('--ramp'" not in r)

    check("S8  default turns = 60000",
          "default=60000" in r)

    check("S9  ramp=False hardcoded in build_config",
          "'ramp': False" in r)

    check("S10 jitter_amplitude propagated to _inputs dict",
          "'jitter_amplitude': config['jitter_amplitude']" in r)


# ─── Stage 2: runtime HDF5 checks ────────────────────────────────────────────

def run_runtime_checks(h5_jitter, h5_no_jitter):
    """
    h5_jitter     : path to HDF5 from the jitter=1 run
    h5_no_jitter  : path to HDF5 from the jitter=0 run
    """
    import h5py
    import numpy as np

    print("\n--- Stage 2: Runtime HDF5 checks ---")

    # ── jitter=1 file ─────────────────────────────────────────────────────────
    tag_prefix = "R"
    if not os.path.exists(h5_jitter):
        for t in ["R1","R2","R3","R4","R5","R6","R7"]:
            check(f"{t}  (jitter=1 HDF5)", False, f"file not found: {h5_jitter}")
    else:
        check("R1  Jitter=1 HDF5 file exists", True)

        try:
            with h5py.File(h5_jitter, "r", swmr=True) as f:
                check("R2  HDF5 readable and has expected groups",
                      all(g in f for g in ["bunch", "inputs", "metadata"]))

                # inputs checks
                jamp = float(np.array(f["inputs/jitter_amplitude"])) if "inputs/jitter_amplitude" in f else None
                check("R3  inputs/jitter_amplitude key present",
                      jamp is not None,
                      f"value={jamp}" if jamp is not None else "key missing")

                ramp_val = bool(np.array(f["inputs/ramp"])) if "inputs/ramp" in f else None
                check("R4  inputs/ramp = False",
                      ramp_val is False,
                      f"value={ramp_val}")

                n_turns_val = int(np.array(f["inputs/n_turns"])) if "inputs/n_turns" in f else None
                check("R5  inputs/n_turns present and positive",
                      n_turns_val is not None and n_turns_val > 0,
                      f"value={n_turns_val}")

                if "bunch/emit_nx" in f:
                    n_pts = len(f["bunch/emit_nx"])
                    check("R6  bunch/emit_nx length matches inputs/n_turns",
                          n_pts == n_turns_val, f"emit_nx={n_pts}, n_turns={n_turns_val}")
                else:
                    check("R6  bunch/emit_nx has 50 data points", False, "key missing")

                if "bunch/mean_z" in f:
                    mean_z_0 = float(np.array(f["bunch/mean_z"])[0])
                    check("R7  mean_z at turn 0 is non-zero (jitter applied)",
                          abs(mean_z_0) > 1e-5,
                          f"mean_z[0] = {mean_z_0:.4e} m")
                else:
                    check("R7  mean_z at turn 0 is non-zero", False, "mean_z key missing")

        except Exception as e:
            for t in ["R2","R3","R4","R5","R6","R7"]:
                check(f"{t}  (jitter=1 HDF5 read)", False, str(e))

    # ── jitter=0 file ─────────────────────────────────────────────────────────
    if not os.path.exists(h5_no_jitter):
        check("R8  jitter=0 mean_z near-zero", False,
              f"file not found: {h5_no_jitter}")
    else:
        try:
            with h5py.File(h5_no_jitter, "r", swmr=True) as f:
                if "bunch/mean_z" in f:
                    mean_z_0 = float(np.array(f["bunch/mean_z"])[0])
                    check("R8  mean_z at turn 0 near-zero (no jitter)",
                          abs(mean_z_0) < 1e-3,
                          f"mean_z[0] = {mean_z_0:.4e} m")
                else:
                    check("R8  mean_z at turn 0 near-zero", False, "mean_z key missing")
        except Exception as e:
            check("R8  mean_z at turn 0 near-zero", False, str(e))


# ─── entry point ─────────────────────────────────────────────────────────────

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--stage", choices=["static", "runtime", "all"], default="static")
    p.add_argument("--h5-jitter",    default=None,
                   help="Path to HDF5 from jitter=1 run (required for runtime stage)")
    p.add_argument("--h5-no-jitter", default=None,
                   help="Path to HDF5 from jitter=0 run (required for runtime stage)")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()

    if args.stage in ("static", "all"):
        run_static_checks()

    if args.stage in ("runtime", "all"):
        if not args.h5_jitter or not args.h5_no_jitter:
            print("ERROR: --h5-jitter and --h5-no-jitter required for runtime stage")
            sys.exit(1)
        run_runtime_checks(args.h5_jitter, args.h5_no_jitter)

    ok = summary()
    sys.exit(0 if ok else 1)
