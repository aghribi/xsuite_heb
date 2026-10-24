#!/usr/bin/env python3
"""
build_run_index.py: one Parquet row per simulation run found on the current site.

Runs are either managed (ExperimentManager: metadata.json + config.json under
PBS_BASE) or unmanaged (any directory under the results root whose data/ is
empty or holds run output: .h5/.hdf5, statistics*.json, a .completed/.failed
marker; e.g. legacy/ and results_criann/). Unmanaged rows carry the nearest
PROVENANCE.md instead of a code version.

A managed run still marked 'running' whose last scheduler job has left the queue
is set to 'interrupted' (metadata.json + data/ marker), with the job's final
state in errors. Resume stays explicit: --resume <exp_id>.

Paths and scheduler come from sites/<site>.env (XSH_RUN_STATE, XSH_RESULTS, SCHED).
From the laptop:
    tools/site.sh cc index               # writes <results root>/run_index.parquet
    tools/site.sh cc index --dry-run     # print the summary, write nothing
"""
import argparse
import getpass
import json
import os
import subprocess
import tempfile
import zoneinfo
from datetime import datetime, timezone

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from _classes.experiment_manager import code_version, site_roots

PBS_BASE, _results = site_roots()
RESULTS_ROOT = os.path.dirname(_results)
SCHED = os.environ.get("SCHED", "slurm")
CC_TZ = zoneinfo.ZoneInfo("Europe/Paris")   # metadata.json timestamps are naive CC local time

CONFIG_COLUMNS = {   # config.json key -> column; every other config key becomes a column of the same name
    "scenario": "scenario", "origin": "origin", "mode": "mode", "bunch": "bunch",
    "n_macroparticles": "n_macroparticles", "n_turns": "n_turns", "wake": "wake", "ibs": "ibs",
    "transverse_damper": "damper", "space_charge": "space_charge", "ramp": "ramp",
    "Np_override": "np_override", "rf_freq_override": "rf_freq_override_hz",
    "sigmaz_override": "sigmaz_override_m", "wakefile": "wakefile", "seed": "seed",
}
UNITS = {"rf_freq_override_hz": "Hz", "sigmaz_override_m": "m", "np_override": "particles per bunch",
         "size_bytes": "byte", "runtime_s": "s"}


def dir_stats(path):
    size = n = 0
    latest = None
    for d, _, files in os.walk(path):
        for f in files:
            try:
                st = os.stat(os.path.join(d, f))
            except OSError:
                continue
            size += st.st_size
            n += 1
            latest = max(latest or st.st_mtime, st.st_mtime)
    modified = datetime.fromtimestamp(latest, timezone.utc) if latest else None
    return size, n, modified


