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
                     w0_x/y   Welch spectrum of the centroid, frequencies np.fft.rfftfreq(nwelch)  [m^2 turn];
                              attrs nwelch, w0_err_x/y (relative standard error)
                     sigma_e, sigma_z   every turn, file dtype (scan ratios are taken turn by turn)
                     series/turn        sampled turns: every turn up to HEAD_TURNS, then at most MAX_POINTS
                     series/<name>      values at series/turn; centroids as |<u>| maxima over the turns up to
                                        the next sample (envelope); emit_nx, emit_ny as stored for fixed-energy
                                        runs and ramp runs from MONITOR_BG on, else emit_x, emit_y x beta gamma of
                                        the turn (cycle.py; those also keep emit_nx_stored, emit_ny_stored);
                                        attrs emit_n_method, known_issues (KNOWN_ISSUES.md entries found in the run data)
  runs.parquet       rows of run_index.parquet with known settings (managed runs, and legacy runs whose HDF5
                     /inputs is readable) + summary_status + the per-run scalars
Spectra are stored in the dtype they are computed in, so that scan metrics from summaries equal those
from the HDF5 files (tests/analysis/check_v22.py). Scan metrics (mode-0 shift, sigma ratios, thresholds) depend on the scan
and are computed from the summaries by views.py (metrics.py).

A run is summarised again when its output file size or mtime, or VERSION, changes. Legacy folders without
readable settings (other output formats, unreadable files) are not summarised; their count is reported.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.constants import c

import cycle
import metrics as mt
from runio import h5py, load_run, output_file   # runio sets HDF5_USE_FILE_LOCKING before importing h5py

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _classes.experiment_manager import code_version  # noqa: E402

VERSION = 14         # bump when the summary content changes: every run is summarised again
MONITOR_BG = "cb9bf60"   # simulation commit from which emit_nx uses the monitor beta0 gamma0 of each turn
IBS_KICK_FIX = "7a9679d2"    # simulation commit from which IBS uses the full-bunch intensity and the energy of the turn
MAP_IBS_FIX = "f920136b"     # simulation commit from which the map holds the IBS kick configured on the lattice
MAP_SR_FIX = "d904eac0"      # simulation commit from which SR follows the cycle on map ramps
MAP_NOISE_FIX = "67643e21"   # simulation commit from which the map equilibrium matches Twiss
MPI_STATS_FIX = "f3a37f62"   # simulation commit from which every MPI rank's monitor records its particles
# Fix commits of KNOWN_ISSUES 9, 11 to 17 and 20 (V23_PLAN.md); None while not fixed.
WAKE_RANKS_FIX = "f63bdf96"  # simulation commit from which wake and damper see the bunch on all ranks
WAKE_SIGN_FIX = "7bf0dad6"   # simulation commit from which the longitudinal wake has the xwakes sign (loss positive)
WAKE_BETA_FIX = "40c6028"     # simulation commit from which the wake is normalised at the local beta
LATTICE_LAG_FIX = "de30bab"   # simulation commit from which the lattice RF lag follows the cycle
RESUME_FIX = "af60346d"      # simulation commit from which a resume continues from the checkpoint turn
IBS_POINT_FIX = "44a683b4"   # simulation commit from which the IBS kick sits at Hx ~ 0 and keeps the betatron coordinates
COUPLING_FIX = "70a9c0cc"    # simulation commit from which emit_y,eq = COUPLING x emit_x,eq
MAP_MODEL_FIX = None
TUNE_FIX = "44a683b4"        # simulation commit from which the sliced line has the table tunes
DAMPER_GAIN_FIX = "aa85ff4a"  # simulation commit from which the damper damps the amplitude in 310 turns
STATS_LOSS_FIX = "3011f940"  # simulation commit from which lost particles leave the moments and emit_s is centred
JITTER_FIX = "ab26ab4e"      # simulation commit from which the transverse jitter is A in normalised coordinates
# Fix commits of KNOWN_ISSUES 23 to 37 (v23 step 7; 36 after step 9)
MATCHED_FIX = "e45a7b6"      # matched bunch from the 6d W matrix; map from the lattice start
TAPER_FIX = "f7158fb"        # lattice tapered at the run energy
MAP_RF_EQ_FIX = "0d8ec05"    # map longitudinal excitation on the synchrotron mode
MAP_DIFFUSION_FIX = "29da1ab"  # map noise from the lattice diffusion per segment
MAP_TAPER_FIX = "d051410"    # map RF lag adds the lattice taper phase
MAP_CHROMA_CO_FIX = "579bbfa"  # map chromatic phase about the closed-orbit delta
MAP_SEGMENT_FIX = "e79ce87"  # map symplectic dispersion, px damping, lattice segment matrices
MAP_PARTITION_FIX = "a6e5043"  # map ramp damping with the lattice partition
MAP_HQ = "62ae0e1"           # map quadrupole radiation (issue 33 exists from here)
MAP_HQ_ORBIT_FIX = "12b482c"  # map ramp quadrupole radiation about the map orbit
MAP_RAMP_NOISE_FIX = "5e5c4cb"  # map ramp quantum excitation from the lattice nodes
MAP_MONTAGUE_FIX = "96aa674"  # map chromatic phase with the Montague terms
MAP_FRAME_FIX = "4d423b6"    # map transverse collective elements with the lattice optics in delta (KI 36)
IBS_RANKS_FIX = "227eaab"    # IBS kick with the moments and line density of the bunch on all ranks (KI 38)
HEAD_TURNS = 1000    # every turn kept up to here (injection transient)
MAX_POINTS = 2000    # samples after HEAD_TURNS
SERIES = {"sigma_e": "1", "sigma_z": "m", "sigma_x": "m", "sigma_y": "m", "emit_x": "m", "emit_y": "m",
          "emit_nx": "m", "emit_ny": "m", "emit_nx_stored": "m", "emit_ny_stored": "m",
          "mean_x": "m", "mean_y": "m", "mean_z": "m", "n_alive": "1"}
