#!/usr/bin/env python3
"""
Check that the run summaries (summarise.py) and the metrics computed from them (metrics.py) reproduce the
reference analysis code on the stored v22 runs.

    tools/site.sh cc summarise                   # summaries up to date first
    tools/site.sh cc check-analysis [TAG]        # TAG: reference, default v22.10

Reference: the functions of analysis_tmci.ipynb (load_experiment, compute_fft_abs, calibrated_tmci) and of
v22_rf_campaign.py, taken from the tag given (code/_analysis extracted to --ref-dir). Runs: the selection of
the studies v22_tmci_scan (transverse) and v22_microwave_scan (longitudinal) on run_index.parquet.

The reference runs on the HDF5 files; the metrics under test read <results root>/summaries/runs/*.h5.
Compared per frequency group:
  transverse    betatron line, mode-0 shift as the strongest line in +-4 Q_s [Q_s], centroid amplitude,
                waterfall Z (calibrated_tmci)
  longitudinal  sigma_delta and sigma_z tail ratios, microwave threshold at the reference tag's level
                (v22_rf_campaign)
Reported, not compared (changed in V23 step 8): ΔQx/Qs of views at v22.10 (global FFT maximum, R-0004)
against the calibrated one; the mode-0 shift followed along the scan; the growth rate over the second
half (v22_rf_campaign.growth_rate) against the growth-phase fit.
Exit code 1 on any mismatch.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

ANALYSIS = Path(__file__).resolve().parents[2] / "code" / "_analysis"
sys.path.insert(0, str(ANALYSIS))
import metrics as mt  # noqa: E402
from runio import load_run  # noqa: E402
from summarise import read_summary  # noqa: E402
from views import load_study  # noqa: E402

RTOL = 1e-10
failures = []


def check(name, a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = a.shape == b.shape and np.allclose(a, b, rtol=RTOL, atol=0, equal_nan=True)
    err = float(np.nanmax(np.abs(a - b) / np.maximum(np.abs(b), 1e-300))) if a.shape == b.shape and a.size else np.inf
    print(f"  {'PASS' if ok else 'FAIL'}  {name:42s} max rel diff {err:.1e}")
    if not ok:
        failures.append(name)


def notebook_functions(nb_path: Path) -> dict:
    """Function definitions of the notebook cells, executed in the notebook's import context."""
    import h5py
    import re
    import subprocess
    nb = json.loads(nb_path.read_text())
    ns = dict(np=np, h5py=h5py, re=re, subprocess=subprocess, Path=Path, plt=plt,
              COMPLETE_TURNS=60000, MIN_TURNS=1000)
    for c in nb["cells"]:
        if c["cell_type"] != "code":
            continue
        tree = ast.parse("".join(c["source"]))
        defs = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
        if defs:
            exec(compile(ast.Module(body=defs, type_ignores=[]), str(nb_path), "exec"), ns)
    return ns


def selection(index: pd.DataFrame, study: str) -> pd.DataFrame:
    st = load_study(study)
    sel = pd.concat([index.query(q) for q in st["select"]]).drop_duplicates("exp_id")
    return sel[sel.source == "experiments"].sort_values(["rf_freq_override_hz", "np_override"])


def summaries(runs: pd.DataFrame) -> list[dict]:
    store = Path(os.environ["XSH_RESULTS"]).parent / "summaries" / "runs"
    missing = [e for e in runs.exp_id if not (store / f"{e}.h5").exists()]
    if missing:
        sys.exit(f"no summary for {len(missing)} runs (run tools/site.sh <site> summarise): {missing[:3]}")
    return [read_summary(store / f"{e}.h5") for e in runs.exp_id]


