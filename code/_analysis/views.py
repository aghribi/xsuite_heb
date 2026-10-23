#!/usr/bin/env python3
"""
views.py: a self-contained HTML view of a set of runs, built on the site from the run index and the HDF5 files.

    tools/site.sh cc view --name rf_tmci --where "scenario=='tmci' and n_turns==15000" --by rf_freq_override_hz

Selection: a pandas query on run_index.parquet (any indexed column: scenario, np_override, rf_freq_override_hz,
chromaticity, wake, ibs, damper, jitter_l, code_version, env_hash, ...). Scan variable (--scan, default
np_override) on the x axis; one curve per combination of the --by columns.

Per run, from the HDF5 bunch/ series:
  transverse    centroid growth rate [1/turn] (v22_rf_campaign.growth_rate), coherent tune shift of the
                centroid relative to the lowest-scan run of the group [Q_s], emittance ratio end/start
  longitudinal  sigma_delta and sigma_z over the last 20 % of turns, relative to the lowest-scan run of
                the group (microwave and potential-well metric of v22_rf_campaign)
Writes <results root>/../views/<name>/: runs.parquet (parameters + metrics), PNG figures, index.html.
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

os.environ.setdefault("HDF5_USE_FILE_LOCKING", "FALSE")
import h5py  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from v22_rf_campaign import centroid_tune, growth_rate  # noqa: E402

SERIES = {"sigma_e": "bunch/sigma_e", "sigma_z": "bunch/sigma_z", "emit_nx": "bunch/emit_nx",
          "emit_ny": "bunch/emit_ny", "mean_x": "bunch/mean_x", "mean_y": "bunch/mean_y"}
METRICS = {  # column: (axis label, log y)
    "growth_rate": ("centroid growth rate [1/turn]", False),
    "dQx_Qs": (r"$\Delta Q_x$ centroid [$Q_s$]", False),
    "dQy_Qs": (r"$\Delta Q_y$ centroid [$Q_s$]", False),
    "emit_x_ratio": (r"$\epsilon_x$ end / start", False),
    "emit_y_ratio": (r"$\epsilon_y$ end / start", False),
    "sigma_e_ratio": (r"$\sigma_\delta$ / $\sigma_\delta$(lowest scan value), last 20 %", False),
    "sigma_z_ratio": (r"$\sigma_z$ / $\sigma_z$(lowest scan value), last 20 %", False),
}
UNITS = {"growth_rate": "1/turn", "dQx_Qs": "Q_s", "dQy_Qs": "Q_s", "np_override": "particles per bunch",
         "rf_freq_override_hz": "Hz", "sigmaz_override_m": "m", "runtime_s": "s"}


def load_series(run_path: str) -> tuple[dict, float | None]:
    data = Path(run_path) / "data"
    h5 = next((p for p in (data / "output_combined.h5", data / "output_live.h5") if p.exists()), None)
    if h5 is None:
        return {}, None
    with h5py.File(h5, "r") as f:
        s = {k: np.asarray(f[v][()], float) for k, v in SERIES.items() if v in f}
        qs = float(f["moments/Q_s"][()]) if "moments/Q_s" in f else None
    n = int(np.count_nonzero(np.isfinite(s["sigma_z"]) & (s["sigma_z"] > 0))) if "sigma_z" in s else 0
    return {k: v[:n] for k, v in s.items()}, qs


def tail_mean(x):
    return float(np.mean(x[int(0.8 * len(x)):])) if len(x) else np.nan


def metrics(runs: pd.DataFrame, series: dict, qs: dict, scan: str, by: list[str]) -> pd.DataFrame:
    out = runs.copy()
    for c in METRICS:
        out[c] = np.nan
    out["turns_done"] = [len(series[e].get("sigma_z", [])) for e in out.exp_id]
    for _, g in out.groupby(by, dropna=False) if by else [((), out)]:
        g = g[g.turns_done > 0].sort_values(scan)
        if g.empty:
            continue
        ref = series[g.exp_id.iloc[0]]
        q0x, q0y = centroid_tune(ref["mean_x"]), centroid_tune(ref["mean_y"])
        for i, r in g.iterrows():
            s = series[r.exp_id]
            n = min(len(s["sigma_z"]), len(ref["sigma_z"]))
            out.loc[i, "growth_rate"] = growth_rate(s["mean_x"], s["mean_y"])
            if qs.get(r.exp_id):
                out.loc[i, "dQx_Qs"] = (centroid_tune(s["mean_x"]) - q0x) / qs[r.exp_id]
                out.loc[i, "dQy_Qs"] = (centroid_tune(s["mean_y"]) - q0y) / qs[r.exp_id]
            for k, col in (("emit_nx", "emit_x_ratio"), ("emit_ny", "emit_y_ratio")):
                if k in s and len(s[k]):
                    out.loc[i, col] = tail_mean(s[k]) / s[k][0]
            if n:
                out.loc[i, "sigma_e_ratio"] = tail_mean(s["sigma_e"][:n] / ref["sigma_e"][:n])
                out.loc[i, "sigma_z_ratio"] = tail_mean(s["sigma_z"][:n] / ref["sigma_z"][:n])
    return out


def png(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def group_label(row, by):
    return ", ".join(f"{b}={row[b]}" for b in by) if by else "all"


def scan_figure(m: pd.DataFrame, scan: str, by: list[str]):
    cols = [c for c in METRICS if m[c].notna().any()]
    fig, axes = plt.subplots(int(np.ceil(len(cols) / 3)) or 1, 3, figsize=(15, 3.8 * int(np.ceil(len(cols) / 3) or 1)), squeeze=False)
    for ax, c in zip(axes.flat, cols):
        for key, g in (m.groupby(by, dropna=False) if by else [((), m)]):
            g = g.dropna(subset=[c]).sort_values(scan)
            if len(g):
                ax.plot(g[scan], g[c], "o-", label=group_label(g.iloc[0], by))
        ax.set(xlabel=f"{scan} [{UNITS.get(scan, '-')}]", ylabel=METRICS[c][0])
        if (m[scan] > 0).all():
            ax.set_xscale("log")
        ax.grid(alpha=0.3)
    for ax in list(axes.flat)[len(cols):]:
        ax.axis("off")
    axes.flat[0].legend(fontsize=8)
    fig.tight_layout()
    return fig


def series_figure(m: pd.DataFrame, series: dict, key: str, label: str, scan: str, by: list[str]):
    groups = list(m.groupby(by, dropna=False)) if by else [((), m)]
    fig, axes = plt.subplots(1, len(groups), figsize=(5 * len(groups), 3.6), squeeze=False)
    for ax, (_, g) in zip(axes.flat, groups):
        g = g.sort_values(scan)
        cmap = plt.get_cmap("viridis", max(len(g), 2))
        for j, r in enumerate(g.itertuples()):
            y = series[r.exp_id].get(key)
            if y is not None and len(y):
                ax.plot(np.abs(y) if key.startswith("mean") else y, color=cmap(j), lw=1, label=f"{getattr(r, scan):.3g}")
        ax.set(title=group_label(g.iloc[0], by), xlabel="turn", ylabel=label)
        if key.startswith("mean"):
            ax.set_yscale("log")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7, title=scan, title_fontsize=7)
    fig.tight_layout()
    return fig


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True, help="view name (output folder)")
    ap.add_argument("--where", default="source=='experiments'", help="pandas query on the run index")
    ap.add_argument("--scan", default="np_override", help="x-axis parameter")
    ap.add_argument("--by", nargs="*", default=[], help="one curve per combination of these parameters")
    a = ap.parse_args()

    root = Path(os.environ["XSH_RESULTS"]).parent
    index = pd.read_parquet(root / "run_index.parquet")
    sel = index.query(a.where)
    managed = sel[sel.source == "experiments"].copy()
    print(f"{len(sel)} runs selected, {len(managed)} managed")
    series, qs = {}, {}
    for r in managed.itertuples():
        series[r.exp_id], qs[r.exp_id] = load_series(r.path) if r.path and isinstance(r.path, str) else ({}, None)
    m = metrics(managed, series, qs, a.scan, a.by)

    out = root / "views" / a.name
    out.mkdir(parents=True, exist_ok=True)
    keep = ["exp_id", "status", a.scan, *a.by, "code_version", "env_hash", "site", "turns_done", "n_turns",
            "runtime_s", *METRICS, "path"]
    table = m[[c for c in dict.fromkeys(keep) if c in m.columns]].sort_values([*a.by, a.scan])
    meta = {"view": a.name, "where": a.where, "scan": a.scan, "by": json.dumps(a.by),
            "built_at": datetime.now(timezone.utc).isoformat(), "units": json.dumps(UNITS)}
    table.to_parquet(out / "runs.parquet")
    pd.Series(meta).to_json(out / "view.json")

    figs = {"scan": scan_figure(m[m.turns_done > 0], a.scan, a.by)}
    for key, label in (("sigma_e", r"$\sigma_\delta$"), ("sigma_z", r"$\sigma_z$ [m]"), ("emit_nx", r"$\epsilon_{nx}$ [m]"),
                       ("emit_ny", r"$\epsilon_{ny}$ [m]"), ("mean_x", r"$|\langle x \rangle|$ [m]"), ("mean_y", r"$|\langle y \rangle|$ [m]")):
        figs[key] = series_figure(m[m.turns_done > 0], series, key, label, a.scan, a.by)
    imgs = {}
    for k, fig in figs.items():
        fig.savefig(out / f"{k}.pdf")
        imgs[k] = png(fig)

    health = sel.groupby(["status"], dropna=False).size().to_dict()
    rows = "".join("<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in r) + "</tr>"
                   for r in table.drop(columns=["path"]).round(6).itertuples(index=False))
    head = "".join(f"<th>{html.escape(c)}</th>" for c in table.columns if c != "path")
    sections = "".join(f'<h2>{k}</h2><img src="data:image/png;base64,{v}">' for k, v in imgs.items())
    (out / "index.html").write_text(f"""<!doctype html><meta charset="utf-8"><title>{html.escape(a.name)}</title>
<style>body{{font:14px system-ui;margin:16px;max-width:1500px}}img{{max-width:100%}}table{{border-collapse:collapse;font-size:12px}}
td,th{{border:1px solid #ccc;padding:2px 6px;text-align:right}}th{{background:#eee}}</style>
<h1>{html.escape(a.name)}</h1>
<p>Selection <code>{html.escape(a.where)}</code>, scan <code>{a.scan}</code>, curves by <code>{html.escape(', '.join(a.by) or '-')}</code>.
Built {meta['built_at'][:19]} UTC from {root / 'run_index.parquet'}. Runs by status: {html.escape(json.dumps(health))}.</p>
{sections}<h2>runs</h2><table><tr>{head}</tr>{rows}</table>""")
    print(f"wrote {out}/index.html")
    print(table.drop(columns=["path"]).to_string(index=False, max_colwidth=40))


if __name__ == "__main__":
    main()
