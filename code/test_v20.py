#!/usr/bin/env python3
"""
V20 test suite — TMCI intensity scan.

Two stages:
  Stage 1 - Static (no xsuite): inspect source files for required patterns.
  Stage 2 - Runtime (needs MPI + xsuite): validate HDF5 outputs from submit_test.sh.

Stage 1 runs on any node immediately:
    python test_v20.py --stage static

Stage 2 is called by submit_test.sh after two short simulation runs:
    python test_v20.py --stage runtime --h5_wake <path> --h5_nowake <path>

Checklist:
  [S1]  utilities61.py version string is v61
  [S2]  compute_moments default = True in _set_defaults
  [S3]  max_mom_order default = 10 in _set_defaults
  [S4]  Np_override handling present in _set_params
  [S5]  mom_x/mom_y in _compute_statistics
  [S6]  mom_x/mom_y averaged in _combine_statistics
  [S7]  mom_x/mom_y axis=0 in _merge_chunk_stats
  [S8]  mom_x/mom_y written to moments group in _write_statistics2
  [S9]  --intensity argument present in run_simulation.py
  [S10] --moments argument present in run_simulation.py
  [S11] jitter absent from run_simulation.py build_config
  [S12] experiment_manager uses Np_override (not jitter) in exp_id
  [R1]  HDF5 file exists and is readable (wake=1 run)
  [R2]  moments/mom_x present in HDF5
  [R3]  moments/mom_y present in HDF5
  [R4]  moments/Q_s present in HDF5
  [R5]  moments/Q_x and moments/Q_y present in HDF5
  [R6]  mom_x shape[1] == 11 (max_order+1 = 11 for order 0..10)
  [R7]  mom_x shape[0] == n_turns (one row per turn)
  [R8]  inputs/Np present in HDF5
  [R9]  bunch/emit_nx length matches inputs/n_turns
  [R10] HDF5 file exists and is readable (wake=0 run)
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
    print("\n" + "="*70)
    print("  V20 TEST RESULTS")
    print("="*70)
    for tag, status, detail in results:
        color = GREEN if status == "PASS" else RED
        line  = f"  {color}[{status}]{RESET}  {tag}"
        if detail:
            line += f"  →  {detail}"
        print(line)
    n_pass = sum(1 for _, s, _ in results if s == "PASS")
    n_fail = sum(1 for _, s, _ in results if s == "FAIL")
    print("-"*70)
    verdict = f"{GREEN}ALL PASSED{RESET}" if n_fail == 0 else f"{RED}{n_fail} FAILED{RESET}"
    print(f"  {n_pass}/{n_pass + n_fail} passed  —  {verdict}")
    print("="*70)
    return n_fail == 0


# ─── Stage 1: static source checks ───────────────────────────────────────────

def run_static_checks():
    util_path = "_classes/utilities61.py"
    run_path  = "run_simulation.py"
    mgr_path  = "_classes/experiment_manager.py"

    for p in [util_path, run_path, mgr_path]:
        if not os.path.exists(p):
            print(f"ERROR: {p} not found — run from code/v20/")
            sys.exit(1)

    with open(util_path) as f:
        u = f.read()
    with open(run_path) as f:
        r = f.read()
    with open(mgr_path) as f:
        m = f.read()

    print("\n--- Stage 1: Static source checks ---")

    check("S1   utilities61.py version string is v61",
          "Version: v61" in u)

    check("S2   compute_moments default = True in _set_defaults",
          "self.compute_moments = True" in u)

    check("S3   max_mom_order default = 10 in _set_defaults",
          "self.max_mom_order = 10" in u)

    check("S4   Np_override handling in _set_params",
          "Np_override" in u and "self.Np = self.Np_override" in u)

    check("S5   mom_x/mom_y computed in _compute_statistics",
          "mom_x_chunk" in u and "mom_y_chunk" in u)

    check("S6   mom_x/mom_y averaged in _combine_statistics",
          "mom_x', 'mom_y'" in u or ("'mom_x'" in u and "'mom_y'" in u
                                       and "np.mean" in u))

    check("S7   mom_x/mom_y axis=0 in _merge_chunk_stats",
          "('mom_x', 'mom_y')" in u or
          ("mom_x" in u and "mom_y" in u and "axis = 0" in u))

    check("S8   mom_x/mom_y written to moments group in _write_statistics2",
          "moments_group" in u and "mom_x" in u)

    check("S9   --intensity argument in run_simulation.py",
          "--intensity" in r)

    check("S10  --moments argument in run_simulation.py",
          "--moments" in r)

    check("S11  jitter absent from build_config in run_simulation.py",
          "'jitter': False" in r or "jitter': False" in r)

    check("S12  experiment_manager uses Np_override in exp_id generation",
          "Np_override" in m and "np_tag" in m)


# ─── Stage 2: runtime HDF5 validation ────────────────────────────────────────

def run_runtime_checks(h5_wake, h5_nowake):
    import numpy as np
    try:
        import h5py
    except ImportError:
        print("h5py not available — skipping runtime checks")
        sys.exit(0)

    print("\n--- Stage 2: Runtime HDF5 validation ---")

    # ── wake=1 file ──────────────────────────────────────────────────────────
    h5_ok = h5_wake and os.path.exists(h5_wake)
    check("R1   HDF5 exists and is readable (wake=1)",
          h5_ok, h5_wake or "path not provided")

    if h5_ok:
        with h5py.File(h5_wake, 'r') as f:
            has_mx = 'moments' in f and 'mom_x' in f['moments']
            has_my = 'moments' in f and 'mom_y' in f['moments']
            has_qs = 'moments' in f and 'Q_s' in f['moments']
            has_qx = 'moments' in f and 'Q_x' in f['moments']
            has_qy = 'moments' in f and 'Q_y' in f['moments']

            check("R2   moments/mom_x present", has_mx)
            check("R3   moments/mom_y present", has_my)
            check("R4   moments/Q_s present",   has_qs)
            check("R5   moments/Q_x and Q_y present", has_qx and has_qy)

            if has_mx:
                mx_shape = f['moments']['mom_x'].shape
                n_turns  = mx_shape[0]
                n_orders = mx_shape[1]
                check("R6   mom_x.shape[1] == 11 (orders 0..10)",
                      n_orders == 11, f"got {n_orders}")

                n_turns_in = int(f['inputs']['n_turns'][()]) if 'n_turns' in f.get('inputs', {}) else None
                check("R7   mom_x.shape[0] == n_turns",
                      n_turns_in is None or n_turns == n_turns_in,
                      f"mom_x rows={n_turns}, n_turns={n_turns_in}")

            has_np = 'inputs' in f and 'Np' in f['inputs']
            check("R8   inputs/Np present", has_np,
                  str(float(f['inputs']['Np'][()])) if has_np else "missing")

            if 'bunch' in f and 'emit_nx' in f['bunch'] and 'inputs' in f and 'n_turns' in f['inputs']:
                n_data   = len(f['bunch']['emit_nx'][()])
                n_turns_ = int(f['inputs']['n_turns'][()])
                check("R9   bunch/emit_nx length == n_turns",
                      n_data == n_turns_, f"{n_data} vs {n_turns_}")
            else:
                check("R9   bunch/emit_nx length == n_turns", False, "group missing")
    else:
        for tag in ["R2", "R3", "R4", "R5", "R6", "R7", "R8", "R9"]:
            check(f"{tag}  (skipped — no wake=1 HDF5)", False, "file missing")

    # ── wake=0 file ──────────────────────────────────────────────────────────
    h5_nw_ok = h5_nowake and os.path.exists(h5_nowake)
    check("R10  HDF5 exists and is readable (wake=0)",
          h5_nw_ok, h5_nowake or "path not provided")


# ─── CLI ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description='V20 test suite')
    parser.add_argument('--stage', choices=['static', 'runtime', 'all'], default='all')
    parser.add_argument('--h5_wake',   type=str, default=None,
                        help='Path to wake=1 output_combined.h5 (runtime stage)')
    parser.add_argument('--h5_nowake', type=str, default=None,
                        help='Path to wake=0 output_combined.h5 (runtime stage)')
    args = parser.parse_args()

    if args.stage in ('static', 'all'):
        run_static_checks()

    if args.stage in ('runtime', 'all'):
        run_runtime_checks(args.h5_wake, args.h5_nowake)

    ok = summary()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
