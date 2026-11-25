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

Resources of a managed run come from the scheduler records of all its jobs (resubmits included), dumped by
tools/site.sh into XSH_RUN_STATE/.accounting/<sched>.tsv: wall time, allocated CPUs, CPU time used, memory, GPUs,
measured energy. Energy and carbon follow sites/footprint.yaml (method and sources there), with the CPU model the
job recorded (job_history host_*). Columns stay empty when an input is missing; energy_method says which.

Paths and scheduler come from sites/<site>.env (XSH_RUN_STATE, XSH_RESULTS, SCHED, XSH_SITE).
From the laptop:
    tools/site.sh cc index               # writes <results root>/run_index.parquet
    tools/site.sh cc index --dry-run     # print the summary, write nothing
"""
import argparse
import functools
import getpass
import hashlib
import json
import os
import pickle
import subprocess
import re
import tempfile
import zoneinfo
from datetime import datetime, timezone

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

from _classes.experiment_manager import code_version, site_roots

PBS_BASE, _results = site_roots()
RESULTS_ROOT = os.path.dirname(_results)
SCHED = os.environ.get("SCHED", "slurm")
SITE = os.environ.get("XSH_SITE")
HERE = os.path.dirname(os.path.abspath(__file__))
ERAS = yaml.safe_load(open(os.path.join(HERE, "input_eras.yaml")))
FOOTPRINT = yaml.safe_load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sites", "footprint.yaml")))
CC_TZ = zoneinfo.ZoneInfo("Europe/Paris")   # metadata.json timestamps are naive CC local time

CONFIG_COLUMNS = {   # config.json key -> column; every other config key becomes a column of the same name
    "scenario": "scenario", "origin": "origin", "mode": "mode", "bunch": "bunch",
    "n_macroparticles": "n_macroparticles", "n_turns": "n_turns", "wake": "wake", "ibs": "ibs",
    "transverse_damper": "damper", "space_charge": "space_charge", "ramp": "ramp",
    "Np_override": "np_override", "rf_freq_override": "rf_freq_override_hz",
    "sigmaz_override": "sigmaz_override_m", "wakefile": "wakefile", "seed": "seed",
}
UNITS = {"rf_freq_override_hz": "Hz", "sigmaz_override_m": "m", "np_override": "particles per bunch",
         "size_bytes": "byte", "runtime_s": "s",
         "wall_h": "h", "cpus": "logical CPU", "cpu_h_alloc": "CPU h (allocated)", "cpu_h_used": "CPU h (used)",
         "cpu_usage": "1", "mem_gb_alloc": "GB", "max_rss_gb": "GB", "gpu_h": "GPU h", "energy_kwh": "kWh (incl. PUE)",
         "co2e_grid_kg": "kg CO2e (electricity)", "co2e_lca_kg": "kg CO2e (life cycle, centre factor)"}
ACCT_FLOAT = ("wall_h", "cpu_h_alloc", "cpu_h_used", "cpu_usage", "mem_gb_alloc", "max_rss_gb", "gpu_h",
              "energy_kwh", "co2e_grid_kg", "co2e_lca_kg")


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


def first_with(history, key):
    return next((h for h in history if key in h), {})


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


UNIT = {"K": 2**10, "M": 2**20, "G": 2**30, "T": 2**40}


def nbytes(v):
    """Slurm size (38873420K, 96G) in bytes."""
    m = re.fullmatch(r"([\d.]+)([KMGT]?)", v or "")
    return float(m[1]) * UNIT.get(m[2], 1) if m else None


def seconds(v):
    """Slurm duration [D-]HH:MM:SS[.mmm] or MM:SS.mmm in seconds."""
    if not v:
        return None
    d, _, t = v.rpartition("-")
    parts = [float(x) for x in t.split(":")]
    return (int(d) if d else 0) * 86400 + sum(x * 60 ** i for i, x in enumerate(reversed(parts)))


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def scheduler_records():
    """Job id -> {wall_s, cpus, cpu_s, mem_b, rss_b, gpus, energy_j, billing}, the last record of each job."""
    path = os.path.join(PBS_BASE, ".accounting", f"{SCHED}.tsv")
    jobs = {}
    if not os.path.isfile(path):
        return jobs
    with open(path) as f:
        for line in f:
            if SCHED == "condor":
                c = line.rstrip("\n").split("\t")
                if len(c) < 11:
                    continue
                user, sys_ = num(c[3]), num(c[4])
                jobs[f"{c[0]}.{c[1]}"] = {
                    "wall_s": num(c[2]), "cpus": num(c[5]) or num(c[6]),
                    "cpu_s": user + sys_ if user is not None and sys_ is not None else None,
                    "mem_b": (num(c[8]) or 0) * 2**20 or None, "rss_b": (num(c[7]) or 0) * 2**20 or None,
                    "gpus": num(c[9]) or 0, "energy_j": None, "billing": None}
                continue
            c = line.rstrip("\n").split("|")
            if len(c) < 8:
                continue
            job, _, step = c[0].partition(".")
            if step:   # steps carry the peak memory
                if job in jobs:
                    rss = nbytes(c[4])
                    jobs[job]["rss_b"] = max(filter(None, (jobs[job]["rss_b"], rss)), default=None)
                continue
            tres = dict(kv.split("=", 1) for kv in c[2].split(",") if "=" in kv)
            jobs[job] = {"wall_s": num(c[1]), "cpus": num(tres.get("cpu")),
                         "cpu_s": seconds(c[3]) or None,   # 0 when the site gathers no CPU time (CRIANN)
                         "mem_b": nbytes(tres.get("mem")), "rss_b": None, "gpus": num(tres.get("gres/gpu")) or 0,
                         "energy_j": num(c[5]) or None, "billing": num(tres.get("billing"))}
    return jobs


def param(site, key):
    """(value, unverified flag) of a site parameter in footprint.yaml; (None, False) when absent."""
    p = (FOOTPRINT["sites"].get(site) or {}).get(key) or {}
    return p.get("value"), bool(p.get("unverified"))


def resources(history, records):
    """Resource, energy and carbon columns of a run, summed over the jobs of its job_history."""
    ids = list(dict.fromkeys(str(h.get("job_id")) for h in history if h.get("job_id") not in (None, "local")))
    hw = {str(h["job_id"]): h for h in history if "host_cpu_model" in h}
    jobs = [(j, records[j]) for j in ids if j in records]
    out = {"acct_jobs": len(jobs), "host_cpu_model": next((hw[j]["host_cpu_model"] for j in reversed(ids) if j in hw), None)}
    if not jobs:
        out["energy_method"] = "missing: no scheduler record" if ids else "missing: no scheduler job"
        return out
    h = [r["wall_s"] / 3600 if r["wall_s"] is not None else None for _, r in jobs]
    if None in h or any(r["cpus"] is None for _, r in jobs):
        out["energy_method"] = "missing: incomplete scheduler record"
        return out
    used = [r["cpu_s"] for _, r in jobs]
    out.update({
        "wall_h": sum(h), "cpus": int(jobs[-1][1]["cpus"]),
        "cpu_h_alloc": sum(t * r["cpus"] for t, (_, r) in zip(h, jobs)),
        "cpu_h_used": sum(used) / 3600 if None not in used else None,
        "mem_gb_alloc": jobs[-1][1]["mem_b"] / 1e9 if jobs[-1][1]["mem_b"] else None,
        "max_rss_gb": max((r["rss_b"] for _, r in jobs if r["rss_b"]), default=None),
        "gpu_h": sum(t * r["gpus"] for t, (_, r) in zip(h, jobs)),
    })
    if out["max_rss_gb"]:
        out["max_rss_gb"] /= 1e9
    if out["cpu_h_used"] is not None and out["cpu_h_alloc"]:
        out["cpu_usage"] = out["cpu_h_used"] / out["cpu_h_alloc"]

    pue, pue_unv = param(SITE, "pue")
    unverified = set()
    kwh, methods, missing = 0.0, set(), None
    for t, (j, r) in zip(h, jobs):
        if r["energy_j"]:   # measured by the scheduler (RAPL: CPU and DRAM)
            kwh += r["energy_j"] / 3.6e6
            methods.add("measured")
            continue
        host = hw.get(j, {})
        cpu = FOOTPRINT["cpus"].get(host.get("host_cpu_model"))
        if r["gpus"]:
            missing = "GPU power not in footprint.yaml"
        elif not host:
            missing = "no hardware record (job before v22.19)"
        elif not cpu:
            missing = f"CPU model not in footprint.yaml: {host.get('host_cpu_model')}"
        elif not host.get("host_threads_per_core"):
            missing = "threads per core not recorded"
        if missing:
            break
        usage = min(1.0, r["cpu_s"] / (r["cpus"] * r["wall_s"])) if r["cpu_s"] is not None and r["wall_s"] else 1.0
        watts = r["cpus"] * cpu["tdp_w"] / (cpu["cores"] * host["host_threads_per_core"]) * usage \
            + (r["mem_b"] or 0) / 1e9 * FOOTPRINT["memory_w_per_gb"]["value"]
        kwh += t * watts / 1000
        methods.add("estimated" if r["cpu_s"] is not None else "estimated, usage 1")
    if missing:
        out["energy_method"] = f"missing: {missing}"
    elif pue is None:
        out["energy_method"] = f"missing: no PUE for site {SITE} in footprint.yaml"
    else:
        out["energy_kwh"] = kwh * pue
        unverified |= {"pue"} if pue_unv else set()
        out["energy_method"] = " + ".join(sorted(methods)) + (f" ({len(ids) - len(jobs)} job(s) without record)" if len(jobs) < len(ids) else "")
        grid, unv = param(SITE, "grid_gco2e_per_kwh")
        if grid is not None:
            out["co2e_grid_kg"] = out["energy_kwh"] * grid / 1000
            unverified |= {"grid"} if unv else set()
    lca, unv = param(SITE, "lca_gco2e_per_core_h")
    billing = [r["billing"] for _, r in jobs]
    if lca is not None and None not in billing:   # centre factors are per accounted core-hour (Slurm billing)
        out["co2e_lca_kg"] = sum(t * b for t, b in zip(h, billing)) * lca / 1000
        unverified |= {"lca"} if unv else set()
    out["footprint_unverified"] = ",".join(sorted(unverified)) or None
    return out


@functools.cache
def git_out(*args):
    """stdout bytes of a git command in this clone; None when it fails (unknown commit or path)."""
    try:
        return subprocess.run(["git", "-C", HERE, *args], capture_output=True, timeout=60, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None


@functools.cache
def commit_time(commit):
    return datetime.fromisoformat(git_out("show", "-s", "--format=%cI", commit).decode().strip())


def era_end(era):
    """End of an era: a commit (its commit time) or a time stamp (YAML reads it as a datetime)."""
    b = era["before"]
    return b if isinstance(b, datetime) else commit_time(b)


def cycle_turns(data):
    """Number of turns of a cycle file (trusted repo input, same pickle the simulation reads)."""
    return len(pickle.loads(data)["turn"]["turn_ramp"])


def version_label(role, path, data):
    """Readable version of an input file: the parameter table's own version field, else the file name."""
    if role == "params":
        try:
            d = json.loads(data)
            return (d.get("metadata") or {}).get("version") or d.get("version")
        except (TypeError, ValueError):
            return None
    return os.path.splitext(os.path.basename(path))[0] if path else None