SCALARS = {  # name: unit
    "amp_x": "m", "amp_y": "m",                                   # from the moments
    "growth_rate_x": "1/turn", "growth_rate_y": "1/turn",         # from the moments (order 0)
    "growth_rate_err_x": "1/turn", "growth_rate_err_y": "1/turn",  # standard error of the fit
    "growth_phase_x": "turn", "growth_phase_y": "turn",           # block length of the growth phase fit, 0: whole run
    "growth_rate_mean_x": "1/turn", "growth_rate_mean_y": "1/turn",   # from bunch/mean_x, mean_y
    "growth_rate_mean_err_x": "1/turn", "growth_rate_mean_err_y": "1/turn",
    "growth_phase_mean_x": "turn", "growth_phase_mean_y": "turn",
    "emit_x_ratio": "1", "emit_y_ratio": "1",                     # emit_nx, emit_ny end / start
    "emit_x_tail": "m", "emit_y_tail": "m",                       # emit_nx, emit_ny, last 20 % of turns
    "sigma_e_tail": "1", "sigma_z_tail": "m",                     # mean over the last 20 % of turns
}
UNITS = {"Qs": "1/turn", "Qx": "1", "Qy": "1", "turns": "turn", **SCALARS,
         "c0_x": "m", "c0_y": "m", "ht_x": "a.u.", "ht_y": "a.u.", "w0_x": "m^2 turn", "w0_y": "m^2 turn",
         "nwelch": "turn", "w0_err_x": "1", "w0_err_y": "1", **SERIES}


def sample_turns(n: int) -> np.ndarray:
    """Every turn up to HEAD_TURNS, then at most MAX_POINTS evenly spaced turns, and the last turn."""
    head = np.arange(min(n, HEAD_TURNS))
    stride = max(1, int(np.ceil((n - HEAD_TURNS) / MAX_POINTS)))
    return np.unique(np.concatenate([head, np.arange(HEAD_TURNS, n, stride), [n - 1]])).astype(np.int64) if n else head


def decimate(y: np.ndarray, key: str, turns: np.ndarray) -> np.ndarray:
    """Values at the sampled turns; centroids as the max of |y| from each sample to the next (envelope)."""
    return np.maximum.reduceat(np.abs(y), turns) if key.startswith("mean") else y[turns]


