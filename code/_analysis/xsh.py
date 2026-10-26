#!/usr/bin/env python3
"""
xsh: terminal view of the xsuite_heb runs, on the laptop, from the summaries pulled to results_views/<site>/.

    tools/xsh runs [--where Q] [--site S] [--cols C ...] [--all]   one row per run
    tools/xsh scan --study S | --where Q --x P --by P ...           metrics against the scan value, thresholds
    tools/xsh compare RUN RUN ...                                   parameters that differ, provenance, metrics
    tools/xsh sites                                                 live state of every site (ssh), runs of the last 24 h
    tools/xsh view --study S [views.py options]                     HTML view in results_views/<site>/views/
    tools/xsh app [--port P]                                        workbench app in the browser (app.py)

Refresh the store first: make index SITE=x; make summarise SITE=x; make pull SITE=x.
Queries are pandas queries on summaries/runs.parquet (run index columns + per-run metrics, summarise.py).
RUN is an exp_id or a unique part of one.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from rich.console import Console
from rich.table import Table

import views
from summarise import SCALARS

REPO = Path(__file__).resolve().parents[2]
STORE = REPO / "results_views"
RUN_COLS = ["site", "exp_id", "status", "turns", "n_turns", "np_override", "f_rf_mhz", "chromaticity", "effects",
            "code_version", "env_hash", "emit_x_ratio", "sigma_e_tail"]
EFFECTS = {"wake": "W", "ibs": "IBS", "damper": "D", "space_charge": "SC", "ramp": "R"}   # flag column: short name
LABELS = {"np_override": "N", "f_rf_mhz": "f_RF MHz", "rf_freq_override_hz": "f_RF Hz", "chromaticity": "Q'",
          "code_version": "code", "env_hash": "image", "emit_x_ratio": "εx end/start", "emit_y_ratio": "εy end/start",
          "sigma_e_tail": "σδ tail", "sigma_z_tail": "σz tail [m]", "turns_done": "turns"}   # column headers
RESOURCES = ["acct_jobs", "wall_h", "cpus", "cpu_h_alloc", "cpu_h_used", "cpu_usage", "mem_gb_alloc", "max_rss_gb",
             "gpu_h", "host_cpu_model", "energy_kwh", "energy_method", "co2e_grid_kg", "co2e_lca_kg",
             "footprint_unverified"]   # from the run index (build_run_index.py, sites/footprint.yaml)
INPUTS = ["params", "lattice", "wake", "ramp"]   # input roles (input_<role>_*, build_run_index.py)
INPUT_COLS = [f"input_{r}_{k}" for r in INPUTS for k in ("version", "sha256")]
LIMIT = 40   # rows of `xsh runs` without --all
con = Console()


def stores() -> dict[str, Path]:
    return {p.parent.parent.name: p.parent.parent for p in sorted(STORE.glob("*/summaries/runs.parquet"))}


def built_at(root: Path) -> datetime:
    return datetime.fromisoformat(pq.read_schema(root / "summaries" / "runs.parquet").metadata[b"built_at"].decode())


def age(t: datetime) -> str:
    h = (datetime.now(timezone.utc) - t).total_seconds() / 3600
    return f"{h:.1f} h" if h < 48 else f"{h / 24:.0f} d"


def load(sites: list[str] | None) -> pd.DataFrame:
    st = stores()
    if not st:
        sys.exit(f"no summaries in {STORE}: make summarise SITE=x; make pull SITE=x")
    unknown = set(sites or []) - set(st)
    if unknown:
        sys.exit(f"no summaries for {sorted(unknown)}; pulled: {sorted(st)}")
    frames = []
    for s, root in st.items():
        if sites and s not in sites:
            continue
        con.print(f"[dim]{s}: summaries built {age(built_at(root))} ago ({root})[/dim]")
        frames.append(pd.read_parquet(root / "summaries" / "runs.parquet").assign(store=s))
    return pd.concat(frames, ignore_index=True)


def one_store(site: str | None) -> Path:
    st = stores()
    if site:
        if site not in st:
            sys.exit(f"no summaries for {site}; pulled: {sorted(st)}")
        return st[site]
    if len(st) != 1:
        sys.exit(f"several sites pulled ({', '.join(st)}): give --site")
    return next(iter(st.values()))


def select(df: pd.DataFrame, where: list[str] | None) -> pd.DataFrame:
    return pd.concat([df.query(q) for q in where]).drop_duplicates("exp_id") if where else df


def fmt(v) -> str:
    if v is None or v is pd.NA or (isinstance(v, float) and not np.isfinite(v)):
        return ""
    if isinstance(v, (float, np.floating)):
        return f"{v:.4g}"
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d %H:%M")
    s = str(v)
    return s[:8] if len(s) >= 40 and all(ch in "0123456789abcdef" for ch in s) else s   # hashes: 8 characters


def table(df: pd.DataFrame, title: str | None = None) -> Table:
    t = Table(title=title, title_justify="left", header_style="bold", show_lines=False, pad_edge=False)
    for c in df.columns:
        t.add_column(LABELS.get(c, str(c)), overflow="fold", no_wrap=c == "exp_id", justify="right" if df[c].dtype.kind in "fiu" else "left")
    for r in df.itertuples(index=False):
        t.add_row(*(fmt(v) for v in r))
    return t


def footprint(df: pd.DataFrame) -> str:
    """One line: resources, energy and carbon summed over the runs of df, with the runs each sum misses."""
    if "cpu_h_alloc" not in df:
        return "resources: not in these summaries (run index before v22.19)"
    def part(col, label, unit):
        v = df[col].dropna() if col in df else pd.Series(dtype=float)
        miss = len(df) - len(v)
        if v.empty:
            return f"{unit} {label}".strip() + ": none"
        return f"{v.sum():.4g} {unit} {label}".rstrip() + (f" ({miss} runs without)" if miss else "")
    return (f"resources of {len(df)} runs: " + ", ".join([part("cpu_h_alloc", "allocated", "CPU h"),
            part("cpu_h_used", "used", "CPU h"), part("energy_kwh", "", "kWh"),
            part("co2e_grid_kg", "electricity", "kg CO2e"), part("co2e_lca_kg", "life cycle", "kg CO2e")]))


def cmd_runs(a):
    df = select(load(a.site), a.where)
    df["f_rf_mhz"] = df.rf_freq_override_hz / 1e6
    df["effects"] = [" ".join(n for c, n in EFFECTS.items() if c in df and r[c] is True) for _, r in df.iterrows()]
    cols = [c for c in (a.cols or RUN_COLS) if c in df.columns]
    missing = sorted(set(a.cols or []) - set(df.columns))
    if missing:
        con.print(f"[yellow]unknown columns: {missing}[/yellow]")
    df = df.sort_values("created_at", ascending=False)
    shown = df if a.all else df.head(LIMIT)
    con.print(table(shown[cols]))
    con.print(f"{len(shown)} of {len(df)} runs" + ("" if a.all or len(df) <= LIMIT else " (newest first; --all for every run)"))


def cmd_scan(a):
    root = one_store(a.site)
    where, scan, by, levels = views.options(a.study, a.where, a.x, a.by)
    con.print(f"[dim]{root.name}: summaries built {age(built_at(root))} ago[/dim]")
    sel, data, m, _, th, by = views.analyse(root, where, scan, by, levels)
    done = m[m.turns_done > 0]
    cols = [c for c in (a.metric or views.METRICS) if c in done and done[c].notna().any()]
    con.print(f"{len(sel)} runs selected, {len(done)} with a summary; scan {scan}, groups by {', '.join(by) or '-'}")
    for _, g in views.groups(done, by):
        con.print(table(g.sort_values(scan)[[scan, *cols, "turns_done", "exp_id"]], views.group_label(g.iloc[0], by)))
    if len(th):
        con.print(table(th, "thresholds"))
    if len(th) and "replica" in by:
        con.print(table(views.threshold_stats(th, scan, [b for b in by if b != "replica"]), "thresholds over replicas"))
    for c in cols:
        con.print(f"[dim]{c}: {views.METRICS[c]}[/dim]")
    con.print(f"[dim]{footprint(sel)}; method: sites/footprint.yaml[/dim]")
    if "known_issues" in sel and sel.known_issues.fillna("").ne("").any():
        bad = sel[sel.known_issues.fillna("").ne("")]
        con.print(f"[bold yellow]Known issues (KNOWN_ISSUES.md) in {len(bad)} of {len(sel)} runs:[/bold yellow]")
        for text, n in bad.known_issues.value_counts().items():
            con.print(f"  {n} runs: {text}")


def find(df: pd.DataFrame, key: str) -> pd.Series:
    hit = df[df.exp_id == key]
    if hit.empty:
        hit = df[df.exp_id.str.contains(key, regex=False)]
    if len(hit) != 1:
        sys.exit(f"'{key}' matches {len(hit)} runs" + (f": {list(hit.exp_id[:5])}" if len(hit) else ""))
    return hit.iloc[0]


def cmd_compare(a):
    df = load(None)
    runs = [find(df, k) for k in a.runs]
    cfg = [json.loads(r.config_json) if isinstance(r.config_json, str) else {} for r in runs]
    keys = sorted(set().union(*cfg))
    differ = [k for k in keys if len({json.dumps(c.get(k), sort_keys=True) for c in cfg}) > 1]
    head = [r.exp_id for r in runs]
    prov = ["store", "site", "status", "turns", "n_turns", "runtime_s", "created_at", "code_version", "code_commit",
            "env_hash", "env_xtrack", "input_method", *INPUT_COLS, *RESOURCES]
    rows = [[f, *[r.get(f) for r in runs]] for f in prov if f in df]
    con.print(table(pd.DataFrame(rows, columns=["run", *head]), "provenance and health"))
    rows = [[k, *[c.get(k) for c in cfg]] for k in differ]
    con.print(table(pd.DataFrame(rows, columns=["parameter", *head]), f"parameters that differ ({len(keys) - len(differ)} identical)"))
    rows = []
    for k in ["Qs", *SCALARS]:
        v = [float(r[k]) if k in r and pd.notna(r[k]) else np.nan for r in runs]
        rel = [(x - v[0]) / abs(v[0]) if v[0] else np.nan for x in v[1:]]
        rows.append([k, *v, *rel])
    con.print(table(pd.DataFrame(rows, columns=["metric", *head, *[f"rel. diff {i + 2} vs 1" for i in range(len(runs) - 1)]]),
                    "per-run metrics"))


def site_env(env: Path) -> dict:
    out = subprocess.run(["bash", "-c", f"source '{env}'; for v in SSH SCHED CLONE IMAGE_DIR; do echo \"$v=${{!v}}\"; done"],
                         capture_output=True, text=True, check=True).stdout
    return dict(line.split("=", 1) for line in out.splitlines())


def probe(site: str, env: dict, branch: str, image: str) -> dict:
    queue = ("condor_q -af JobStatus 2>/dev/null | awk '{n[$1]++} END{print \"run=\" n[2]+0, \"pend=\" n[1]+0, \"held=\" n[5]+0}'"
             if env["SCHED"] == "condor" else
             "squeue -h -u $USER -o %T 2>/dev/null | awk '{n[$1]++} END{print \"run=\" n[\"RUNNING\"]+0, \"pend=\" n[\"PENDING\"]+0, \"held=0\"}'")
    script = f"""dir=$(git -C '{env["CLONE"]}' worktree list --porcelain 2>/dev/null | awk -v b='refs/heads/{branch}' '/^worktree /{{w=$2}} $0=="branch "b{{print w}}')