def input_columns(inputs, cfg, created, commit):
    """input_<role>_{path,sha256,upstream,version} and input_method. Recorded inputs as recorded; runs older than
    the recording get the files of their era (input_eras.yaml)."""
    if inputs:
        out = {"input_method": "recorded"}
        for role, rec in inputs.items():
            out.update({f"input_{role}_{k}": v for k, v in rec.items()})
            # the file content at the run's commit, else at an era commit, whichever has the recorded sha256
            found = (git_out("show", f"{c}:code/{rec.get('path')}") for c in [commit, *(e["commit"] for e in ERAS["eras"])] if c)
            data = next((d for d in found if d is not None and hashlib.sha256(d).hexdigest() == rec.get("sha256")), None)
            out[f"input_{role}_version"] = version_label(role, rec.get("path"), data)
        return out
    if created is None:
        return {"input_method": "missing: no creation time"}
    if created >= commit_time(ERAS["recorded_from"]):
        return {"input_method": "missing: not recorded (run created after recording started)"}
    era = next((e for e in ERAS["eras"] if created < era_end(e)), None)
    if era is None:
        return {"input_method": "missing: no era in input_eras.yaml"}
    roles = ["params", "lattice"] + [r for r in ("wake", "ramp") if cfg.get(r)]
    if cfg.get("ramp"):
        data = git_out("show", f"{era['commit']}:code/{era['files']['ramp']}")
        if data is not None and cfg.get("n_turns") and cycle_turns(data) < cfg["n_turns"]:
            return {"input_method": f"missing: era {era['commit']} cycle has {cycle_turns(data)} turns, run has {cfg['n_turns']}"}
    out = {"input_method": f"reconstructed:era {era['commit']}"}
    for role in roles:
        path = (cfg.get("wakefile") if role == "wake" else None) or era["files"][role]
        data = git_out("show", f"{era['commit']}:code/{path}")
        out.update({f"input_{role}_path": path, f"input_{role}_upstream": None,
                    f"input_{role}_sha256": hashlib.sha256(data).hexdigest() if data is not None else None,
                    f"input_{role}_version": version_label(role, path, data) if data is not None else None})
    return out