def atomic_write(path, write, mode=0o644):
    """write(tmp_path) into a fresh O_EXCL temp file next to path, then rename it onto path."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix="." + os.path.basename(path) + ".")
    try:
        os.fchmod(fd, mode)
        os.close(fd)
        write(tmp)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def local_time(s):
    return datetime.fromisoformat(s).replace(tzinfo=CC_TZ) if s else None


def last_with(history, key):
    return next((h for h in reversed(history) if key in h), {})


def run(*args):
    return subprocess.run(args, capture_output=True, text=True, timeout=120, check=True).stdout


def live_jobs():
    """Job ids of this user still in the queue; None when the scheduler is not reachable."""
    try:
        if SCHED == "condor":
            return {f"{c}.{p}" for c, p in (l.split() for l in run("condor_q", "-af", "ClusterId", "ProcId").splitlines())}
        return {j.split("_")[0] for j in run("squeue", "-h", "-u", getpass.getuser(), "-o", "%i").split()}
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def final_state(job):
    """Final scheduler state of a job that left the queue."""
    try:
        if SCHED == "condor":
            out = run("condor_history", job, "-limit", "1", "-af", "JobStatus", "ExitCode").split()
            return {"3": "REMOVED", "4": "COMPLETED", "5": "HELD"}.get(out[0], out[0]) + (f" exit {out[1]}" if len(out) > 1 else "") if out else "unknown"
        return (run("sacct", "-j", job, "-X", "-n", "-P", "-o", "State").splitlines() or ["unknown"])[0]
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def reconcile_stale(exp_id, mfile, m, sps_dir, live, write, stale):
    """A run left 'running' by a job that is gone (OOM, node failure, kill -9) becomes 'interrupted'."""
    history = m.get("job_history", [])
    job = str(history[-1].get("job_id") if history else m.get("slurm_job_id"))
    if live is None or m.get("status") != "running" or job in live or job == "local":
        return
    state = final_state(job)
    stale.append((exp_id, job, state))
    now = datetime.now(CC_TZ).replace(tzinfo=None).isoformat()
    m["status"] = "interrupted"
    m["interrupted_at"] = now
    m.setdefault("errors", []).append({"timestamp": now, "error":
        f"{SCHED} job {job} ended ({state}) while status was running; marked interrupted by build_run_index"})
    if not write:
        return
    def dump(tmp):
        with open(tmp, "w") as f:
            json.dump(m, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
    atomic_write(mfile, dump, os.stat(mfile).st_mode & 0o777)
    data = os.path.join(sps_dir, "data")
    if os.path.isdir(data):
        if os.path.exists(os.path.join(data, ".running")):
            os.remove(os.path.join(data, ".running"))
        open(os.path.join(data, ".interrupted"), "a").close()


def managed_rows(problems, live, write, stale):
    for exp_id in sorted(os.listdir(PBS_BASE)):
        mfile = os.path.join(PBS_BASE, exp_id, "metadata.json")
        if not os.path.isfile(mfile):
            continue
        try:
            with open(mfile) as f:
                m = json.load(f)
            cfile = os.path.join(PBS_BASE, exp_id, "config.json")
            cfg = json.loads(open(cfile).read()) if os.path.isfile(cfile) else {}
        except (OSError, json.JSONDecodeError) as e:
            problems.append(f"{mfile}: {e}")
            yield {"exp_id": exp_id, "source": "experiments", "status": "unreadable_metadata",
                   "path": os.path.join(PBS_BASE, exp_id)}
            continue
        history = m.get("job_history", [])
        code = last_with(history, "code_commit")
        inputs = last_with(history, "input_files").get("input_files", {})
        env = last_with(history, "env_hash")
        sps_dir = os.path.realpath(m.get("output_paths", {}).get("sps_dir") or os.devnull)
        inside = os.path.commonpath([sps_dir, os.path.realpath(RESULTS_ROOT)]) == os.path.realpath(RESULTS_ROOT)
        if inside:
            reconcile_stale(exp_id, mfile, m, sps_dir, live, write, stale)
        size, n, modified = dir_stats(sps_dir) if inside and os.path.isdir(sps_dir) else (None, None, None)
        row = {
            "exp_id": exp_id, "source": "experiments", "site": cfg.get("comp"),
            "status": m.get("status") if inside else "invalid_output_path",
            "code_branch": code.get("code_branch"), "code_version": code.get("code_version"),
            "code_commit": code.get("code_commit"),
            "slurm_job_id": m.get("slurm_job_id"), "n_jobs": len({h.get("job_id") for h in history}),
            "created_at": local_time(m.get("created_at")), "completed_at": local_time(m.get("completed_at")),
            "modified_at": modified,
            "total_turns": m.get("total_turns"), "completed_turns": m.get("completed_turns"),
            "runtime_s": m.get("compute", {}).get("total_runtime_seconds"),
            "path": sps_dir, "pbs_path": os.path.join(PBS_BASE, exp_id),
            "size_bytes": size, "n_files": n, "provenance_file": None,
            "config_json": json.dumps(cfg, sort_keys=True) if cfg else None,
        }
        row.update({col: cfg.get(key) for key, col in CONFIG_COLUMNS.items()})
        row.update({k: json.dumps(v) if isinstance(v, (list, dict)) else v
                    for k, v in cfg.items() if k not in CONFIG_COLUMNS and k not in ("comp", "dir_name") and k not in row})
        row.update({k: v for k, v in env.items() if k.startswith("env_")})
        for role, rec in inputs.items():
            row.update({f"input_{role}_{k}": v for k, v in rec.items()})
        yield row


def is_run_dir(path):
    data = os.path.join(path, "data")
    if not os.path.isdir(data):
        return False
    files = [f for _, _, fs in os.walk(data) for f in fs]
    # empty data/ = a run that wrote nothing; input models (csv, madx) also have a data/
    return not files or any(f.endswith((".h5", ".hdf5", ".completed", ".failed"))
                            or (f.startswith("statistics") and f.endswith(".json")) for f in files)


def nearest_provenance(path):
    while path.startswith(RESULTS_ROOT) and path != RESULTS_ROOT:
        p = os.path.join(path, "PROVENANCE.md")
        if os.path.isfile(p):
            return os.path.relpath(p, RESULTS_ROOT)
        path = os.path.dirname(path)
    return None


def unmanaged_rows(known_paths):
    for d, dirs, _ in os.walk(RESULTS_ROOT):
        if os.path.realpath(d) in known_paths:
            dirs[:] = []
            continue
        if is_run_dir(d):
            dirs[:] = []   # a run does not contain runs
            size, n, modified = dir_stats(d)
            rel = os.path.relpath(d, RESULTS_ROOT)
            yield {"exp_id": os.path.basename(d), "source": os.path.dirname(rel) or ".",
                   "site": "criann" if "criann" in rel else None, "status": "unmanaged",
                   "modified_at": modified, "path": d, "size_bytes": size, "n_files": n,
                   "provenance_file": nearest_provenance(d)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print the summary, write nothing")
    args = ap.parse_args()

    problems, stale = [], []
    live = live_jobs()
    managed = list(managed_rows(problems, live, not args.dry_run, stale))
    known = {r["path"] for r in managed if r.get("status") != "invalid_output_path" and r.get("path")}
    rows = managed + list(unmanaged_rows(known))
    df = pd.DataFrame(rows)
    for col in df.columns:
        if col.endswith("_at"):
            df[col] = pd.to_datetime(df[col], utc=True)
        elif col in ("total_turns", "completed_turns", "n_macroparticles", "n_turns", "n_jobs",
                     "size_bytes", "n_files"):
            df[col] = df[col].astype("Int64")
        elif col in ("wake", "ibs", "damper", "space_charge", "ramp"):
            df[col] = df[col].astype("boolean")
        elif col in ("np_override", "rf_freq_override_hz", "sigmaz_override_m", "runtime_s", "seed"):   # seed: NaN = unseeded run
            df[col] = df[col].astype("float64")
        else:
            num = pd.to_numeric(df[col], errors="coerce")   # numeric config values stay numeric
            df[col] = num if num.notna().sum() == df[col].notna().sum() and df[col].notna().any() else df[col].astype("string")
    df = df.sort_values(["source", "exp_id"], ignore_index=True)

    print(f"{len(df)} runs under {RESULTS_ROOT} ({df['size_bytes'].sum() / 1e9:.1f} GB)")
    print(df.groupby("source", dropna=False).agg(runs=("exp_id", "size"), GB=("size_bytes", lambda s: round(s.sum() / 1e9, 2))).to_string())
    print(f"managed runs without code version (pre v22.1): {int((df['source'].eq('experiments') & df['code_commit'].isna()).sum())}")
    if live is None:
        print(f"{SCHED} not reachable: stale 'running' runs not checked")
    for exp_id, job, state in stale:
        print(f"{'would mark' if args.dry_run else 'marked'} interrupted: {exp_id} (job {job}: {state})")
    for p in problems:
        print("unreadable:", p)
    if args.dry_run:
        return

    table = pa.Table.from_pandas(df, preserve_index=False)
    meta = {"description": "FCCee run index, one row per run (managed: ExperimentManager; unmanaged: legacy folders)",
            "built_at": datetime.now(timezone.utc).isoformat(), "builder": json.dumps(code_version()),
            "units": json.dumps(UNITS)}
    table = table.replace_schema_metadata({**(table.schema.metadata or {}), **{k: v.encode() for k, v in meta.items()}})
    out = os.path.join(RESULTS_ROOT, "run_index.parquet")
    atomic_write(out, lambda tmp: pq.write_table(table, tmp))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