def normalised_emittance(b: dict, bg) -> tuple[dict, str]:
    """emit_nx, emit_ny of the run. Before MONITOR_BG the simulation stored emit_x x gamma at injection; during a
    ramp that is not the normalised emittance, so those ramp runs get emit_x x beta gamma of each turn (bg)."""
    if bg is None:
        return {}, "stored (fixed energy)"
    if isinstance(bg, str) and bg == MONITOR_BG:
        return {}, "stored (monitor beta0 gamma0 of each turn)"
    if isinstance(bg, str):
        return {}, f"stored, not corrected: {bg}"
    out = {}
    for pl in "xy":
        if f"emit_{pl}" in b:
            out[f"emit_n{pl}"] = b[f"emit_{pl}"] * bg[:len(b[f"emit_{pl}"])]
            if f"emit_n{pl}" in b:
                out[f"emit_n{pl}_stored"] = b[f"emit_n{pl}"]
    return out, "emit_x, emit_y x beta gamma from the cycle (turn to time with the run circumference)"


def summary(run: dict, bg=None) -> dict:
    """Summary of a run from runio.load_run (or a dict with mom_x, mom_y, Qs, Qx, Qy and optional bunch).
    bg: beta gamma per turn for ramp runs (cycle.beta_gamma), a reason string when the cycle is missing, else None."""
    b = dict(run.get("bunch", {}))
    corrected, method = normalised_emittance(b, bg)
    b.update(corrected)
    nan = lambda v: np.nan if v is None else float(v)
    s = {"turns": run.get("turns", 0), "Qs": nan(run["Qs"]), "Qx": nan(run["Qx"]), "Qy": nan(run["Qy"]),
         **{k: np.nan for k in SCALARS}, "series": {}, "emit_n_method": method}
    for pl in "xy":
        mom = run.get(f"mom_{pl}")
        if mom is not None and mom.shape[1]:
            s["nfft"] = mt.hamming_length(mom.shape[1])
            s[f"c0_{pl}"] = mt.centroid_spectrum(mom[0])
            s[f"w0_{pl}"], s["nwelch"], s[f"w0_err_{pl}"] = mt.welch_spectrum(mom[0])
            s[f"ht_{pl}"] = mt.headtail_spectrum(mom)[0]
            s[f"amp_{pl}"] = mt.centroid_amp(mom[0])
            (s[f"growth_rate_{pl}"], s[f"growth_rate_err_{pl}"],
             s[f"growth_phase_{pl}"]) = mt.growth_rate(mom[0])
        if f"mean_{pl}" in b:
            (s[f"growth_rate_mean_{pl}"], s[f"growth_rate_mean_err_{pl}"],
             s[f"growth_phase_mean_{pl}"]) = mt.growth_rate(b[f"mean_{pl}"])
        if f"emit_n{pl}" in b:
            s[f"emit_{pl}_ratio"] = float(mt.end_start(b[f"emit_n{pl}"]))
            s[f"emit_{pl}_tail"] = mt.tail_mean(b[f"emit_n{pl}"])
    for k in ("sigma_e", "sigma_z"):
        if k in b:
            s[k] = b[k]
            s[f"{k}_tail"] = mt.tail_mean(b[k])
    keys = [k for k in SERIES if k in b and len(b[k])]
    n = min((len(b[k]) for k in keys), default=0)
    s["sample"] = sample_turns(n)
    s["series"] = {k: decimate(b[k][:n], k, s["sample"]) for k in keys}
    return s


def write_summary(path: Path, s: dict, attrs: dict):
    tmp = path.with_suffix(".tmp")
    with h5py.File(tmp, "w") as f:
        f.attrs.update({**attrs, "version": VERSION, "units": json.dumps(UNITS)})
        f.attrs.update({k: s[k] for k in ("turns", "Qs", "Qx", "Qy", *SCALARS)})
        f.attrs.update({k: s[k] for k in ("nfft", "nwelch", "w0_err_x", "w0_err_y") if k in s})
        f.attrs["emit_n_method"] = s["emit_n_method"]
        f.attrs["known_issues"] = s.get("known_issues", "")
        for k in ("c0_x", "c0_y", "ht_x", "ht_y", "w0_x", "w0_y", "sigma_e", "sigma_z"):
            if k in s:
                f.create_dataset(k, data=s[k], compression="gzip", shuffle=True)
        if s["series"]:
            f.create_dataset("series/turn", data=s["sample"], compression="gzip", shuffle=True)
        for k, y in s["series"].items():
            f.create_dataset(f"series/{k}", data=y, compression="gzip", shuffle=True)
    os.replace(tmp, path)