def managed_rows(problems, live, write, stale, records):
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
        code = first_with(history, "code_commit")   # the code the run was tracked with (KNOWN_ISSUES 19)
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
            "code_commits_mixed": len({h["code_commit"] for h in history if "code_commit" in h}) > 1,
            "slurm_job_id": m.get("slurm_job_id"), "n_jobs": len({h.get("job_id") for h in history}),
            "mpi_size": m.get("mpi_size"),
            "created_at": local_time(m.get("created_at")), "completed_at": local_time(m.get("completed_at")),
            "modified_at": modified,
            "total_turns": m.get("total_turns"), "completed_turns": m.get("completed_turns"),
            "runtime_s": m.get("compute", {}).get("total_runtime_seconds"),
            "path": sps_dir, "pbs_path": os.path.join(PBS_BASE, exp_id),
            "size_bytes": size, "n_files": n, "provenance_file": None,
            "config_json": json.dumps(cfg, sort_keys=True) if cfg else None,
            **resources(history, records),
        }
        row.update({col: cfg.get(key) for key, col in CONFIG_COLUMNS.items()})
        row.update({k: json.dumps(v) if isinstance(v, (list, dict)) else v
                    for k, v in cfg.items() if k not in CONFIG_COLUMNS and k not in ("comp", "dir_name") and k not in row})
        row.update({k: v for k, v in env.items() if k.startswith("env_")})
        row.update(input_columns(inputs, cfg, row["created_at"], code.get("code_commit")))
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