echo "code=$( [ -n "$dir" ] && git -C "$dir" describe --tags --always --dirty || echo none)"
echo "image=$( [ -f '{env["IMAGE_DIR"]}/{image}' ] && echo yes || echo no)"
{queue}"""
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", env["SSH"], "bash -l -s"],
                           input=script, capture_output=True, text=True, timeout=40)
    except subprocess.TimeoutExpired:
        return {"site": site, "reach": "timeout"}
    if r.returncode:
        return {"site": site, "reach": (r.stderr.strip().splitlines() or ["error"])[-1][:40]}
    kv = dict(tok.split("=", 1) for line in r.stdout.splitlines() for tok in line.split() if "=" in tok)
    return {"site": site, "reach": "ok", **kv}


def sites_table() -> tuple[pd.DataFrame, str, str]:
    """Live state of every site (ssh in parallel) and runs of the last 24 h from the pulled summaries: (table, branch, image)."""
    branch = subprocess.run(["git", "-C", str(REPO), "symbolic-ref", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    image = f"fccee_sim-{subprocess.run([str(REPO / 'tools' / 'env-hash')], capture_output=True, text=True).stdout.strip()}.sif"
    envs = {p.stem: site_env(p) for p in sorted((REPO / "sites").glob("*.env")) if not p.stem.endswith(".local")}
    with ThreadPoolExecutor(len(envs)) as ex:
        live = list(ex.map(lambda kv: probe(kv[0], kv[1], branch, image), envs.items()))
    st, now = stores(), pd.Timestamp.now(tz="UTC")
    rows = []
    for p in live:
        s = p["site"]
        row = {"site": s, "sched": envs[s]["SCHED"], "ssh": p["reach"], "code": p.get("code", ""),
               "image": p.get("image", ""), "running": p.get("run", ""), "pending": p.get("pend", ""), "held": p.get("held", "")}
        if s in st:
            df = pd.read_parquet(st[s] / "summaries" / "runs.parquet")
            day = now - timedelta(hours=24)
            row["done 24h"] = int(((df.status == "completed") & (df.completed_at > day)).sum())
            row["failed 24h"] = int(((df.status == "failed") & (df.modified_at > day)).sum())
            row["summaries"] = f"{age(built_at(st[s]))} old"
        else:
            row.update({"done 24h": "", "failed 24h": "", "summaries": "not pulled"})
        rows.append(row)
    return pd.DataFrame(rows), branch, image


def cmd_sites(a):
    df, branch, image = sites_table()
    con.print(table(df, f"sites · branch {branch} · image {image}"))
    con.print("[dim]running/pending/held: live from the scheduler; done/failed 24 h: from the pulled summaries[/dim]")


def cmd_app(a):
    import app   # Panel only loads for the app
    app.serve(a.port)


def cmd_view(a, rest):
    views.main(["--store", str(one_store(a.site)), *rest])


def main():
    ap = argparse.ArgumentParser(prog="xsh", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("runs", help="one row per run")
    p.add_argument("--where", action="append", help="pandas query; repeat for a union")
    p.add_argument("--site", nargs="*", help="pulled sites to read (default all)")
    p.add_argument("--cols", nargs="*", help="columns to show (default: a compact set)")
    p.add_argument("--all", action="store_true", help=f"every run (default the newest {LIMIT})")
    p = sub.add_parser("scan", help="metrics against the scan value, per group, and thresholds")
    p.add_argument("--study", help="studies/<name>.yaml; the other options override its values")
    p.add_argument("--where", action="append", help="pandas query; repeat for a union")
    p.add_argument("--x", help="scan parameter (default np_override)")
    p.add_argument("--by", nargs="*", help="one group per combination of these parameters")
    p.add_argument("--metric", nargs="*", help=f"metrics to show (default all available: {', '.join(views.METRICS)})")
    p.add_argument("--site", help="pulled site (needed when several are pulled)")
    p = sub.add_parser("compare", help="runs side by side")
    p.add_argument("runs", nargs="+", help="exp_id or a unique part of one")
    sub.add_parser("sites", help="live state of every site")
    p = sub.add_parser("view", help="HTML view on the laptop (views.py options after the site)")
    p.add_argument("--site", help="pulled site (needed when several are pulled)")
    p = sub.add_parser("app", help="workbench app in the browser (Panel)")
    p.add_argument("--port", type=int, default=0, help="local port (default: any free port)")
    a, rest = ap.parse_known_args()
    if a.cmd == "view":
        cmd_view(a, rest)
    elif rest:
        ap.error(f"unrecognized arguments: {' '.join(rest)}")
    else:
        {"runs": cmd_runs, "scan": cmd_scan, "compare": cmd_compare, "sites": cmd_sites, "app": cmd_app}[a.cmd](a)


if __name__ == "__main__":
    main()
    # pyarrow 26 on macOS can deadlock in its thread-pool destructor at exit (seen 2026-10-24): skip the destructors.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)