def read_summary(path: str | Path) -> dict:
    with h5py.File(path, "r") as f:
        s = {k: (v.item() if hasattr(v, "item") else v) for k, v in f.attrs.items()}
        for k in ("c0_x", "c0_y", "ht_x", "ht_y", "w0_x", "w0_y", "sigma_e", "sigma_z"):
            if k in f:
                s[k] = f[k][()]
        g = f["series"] if "series" in f else {}
        if "turn" in g:
            t = g["turn"][()]
            s["series"] = {k: (t, d[()]) for k, d in g.items() if k != "turn"}
        else:   # VERSION 1: one sample every attrs['stride'] turns
            s["series"] = {k: (np.arange(len(d)) * int(d.attrs["stride"]), d[()]) for k, d in g.items()}
    return s


def has_code(row, commit: str) -> bool:
    """True when the run's code includes commit: by ancestry when the run recorded its code commit, else when the
    run was created after the commit. False when commit is None (issue not fixed)."""
    if commit is None:
        return False
    own = getattr(row, "code_commit", None)
    git = lambda *a: subprocess.run(["git", "-C", str(cycle.CODE), *a], capture_output=True, text=True, timeout=60)
    if isinstance(own, str) and own:
        return git("merge-base", "--is-ancestor", commit, own).returncode == 0
    created = getattr(row, "created_at", None)
    return created is not None and created is not pd.NaT and created >= pd.Timestamp(git("show", "-s", "--format=%cI", commit).stdout.strip())


