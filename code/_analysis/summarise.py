#!/usr/bin/env python3
"""
summarise.py: one compact summary per run on the site, from the run index and the run HDF5 output.

    tools/site.sh cc summarise              # new or changed runs only
    tools/site.sh cc summarise --force      # all runs

Writes <results root>/summaries/:
  runs/<exp_id>.h5   per run (units in the attrs):
                     attrs    turns, Qs, Qx, Qy (nominal), per-run scalars (SCALARS), source file, size, mtime,
                              summariser (code branch, version, commit)
                     c0_x/y   |FFT| of the centroid (order-0 moment), frequencies np.fft.rfftfreq(nfft)  [m]
                     ht_x/y   head-tail spectrum, same axis                                             [a.u.]
                     sigma_e, sigma_z   every turn, file dtype (scan ratios are taken turn by turn)
                     series/<name>      at most MAX_POINTS points, one every attrs['stride'] turns; centroids
                                        as |<u>| block maxima (envelope)
  runs.parquet       managed rows of run_index.parquet + summary_status + the per-run scalars
Spectra are stored in the dtype they are computed in, so that scan metrics from summaries equal those
from the HDF5 files (tests/analysis/check_v22.py). Scan metrics (mode-0 shift, sigma ratios, thresholds) depend on the scan
and are computed from the summaries by views.py (metrics.py).

A run is summarised again when its output file size or mtime, or VERSION, changes. Unmanaged legacy
folders (other output formats) are not summarised; their count is reported.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

import metrics as mt
from runio import h5py, load_run, output_file   # runio sets HDF5_USE_FILE_LOCKING before importing h5py

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _classes.experiment_manager import code_version  # noqa: E402

VERSION = 1          # bump when the summary content changes: every run is summarised again
MAX_POINTS = 2000    # per decimated series
SERIES = {"sigma_e": "1", "sigma_z": "m", "emit_nx": "m", "emit_ny": "m", "mean_x": "m", "mean_y": "m"}
SCALARS = {  # name: unit
    "amp_x": "m", "amp_y": "m",                                   # from the moments
    "growth_rate_x": "1/turn", "growth_rate_y": "1/turn",         # from the moments (order 0)
    "growth_rate_mean_x": "1/turn", "growth_rate_mean_y": "1/turn",   # from bunch/mean_x, mean_y
    "emit_x_ratio": "1", "emit_y_ratio": "1",                     # emit_nx, emit_ny end / start
    "sigma_e_tail": "1", "sigma_z_tail": "m",                     # mean over the last 20 % of turns
}
UNITS = {"Qs": "1/turn", "Qx": "1", "Qy": "1", "turns": "turn", **SCALARS,
         "c0_x": "m", "c0_y": "m", "ht_x": "a.u.", "ht_y": "a.u.", **SERIES}


def decimate(y: np.ndarray, key: str):
    """(stride, values): block max of |y| for centroids (keeps the envelope), every stride-th turn otherwise."""
    y = np.abs(y) if key.startswith("mean") else y
    b = max(1, int(np.ceil(len(y) / MAX_POINTS)))
    if b == 1:
        return 1, y
    n = len(y) // b * b
    return b, (y[:n].reshape(-1, b).max(axis=1) if key.startswith("mean") else y[:n:b])


def summary(run: dict) -> dict:
    """Summary of a run from runio.load_run (or a dict with mom_x, mom_y, Qs, Qx, Qy and optional bunch)."""
    b = run.get("bunch", {})
    nan = lambda v: np.nan if v is None else float(v)
    s = {"turns": run.get("turns", 0), "Qs": nan(run["Qs"]), "Qx": nan(run["Qx"]), "Qy": nan(run["Qy"]),
         **{k: np.nan for k in SCALARS}, "series": {}}
    for pl in "xy":
        mom = run.get(f"mom_{pl}")
        if mom is not None and mom.shape[1]:
            s["nfft"] = mt.hamming_length(mom.shape[1])
            s[f"c0_{pl}"] = mt.centroid_spectrum(mom[0])
            s[f"ht_{pl}"] = mt.headtail_spectrum(mom)[0]
            s[f"amp_{pl}"] = mt.centroid_amp(mom[0])
            s[f"growth_rate_{pl}"] = mt.growth_rate(mom[0])
        if f"mean_{pl}" in b:
            s[f"growth_rate_mean_{pl}"] = mt.growth_rate(b[f"mean_{pl}"])
        if f"emit_n{pl}" in b:
            s[f"emit_{pl}_ratio"] = float(mt.end_start(b[f"emit_n{pl}"]))
    for k in ("sigma_e", "sigma_z"):
        if k in b:
            s[k] = b[k]
            s[f"{k}_tail"] = mt.tail_mean(b[k])
    s["series"] = {k: decimate(b[k], k) for k in SERIES if k in b and len(b[k])}
    return s


def write_summary(path: Path, s: dict, attrs: dict):
    tmp = path.with_suffix(".tmp")
    with h5py.File(tmp, "w") as f:
        f.attrs.update({**attrs, "version": VERSION, "units": json.dumps(UNITS)})
        f.attrs.update({k: s[k] for k in ("turns", "Qs", "Qx", "Qy", *SCALARS)})
        if "nfft" in s:
            f.attrs["nfft"] = s["nfft"]
        for k in ("c0_x", "c0_y", "ht_x", "ht_y", "sigma_e", "sigma_z"):
            if k in s:
                f.create_dataset(k, data=s[k], compression="gzip", shuffle=True)
        for k, (stride, y) in s["series"].items():
            f.create_dataset(f"series/{k}", data=y, compression="gzip", shuffle=True).attrs["stride"] = stride
    os.replace(tmp, path)


def read_summary(path: str | Path) -> dict:
    with h5py.File(path, "r") as f:
        s = {k: (v.item() if hasattr(v, "item") else v) for k, v in f.attrs.items()}
        for k in ("c0_x", "c0_y", "ht_x", "ht_y", "sigma_e", "sigma_z"):
            if k in f:
                s[k] = f[k][()]
        s["series"] = {k: (int(d.attrs["stride"]), d[()]) for k, d in f["series"].items()} if "series" in f else {}
    return s


def summarise_run(row, runs_dir: Path, force: bool, code: str) -> dict:
    h5 = output_file(row.path) if isinstance(row.path, str) and row.path else None
    if h5 is None:
        return {"summary_status": "no_output"}
    st = h5.stat()
    src = {"exp_id": row.exp_id, "src_file": str(h5), "src_size": st.st_size, "src_mtime_ns": st.st_mtime_ns}
    dst = runs_dir / f"{row.exp_id}.h5"
    if dst.exists() and not force:
        with h5py.File(dst, "r") as f:
            a = dict(f.attrs)
        if all(a.get(k) == v for k, v in src.items()) and a.get("version") == VERSION:
            return {"summary_status": "kept", **{k: a[k] for k in ("turns", "Qs", *SCALARS)}}
    run = load_run(h5)
    if run is None:
        return {"summary_status": "unreadable"}
    if not run["turns"]:
        return {"summary_status": "no_turns"}
    s = summary(run)
    write_summary(dst, s, {**src, "summariser": code})
    return {"summary_status": "written", **{k: s[k] for k in ("turns", "Qs", *SCALARS)}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="summarise every run again")
    a = ap.parse_args()
    root = Path(os.environ["XSH_RESULTS"]).parent
    index = pd.read_parquet(root / "run_index.parquet")
    index_meta = pq.read_schema(root / "run_index.parquet").metadata or {}
    managed = index[index.source == "experiments"]
    out = root / "summaries"
    (out / "runs").mkdir(parents=True, exist_ok=True)

    code = json.dumps(code_version())
    rows = [{"exp_id": r.exp_id, **summarise_run(r, out / "runs", a.force, code)} for r in managed.itertuples()]
    summ = pd.DataFrame(rows)
    table = managed.merge(summ, on="exp_id", how="left")
    table["turns"] = table["turns"].astype("Int64")
    meta = {"description": "FCCee run summaries: managed rows of run_index.parquet + per-run summary scalars",
            "built_at": datetime.now(timezone.utc).isoformat(), "summary_version": str(VERSION), "summariser": code,
            "units": json.dumps({**json.loads(index_meta.get(b"units", b"{}")), **UNITS}),
            "index_built_at": index_meta.get(b"built_at", b"").decode()}
    t = pa.Table.from_pandas(table, preserve_index=False)
    t = t.replace_schema_metadata({**(t.schema.metadata or {}), **{k: v.encode() for k, v in meta.items()}})
    tmp = out / "runs.parquet.tmp"
    pq.write_table(t, tmp)
    os.replace(tmp, out / "runs.parquet")

    known = set(managed.exp_id)
    orphans = [p.name for p in (out / "runs").glob("*.h5") if p.stem not in known]
    size = sum(p.stat().st_size for p in (out / "runs").glob("*.h5"))
    print(summ.summary_status.value_counts().to_string())
    print(f"{len(managed)} managed runs, {len(index) - len(managed)} unmanaged (legacy formats, not summarised)")
    print(f"{size / 1e6:.1f} MB in {out / 'runs'}" + (f"; {len(orphans)} summaries of runs no longer indexed" if orphans else ""))
    print(f"wrote {out / 'runs.parquet'}")


if __name__ == "__main__":
    main()