def hdf5_inputs(run_dir):
    """Scalars of /inputs in the run's output_combined.h5, else output_live.h5; {} when neither is readable."""
    os.environ.setdefault("HDF5_USE_FILE_LOCKING", "FALSE")
    import h5py   # in the image; only unmanaged runs need it
    for name in ("output_combined.h5", "output_live.h5"):
        try:
            with h5py.File(os.path.join(run_dir, "data", name), "r") as f:
                return {k: (v[()].decode() if isinstance(v[()], bytes) else v[()].item())
                        for k, v in f["inputs"].items() if isinstance(v, h5py.Dataset) and v.shape == ()}
        except (OSError, KeyError):
            continue
    return {}


def name_time(exp_id):
    """Creation time of an unmanaged run from its folder name: YYYYMMDD_HHMMSS (CC local time), else the day YYYYMMDD."""
    m = re.search(r"(\d{8}_\d{6})$", exp_id)
    if m:
        return datetime.strptime(m.group(1), "%Y%m%d_%H%M%S").replace(tzinfo=CC_TZ)
    m = re.search(r"_(\d{8})_", exp_id)
    return datetime.strptime(m.group(1), "%Y%m%d").replace(tzinfo=CC_TZ) if m else None


def unmanaged_rows(known_paths, columns):
    """Legacy run folders; settings from the HDF5 /inputs keys that are config keys or columns of managed runs."""
    for d, dirs, _ in os.walk(RESULTS_ROOT):
        if os.path.realpath(d) in known_paths:
            dirs[:] = []
            continue
        if is_run_dir(d):
            dirs[:] = []   # a run does not contain runs
            size, n, modified = dir_stats(d)
            rel = os.path.relpath(d, RESULTS_ROOT)
            row = {"exp_id": os.path.basename(d), "source": os.path.dirname(rel) or ".",
                   "site": "criann" if "criann" in rel else None, "status": "unmanaged",
                   "modified_at": modified, "path": d, "size_bytes": size, "n_files": n,
                   "provenance_file": nearest_provenance(d)}
            cfg = hdf5_inputs(d)
            if cfg:
                markers = os.listdir(os.path.join(d, "data"))
                row["status"] = "completed" if ".completed" in markers else "failed" if ".failed" in markers else "unmanaged"
                row["created_at"] = name_time(row["exp_id"])
                row["config_json"] = json.dumps(cfg, sort_keys=True)
                row.update({col: cfg[key] for key, col in CONFIG_COLUMNS.items() if key in cfg})
                row.update({k: v for k, v in cfg.items() if k in columns and k not in row})
                row.update(input_columns({}, cfg, row["created_at"], None))
            yield row


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print the summary, write nothing")
    args = ap.parse_args()

    problems, stale = [], []
    live = live_jobs()
    records = scheduler_records()
    managed = list(managed_rows(problems, live, not args.dry_run, stale, records))
    known = {r["path"] for r in managed if r.get("status") != "invalid_output_path" and r.get("path")}
    rows = managed + list(unmanaged_rows(known, set().union(*managed)))
    df = pd.DataFrame(rows)
    for col in df.columns:
        if col.endswith("_at"):
            df[col] = pd.to_datetime(df[col], utc=True)
        elif col in ("total_turns", "completed_turns", "n_macroparticles", "n_turns", "n_jobs",
                     "size_bytes", "n_files", "acct_jobs", "cpus", "mpi_size"):
            df[col] = df[col].astype("Int64")
        elif col in ("wake", "ibs", "damper", "space_charge", "ramp"):
            df[col] = df[col].astype("boolean")
        elif col in ("np_override", "rf_freq_override_hz", "sigmaz_override_m", "runtime_s", "seed", *ACCT_FLOAT):   # seed: NaN = unseeded run
            df[col] = df[col].astype("float64")
        else:
            num = pd.to_numeric(df[col], errors="coerce")   # numeric config values stay numeric
            df[col] = num if num.notna().sum() == df[col].notna().sum() and df[col].notna().any() else df[col].astype("string")
    df = df.sort_values(["source", "exp_id"], ignore_index=True)

    print(f"{len(df)} runs under {RESULTS_ROOT} ({df['size_bytes'].sum() / 1e9:.1f} GB)")
    print(df.groupby("source", dropna=False).agg(runs=("exp_id", "size"), GB=("size_bytes", lambda s: round(s.sum() / 1e9, 2))).to_string())
    print(f"managed runs without code version (pre v22.1): {int((df['source'].eq('experiments') & df['code_commit'].isna()).sum())}")
    m = df[df["source"].eq("experiments")]
    print("inputs per run:")
    print(m["input_method"].fillna("unset").str.replace(r"era \w+", "era", regex=True).value_counts().to_string())
    legacy = df[df["source"].ne("experiments") & df.get("config_json", pd.Series(dtype=str)).notna()]
    print(f"legacy runs with settings from HDF5 /inputs: {len(legacy)} of {int(df['source'].ne('experiments').sum())}")
    if len(legacy):
        print(legacy.groupby(["ramp", "input_method"], dropna=False).size().to_string())
    print(f"scheduler records: {len(records)} jobs; energy per run ({SITE}):")
    print(m["energy_method"].fillna("unset").str.replace(r"\(\d+ job\(s\)", "(n job(s)", regex=True).value_counts().to_string())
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