def transverse(runs: pd.DataFrame, nb: dict, ref):
    print("transverse (v22_tmci_scan)")
    for f_hz, g in runs.groupby("rf_freq_override_hz"):
        exps = [nb["load_experiment"](Path(p) / "data" / "output_combined.h5") for p in g.path]
        raw = [load_run(p) for p in g.path]
        data = summaries(g)
        for pl in "xy":
            res = nb["calibrated_tmci"](exps, plane=pl, title="")
            Z_ref = plt.gcf().axes[0].images[0].get_array().filled(np.nan)
            plt.close("all")
            line = mt.betatron_line(data[0], pl)
            tag = f"{f_hz / 1e6:.0f} MHz {pl}"
            check(f"{tag} betatron line", line, res["ref_line"])
            strongest = [(mt._line(d, pl, line) - line) / d["Qs"] for d in data]
            check(f"{tag} mode-0 shift, strongest line", strongest, res["shift_Qs"])
            followed = [mt.mode0_shift(f0, line, d["Qs"]) for d, (f0, _, _) in
                        zip(data, mt.follow_modes(data, pl, line, g.np_override.values))]
            print(f"  info  {tag} mode-0 shift strongest {np.round(strongest, 3)} -> followed {np.round(followed, 3)}")
            check(f"{tag} centroid amplitude", [d[f"amp_{pl}"] for d in data], res["amp"])
            check(f"{tag} waterfall", mt.waterfall(data, pl, line)[1], Z_ref)
            if pl == "x":
                q0 = ref.centroid_tune(raw[0]["bunch"]["mean_x"])
                old = [(ref.centroid_tune(d["bunch"]["mean_x"]) - q0) / d["Qs"] for d in raw]
                print(f"  info  {tag} ΔQx/Qs views v22.10 {np.round(old, 2)} -> calibrated {np.round(strongest, 2)}")
            old_g = [ref.growth_rate(d["bunch"][f"mean_{pl}"], d["bunch"][f"mean_{pl}"]) for d in raw]
            print(f"  info  {tag} growth rate on <{pl}> second half {np.array(old_g)}")
            print(f"        -> growth phase {np.array([d[f'growth_rate_mean_{pl}'] for d in data])}"
                  f" +- {np.array([d[f'growth_rate_mean_err_{pl}'] for d in data])},"
                  f" block {[int(d[f'growth_phase_mean_{pl}']) for d in data]}")


def longitudinal(runs: pd.DataFrame, ref, ref_dir: Path):
    print("longitudinal (v22_microwave_scan)")
    study = ref_dir / "studies" / "v22_microwave_scan.yaml"   # the level of the reference tag
    level = yaml.safe_load(study.read_text())["thresholds"]["sigma_e_ratio"]
    for f_hz, g in runs.groupby("rf_freq_override_hz"):
        data = summaries(g)
        old = [ref.load_run(Path(p)) for p in g.path]
        tag = f"{f_hz / 1e6:.0f} MHz"
        for k in ("sigma_e", "sigma_z"):
            n = [min(o["turns"], old[0]["turns"]) for o in old]
            ref_ratio = [float(np.mean((o[k][:m] / old[0][k][:m])[int(0.8 * m):])) for o, m in zip(old, n)]
            new_ratio = [mt.tail_ratio(d[k], data[0][k]) for d in data]
            check(f"{tag} {k} tail ratio", new_ratio, ref_ratio)
            if k == "sigma_e":
                N = list(g.np_override)
                check(f"{tag} microwave threshold", mt.crossing(N, new_ratio, level) or np.nan,
                      ref.crossing(N, ref_ratio, level) or np.nan)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref-dir", required=True, help="code/_analysis of the reference tag")
    a = ap.parse_args()
    sys.path.insert(0, a.ref_dir)
    import v22_rf_campaign as ref
    sys.path.remove(a.ref_dir)
    nb = notebook_functions(Path(a.ref_dir) / "analysis_tmci.ipynb")
    index = pd.read_parquet(Path(os.environ["XSH_RESULTS"]).parent / "run_index.parquet")
    transverse(selection(index, "v22_tmci_scan"), nb, ref)
    longitudinal(selection(index, "v22_microwave_scan"), ref, Path(a.ref_dir))
    print(f"{len(failures)} failure(s)" + (": " + ", ".join(failures) if failures else ""))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