def known_issues(row, run: dict) -> str:
    """Entries of KNOWN_ISSUES.md that apply to the run, from its own data ("" when none)."""
    out, inp = [], run["inputs"]
    sz, sz_in = run["bunch"].get("sigma_z"), inp.get("sigmaz")
    ratio = float(sz[0]) / float(sz_in) if sz is not None and len(sz) and sz_in else None
    # one rank reads ~1; n ranks read 1/n <= 1/2
    if ratio is not None and ratio < 0.75 and not has_code(row, MPI_STATS_FIX):
        out.append(f"1: sigma, emittance, centroids divided by the MPI ranks (sigma_z[0] = {ratio:.3f} x matched)")
    ramp = getattr(row, "ramp", None)
    cyc = cycle.for_run(row) if ramp is not None and ramp is not pd.NA and bool(ramp) else None
    c_run = inp.get("C") or cycle.params_circumference(row)
    if cyc and c_run:
        c_cyc = c * float(np.mean(np.diff(cyc["time_ramp_s"])))
        if abs(c_cyc - c_run) > 1.0:   # cycle files and tables otherwise agree to the mm
            out.append(f"3: cycle circumference {c_cyc:.3f} m, run {c_run:.3f} m")
    if "C" in inp and not inp["C"]:
        out.append("4: inputs/C = 0")
    if cyc and getattr(row, "origin", None) == "map" and not has_code(row, MAP_SR_FIX):
        out.append("8: SR at the injection energy (origin map)")
    if getattr(row, "origin", None) == "map" and not has_code(row, MAP_NOISE_FIX):
        out.append("10: map quantum noise too strong by sqrt(2)")
    ibs = getattr(row, "ibs", None)
    if ibs is not None and ibs is not pd.NA and bool(ibs):
        origin = getattr(row, "origin", None)
        if origin == "map" and not has_code(row, MAP_IBS_FIX):
            out.append("7: IBS has no effect (origin map)")
        elif origin == "lattice" and not has_code(row, IBS_KICK_FIX):
            if cyc:
                out.append("5: IBS rates at the injection energy")
            out.append("6: IBS rates with N / (MPI ranks)")
        ranks = num(row, "mpi_size")
        if (origin != "map" or has_code(row, MAP_IBS_FIX)) and ranks != 1 \
                and not has_code(row, IBS_RANKS_FIX):
            out.append(f"38: IBS kick from the particles of each rank ({ranks:.0f} ranks)" if ranks
                       else "38: IBS kick from the particles of each rank (rank count unknown)")
    origin = getattr(row, "origin", None)
    ranks = num(row, "mpi_size")
    if (flag(row, "wake") or flag(row, "damper")) and not has_code(row, WAKE_RANKS_FIX) and ranks != 1:
        out.append(f"9: wake and damper per MPI rank ({ranks:.0f} ranks)" if ranks
                   else "9: wake and damper per MPI rank (rank count unknown)")
    if flag(row, "wake"):
        if not has_code(row, WAKE_SIGN_FIX):
            out.append("11: longitudinal wake sign inverted")
        if not has_code(row, WAKE_BETA_FIX):
            out.append("12: wake normalised to <beta>, applied at the local beta")
    if cyc and origin == "lattice" and not has_code(row, LATTICE_LAG_FIX):
        out.append("13: RF lag fixed at injection (origin lattice)")
    jobs, n_turns = num(row, "n_jobs"), num(row, "n_turns")
    if not has_code(row, RESUME_FIX):
        if jobs and jobs > 1:
            out.append(f"14: resumed over {jobs:.0f} jobs, turns may be missing or repeated")
        if getattr(row, "status", None) == "completed" and n_turns and run["turns"] != n_turns:
            out.append(f"14: completed with {run['turns']} of {n_turns:.0f} turns")
    if flag(row, "ibs") and not has_code(row, IBS_POINT_FIX):
        out.append("16: IBS kick not at minimum dispersion")
    if not has_code(row, COUPLING_FIX):
        out.append("17: vertical coupling of the parameter table ignored")
    if origin == "map" and not has_code(row, MAP_MODEL_FIX):
        out.append("20: map model omissions")
    if flag(row, "damper") and not has_code(row, DAMPER_GAIN_FIX):
        out.append("21: damper amplitude damping time 619 turns, 310 intended")
    if not has_code(row, STATS_LOSS_FIX):
        out.append("21: emit_s about zero; particles lost beyond 1 m kept in the moments")
    if origin == "map" and flag(row, "jitter_t") and not has_code(row, JITTER_FIX):
        out.append("21: transverse jitter action 8.1x (x), 2.4x (y) that of the lattice")
    if flag(row, "code_commits_mixed"):
        out.append("19: jobs of the run ran different code commits (the first is indexed)")
    if not has_code(row, TUNE_FIX):
        out.append("22: tunes lowered by the lattice slicing")
    if origin == "lattice" and text(inp, "bunch") == "matched" and not has_code(row, MATCHED_FIX):
        out.append("23: matched bunch longitudinally mismatched (origin lattice)")
    if (text(inp, "energy_point") == "extraction" or text(inp, "mode") == "toy") and not has_code(row, TAPER_FIX):
        out.append("24: lattice tapered at the energy of the optics file")
    if origin == "map":
        noise, ramped = bool(inp.get("gaussian_noise")), bool(cyc)
        if (ramped or num(row, "rf_freq_override_hz")) and not has_code(row, MAP_RF_EQ_FIX):
            out.append("25: map longitudinal equilibrium at the table RF")
        if noise and not has_code(row, MAP_DIFFUSION_FIX):
            out.append("26: map quantum excitation short of the lattice diffusion")
        if inp.get("taper") and not has_code(row, MAP_TAPER_FIX):
            out.append("27: map RF phase without the lattice taper phase")
        if not has_code(row, MAP_CHROMA_CO_FIX):
            out.append("28: map chromatic phase counted twice about the closed-orbit delta")
        if ramped or not has_code(row, MAP_SEGMENT_FIX):
            out.append("29: map longitudinal segment block off the lattice (large closed-orbit delta)")
        if not has_code(row, MAP_SEGMENT_FIX):
            out.append("30, 31: map dispersion transform not symplectic; positions damped, not angles")
        if ramped and not has_code(row, MAP_PARTITION_FIX):
            out.append("32: map ramp damping with the partition of injection")
        if ramped and has_code(row, MAP_HQ) and not has_code(row, MAP_HQ_ORBIT_FIX):
            out.append("33: map ramp quadrupole radiation about a stale delta_co")
        if ramped and noise and not has_code(row, MAP_RAMP_NOISE_FIX):
            out.append("34: map ramp quantum excitation scaled from injection")
        if flag(row, "wake") and has_code(row, MATCHED_FIX) and not has_code(row, MAP_MONTAGUE_FIX):
            out.append("35: map chromatic phase without the Montague boundary terms")
        if not has_code(row, MAP_HQ):
            out.append("37: map does not conserve the lattice closed orbit, Qs, damping and equilibria")
        transverse = flag(row, "wake") and text(inp, "wake_columns") != "longitudinal"
        if (transverse or flag(row, "damper")) and not has_code(row, MAP_FRAME_FIX):
            out.append("36: map optics at the wake kick fixed in delta")
    if flag(row, "wake") or flag(row, "damper"):
        f_out = run["bunch"].get("f_out_window")
        if f_out is None:
            out.append("42: wake window from the turn-0 extremes, particles outside not counted")
        elif len(f_out) and np.nanmax(f_out) > 1e-4:
            out.append(f"42: up to {np.nanmax(f_out):.1e} of the particles outside the wake window")
    if flag(row, "wake") and text(inp, "bunch") != "equilibrium":
        out.append("44: start away from the equilibrium with wake, centroid transient after injection")
    return "; ".join(out)


