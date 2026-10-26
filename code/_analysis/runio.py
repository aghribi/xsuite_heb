"""Read one xsuite_heb run: bunch series, head-tail moments, tunes and inputs from its HDF5 output.

    from runio import load_run
    run = load_run("/sps/.../tmci_w1_..._20261015_114226")   # run folder, or a path to an .h5 file

Returns a dict (None if no readable output):
  bunch    {name: array over turns}, from bunch/ (sigma_z, sigma_e, mean_x, mean_y, emit_nx, ...)
           Arrays keep the file dtype (float32): the reference analysis code computes in it.
  mom_x/y  moments/mom_x, mom_y as (order, turn), or None when moments were off
  Qs, Qx, Qy  moments/Q_s, Q_x, Q_y. Q_x and Q_y are the NOMINAL input tunes, not the tracked ones:
           metrics.betatron_line measures the true line from the spectrum.
  inputs   {name: scalar} from inputs/
  turns    turns with a valid sigma_z (moments truncated to the same length)
  path     the HDF5 file read
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import numpy as np

os.environ.setdefault("HDF5_USE_FILE_LOCKING", "FALSE")
import h5py  # noqa: E402


def output_file(path: str | Path) -> Path | None:
    """output_combined.h5, or output_live.h5 when it is larger (a run resumed after the combine) or when
    output_combined.h5 cannot be opened (a run interrupted during the combine)."""
    path = Path(path)
    if path.suffix == ".h5":
        return path if path.exists() else None
    data = path / "data"
    files = sorted((p for p in (data / "output_combined.h5", data / "output_live.h5") if p.exists()),
                   key=lambda p: p.stat().st_size, reverse=True)
    for p in files:
        try:
            h5py.File(p, "r").close()
            return p
        except (OSError, RuntimeError):
            continue
    return files[0] if files else None


def _open(h5: Path):
    """Open read-only; clear a stale SWMR/lock flag once when h5clear exists (not in the image). None if unreadable."""
    for attempt in range(2):
        try:
            return h5py.File(h5, "r")
        except (OSError, RuntimeError) as e:
            if attempt == 0 and any(s in str(e) for s in ("already open", "SWMR", "consistency")) and shutil.which("h5clear"):
                subprocess.run(["h5clear", "-s", str(h5)], capture_output=True, timeout=10)
                continue
            print(f"  skip {h5}: {str(e)[:80]}")
            return None


def load_run(path: str | Path) -> dict | None:
    h5 = output_file(path)
    f = _open(h5) if h5 else None
    if f is None:
        return None
    try:
        with f:
            bunch = {k: np.asarray(v[()]) for k, v in f["bunch"].items() if isinstance(v, h5py.Dataset)} if "bunch" in f else {}
            inputs = {k: v[()] for k, v in f["inputs"].items() if isinstance(v, h5py.Dataset) and v.shape == ()} \
                if "inputs" in f else {}
            m = f["moments"] if "moments" in f else {}
            mom = {p: np.asarray(m[f"mom_{p}"][()]).T if f"mom_{p}" in m else None for p in "xy"}
            tune = {k: float(m[k][()]) if k in m else None for k in ("Q_s", "Q_x", "Q_y")}
    except (OSError, RuntimeError, KeyError, ValueError) as e:
        print(f"  skip {h5}: {str(e)[:80]}")
        return None
    sz = bunch.get("sigma_z")
    n = int(np.count_nonzero(np.isfinite(sz) & (sz > 0))) if sz is not None else 0
    return dict(bunch={k: v[:n] for k, v in bunch.items()},
                mom_x=None if mom["x"] is None else mom["x"][:, :n],
                mom_y=None if mom["y"] is None else mom["y"][:, :n],
                Qs=tune["Q_s"] or None, Qx=tune["Q_x"], Qy=tune["Q_y"],
                inputs=inputs, turns=n, path=str(h5))