def flag(row, key: str) -> bool:
    """Boolean run index column, False when missing."""
    v = getattr(row, key, None)
    return v is not None and v is not pd.NA and bool(v)


def text(inp: dict, key: str) -> str:
    """String HDF5 input ("" when missing); h5py returns bytes."""
    v = inp.get(key, b"")
    return v.decode() if isinstance(v, bytes) else str(v)


def num(row, key: str) -> float | None:
    """Numeric run index column, None when missing."""
    v = getattr(row, key, None)
    return None if v is None or pd.isna(v) else float(v)


def cycle_beta_gamma(row, run: dict):
    """beta gamma per turn of a ramp run from its cycle file and circumference (HDF5 inputs/C, else the parameter table); MONITOR_BG when the
    run stored it itself; a reason string when the cycle cannot be read; None for fixed-energy runs."""
    ramp = getattr(row, "ramp", None)
    if ramp is None or ramp is pd.NA or not bool(ramp):
        return None
    if has_code(row, MONITOR_BG):
        return MONITOR_BG
    cyc = cycle.for_run(row)
    if not cyc:
        return f"cycle file {getattr(row, 'input_ramp_path', None)} not found with the recorded sha256"
    circumference = run["inputs"].get("C") or cycle.params_circumference(row)   # some 2026-06-12 runs wrote C = 0
    if not circumference:
        return "no circumference (HDF5 inputs/C, parameter table) to map turns to the cycle time"
    return cycle.beta_gamma(cyc, np.arange(run["turns"]), float(circumference))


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
            return {"summary_status": "kept", **{k: a[k] for k in ("turns", "Qs", "emit_n_method", "known_issues", *SCALARS)}}
    run = load_run(h5)
    if run is None:
        return {"summary_status": "unreadable"}
    if not run["turns"]:
        return {"summary_status": "no_turns"}
    s = summary(run, cycle_beta_gamma(row, run))
    s["known_issues"] = known_issues(row, run)
    write_summary(dst, s, {**src, "summariser": code})
    return {"summary_status": "written", **{k: s[k] for k in ("turns", "Qs", "emit_n_method", "known_issues", *SCALARS)}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="summarise every run again")
    a = ap.parse_args()
    root = Path(os.environ["XSH_RESULTS"]).parent
    index = pd.read_parquet(root / "run_index.parquet")
    index_meta = pq.read_schema(root / "run_index.parquet").metadata or {}
    managed = index[index.source.eq("experiments") | index.config_json.notna()]
    managed = managed.sort_values("source", key=lambda c: c.ne("experiments"), kind="stable")
    dup = managed.exp_id.duplicated()   # summaries are keyed by exp_id: a legacy copy of a managed run is skipped
    if dup.any():
        print(f"{int(dup.sum())} legacy runs share an exp_id with an earlier row, not summarised: {sorted(managed.exp_id[dup])}")
    managed = managed[~dup]
    out = root / "summaries"
    (out / "runs").mkdir(parents=True, exist_ok=True)

    code = json.dumps(code_version())
    rows = [{"exp_id": r.exp_id, **summarise_run(r, out / "runs", a.force, code)} for r in managed.itertuples()]
    summ = pd.DataFrame(rows)
    table = managed.merge(summ, on="exp_id", how="left")
    table["turns"] = table["turns"].astype("Int64")
    meta = {"description": "FCCee run summaries: run_index.parquet rows with known settings + per-run summary scalars",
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
    print(f"{len(managed)} runs with known settings ({int(managed.source.ne('experiments').sum())} legacy), "
          f"{len(index) - len(managed)} without (not summarised)")
    print(f"{size / 1e6:.1f} MB in {out / 'runs'}" + (f"; {len(orphans)} summaries of runs no longer indexed" if orphans else ""))
    print(f"wrote {out / 'runs.parquet'}")


if __name__ == "__main__":
    main()
