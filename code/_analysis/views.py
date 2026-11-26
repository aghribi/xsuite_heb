#!/usr/bin/env python3
"""
views.py: a self-contained HTML view of a set of runs, built from the run summaries (summarise.py).

    tools/site.sh cc view --study v22_tmci_scan                     # on the site
    tools/xsh view --study v22_tmci_scan                            # on the laptop, from the pulled summaries
    tools/site.sh cc view --name rf_tmci --where "scenario=='tmci' and n_turns==15000" --by rf_freq_override_hz

A study is a file studies/<name>.yaml (see studies/README.md): selection, scan variable, grouping and
thresholds. Command-line options override the study values. Selection: pandas queries on
summaries/runs.parquet (any column of the run index: scenario, np_override, rf_freq_override_hz, chromaticity, wake,
ibs, damper, jitter_l, code_version, env_hash, ...); several queries are combined (union). Scan variable
on the x axis; one curve per combination of the grouping columns.

Per run (definitions in metrics.py):
  reference     per group, its wake-off runs when the selection has wake-on runs too, else its lowest
                scan value (column reference)
  transverse    per plane: mode-0 shift from the betatron line of the reference [Q_s], mode 0 followed
                along the scan, merging with mode -1; centroid growth rate [1/turn], its significance and
                amplitude [m] (from the head-tail moments when the run has them, else bunch/mean_*),
                emittance end/start and excess over the reference; TMCI waterfall per group and plane
  longitudinal  sigma_delta and sigma_z over the last 20 % of turns, relative to the reference, and their
                excess in reference seed spreads (microwave and potential-well metric)
Thresholds: per group, the scan value where a metric first reaches its level. Verdict levels are
derived (V23_PLAN.md step 8): growth_sig 3, modes_merged 0.5, *_excess 3.
Several runs at the same group and scan value (seeds) are replicas 0, 1, ... (ordered by seed): each
replica is its own curve and threshold, and the thresholds are summarised as mean and std over replicas.

Store: the folder holding summaries/ (--store; default the site results root, the parent of $XSH_RESULTS).
Writes <store>/views/<name>/: runs.parquet (parameters + metrics), thresholds.parquet,
view.json, one vector PDF per figure (paper export), index.html (interactive plots: zoom, pan, hover;
plotly.js from cdnjs, so opening it needs network).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

import matplotlib  # noqa: E402

matplotlib.use("Agg")
matplotlib.rcParams["figure.max_open_warning"] = 0   # all figures are saved, then closed, at the end
import matplotlib.pyplot as plt  # noqa: E402

import cycle  # noqa: E402
import metrics as mt  # noqa: E402
from summarise import read_summary  # noqa: E402

STUDIES = Path(__file__).resolve().parent / "studies"
PLOTLY = "https://cdnjs.cloudflare.com/ajax/libs/plotly.js/4.1.2/plotly-cartesian.min.js"
LEGEND = {"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom", "font": {"size": 9}}   # above the plot
SERIES = {  # bunch/ dataset: axis label
    "sigma_e": "σδ", "sigma_z": "σz [m]", "emit_nx": "εnx [m]", "emit_ny": "εny [m]",
    "mean_x": "|⟨x⟩| [m]", "mean_y": "|⟨y⟩| [m]",
}
TURN_SERIES = {**SERIES, "mean_z": "|⟨z⟩| [m]", "sigma_x": "σx [m]", "sigma_y": "σy [m]",
               "emit_x": "εx geometric [m]", "emit_y": "εy geometric [m]",
               "emit_nx_stored": "εnx as stored (γ of injection) [m]", "emit_ny_stored": "εny as stored (γ of injection) [m]"}
TURN_MODES = ("lines", "heatmap", "stack")
MAX_STACK = 12   # panels of a stack
METRICS = {
    "dQx_Qs": "ΔQx mode 0 [Qs]",
    "dQy_Qs": "ΔQy mode 0 [Qs]",
    "growth_rate_x": "x centroid growth rate [1/turn]",
    "growth_rate_y": "y centroid growth rate [1/turn]",
    "growth_sig_x": "x growth rate / its standard error",
    "growth_sig_y": "y growth rate / its standard error",
    "modes_merged_x": "x modes 0 and -1 not resolved (1) or apart (0)",
    "modes_merged_y": "y modes 0 and -1 not resolved (1) or apart (0)",
    "amp_x": "x centroid 2σ, last 5000 turns [m]",
    "amp_y": "y centroid 2σ, last 5000 turns [m]",
    "emit_x_ratio": "εx end / start",
    "emit_y_ratio": "εy end / start",
    "emit_x_excess": "εx tail over reference, in reference seed spreads",
    "emit_y_excess": "εy tail over reference, in reference seed spreads",
    "sigma_e_ratio": "σδ / σδ(reference), last 20 %",
    "sigma_z_ratio": "σz / σz(reference), last 20 %",
    "sigma_e_excess": "σδ tail over reference, in reference seed spreads",
    "sigma_z_excess": "σz tail over reference, in reference seed spreads",
}
UNITS = {"growth_rate_x": "1/turn", "growth_rate_y": "1/turn", "dQx_Qs": "Q_s", "dQy_Qs": "Q_s",
         "amp_x": "m", "amp_y": "m", "np_override": "particles per bunch",
         "rf_freq_override_hz": "Hz", "sigmaz_override_m": "m", "runtime_s": "s"}


def safe_name(name: str) -> str:
    """A view or figure folder name: letters, digits, '_', '.', '-'; no leading dot (stays inside its store)."""
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}", name or ""):
        raise ValueError(f"invalid name {name!r}: letters, digits, '_', '.', '-', at most 64, no leading dot")
    return name


def load_study(name: str) -> dict:
    """Study file; a selection entry {study: other} takes the selection of another study."""
    s = yaml.safe_load((STUDIES / f"{name}.yaml").read_text())
    sel = []
    for q in s.get("select", []):
        sel += load_study(q["study"])["select"] if isinstance(q, dict) else [q]
    return {**s, "select": sel}


def groups(m: pd.DataFrame, by: list[str]):
    return list(m.groupby(by, dropna=False)) if by else [((), m)]


def group_label(row, by):
    return ", ".join(f"{b}={row[b]:g}" if isinstance(row[b], (int, float)) else f"{b}={row[b]}" for b in by) if by else "all"


def replicas(sel: pd.DataFrame, scan: str, by: list[str]) -> pd.DataFrame:
    """Number the runs sharing a group and a scan value: replica 0, 1, ... ordered by seed, then creation time."""
    order = sel.sort_values([c for c in ("seed", "created_at") if c in sel])
    return sel.assign(replica=order.groupby([*by, scan], dropna=False).cumcount().reindex(sel.index))


def threshold_stats(th: pd.DataFrame, scan: str, by: list[str]) -> pd.DataFrame:
    """Thresholds over replicas, per group and metric: replicas, crossings, mean, std, and max (the scan value
    from which every replica that crossed has crossed: the verdict needs crossed == replicas)."""
    col = f"{scan}_threshold"
    return (th.groupby([*by, "metric", "level"], dropna=False)[col]
            .agg(replicas="size", crossed="count", mean="mean", std="std", max="max").reset_index())


def references(sel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(scan runs, reference runs): the wake-off runs are the references when the selection also has wake-on
    runs (V23_PLAN.md step 8); otherwise no reference runs and each group uses its lowest scan value."""
    if "wake" not in sel:
        return sel, sel.iloc[:0]
    off = sel["wake"].astype(float) == 0
    return (sel[~off], sel[off]) if off.any() and (~off).any() else (sel, sel.iloc[:0])


def _excess(x: float, ref: list[float]) -> float:
    """(x / mean(ref) - 1) in units of the relative seed spread of ref; NaN with fewer than 2 references."""
    ref = np.asarray([r for r in ref if np.isfinite(r)], float)
    if len(ref) < 2 or ref.std(ddof=1) == 0:
        return np.nan
    return (x / ref.mean() - 1) / (ref.std(ddof=1) / ref.mean())


def metrics(runs: pd.DataFrame, data: dict, scan: str, by: list[str],
            refs: pd.DataFrame | None = None) -> tuple[pd.DataFrame, dict]:
    """Metric columns per run, and the TMCI waterfall per group and plane: {(group no, label, plane): (grid, Z, runs)}.

    Reference of a group: its wake-off runs (refs, all replicas) when there are any, else its lowest scan value
    (column `reference`). Verdict columns, read against the study levels: growth_sig (growth rate over its
    standard error), *_excess (ratio to the reference in units of the reference seed spread). modes_merged
    (mode 0 and mode -1 not resolved at 3 standard errors, metrics.follow_modes) is reported, not a verdict:
    it comes early, at a separation set by the line width (V23_PLAN.md step 8, B8a).
    """
    out = runs.copy()
    for c in METRICS:
        out[c] = np.nan
    out["reference"] = ""
    out["turns_done"] = [data[e]["turns"] if data[e] else 0 for e in out.exp_id]
    refs = refs if refs is not None else runs.iloc[:0]
    base = [b for b in by if b != "replica"]
    falls = {}
    for gi, (_, g) in enumerate(groups(out, by)):
        g = g[g.turns_done > 0].sort_values(scan)
        if g.empty:
            continue
        r = refs
        for b in base:
            r = r[r[b] == g[b].iloc[0]] if pd.notna(g[b].iloc[0]) else r[r[b].isna()]
        rd = [data[e] for e in r.sort_values([c for c in ("seed", "created_at") if c in r]).exp_id if data.get(e)]
        ref_runs = rd or [data[g.exp_id.iloc[0]]]
        out.loc[g.index, "reference"] = "wake off" if rd else "lowest scan value"
        ref = ref_runs[0]
        for pl in "xy":
            moments = all(f"c0_{pl}" in d and d["Qs"] > 0 for d in [ref, *(data[e] for e in g.exp_id)])
            src = "" if moments else "mean_"
            for i, e in zip(g.index, g.exp_id):
                s = data[e]
                out.loc[i, f"growth_rate_{pl}"] = s[f"growth_rate_{src}{pl}"]
                out.loc[i, f"growth_sig_{pl}"] = s[f"growth_rate_{src}{pl}"] / s[f"growth_rate_{src}err_{pl}"]
            if moments:
                line = mt.betatron_line(ref, pl)
                runs_g = [data[e] for e in g.exp_id]
                for i, s, (f0, _, merged) in zip(g.index, runs_g, mt.follow_modes(runs_g, pl, line, g[scan].values)):
                    out.loc[i, f"dQ{pl}_Qs"] = mt.mode0_shift(f0, line, s["Qs"])
                    out.loc[i, f"modes_merged_{pl}"] = float(merged)
                    out.loc[i, f"amp_{pl}"] = s[f"amp_{pl}"]
                grid, Z = mt.waterfall(runs_g, pl, line)
                falls[(gi, group_label(g.iloc[0], by), pl)] = (grid, Z, g)
        for i, e in zip(g.index, g.exp_id):
            s = data[e]
            for pl in "xy":
                out.loc[i, f"emit_{pl}_ratio"] = s[f"emit_{pl}_ratio"]
                out.loc[i, f"emit_{pl}_excess"] = _excess(s.get(f"emit_{pl}_tail", np.nan),
                                                          [d.get(f"emit_{pl}_tail", np.nan) for d in rd])
            for k in ("sigma_e", "sigma_z"):
                if k in s and k in ref:
                    out.loc[i, f"{k}_ratio"] = mt.tail_ratio(s[k], ref[k])
                    out.loc[i, f"{k}_excess"] = _excess(s[f"{k}_tail"], [d.get(f"{k}_tail", np.nan) for d in rd])
    return out, falls


def thresholds(m: pd.DataFrame, levels: dict, scan: str, by: list[str]) -> pd.DataFrame:
    rows = []
    for _, g in groups(m, by):
        for c, level in levels.items():
            g2 = g.dropna(subset=[c]).sort_values(scan)
            rows.append({**{b: g2[b].iloc[0] if len(g2) else g[b].iloc[0] for b in by}, "metric": c,
                         "level": level, f"{scan}_threshold": mt.crossing(g2[scan], g2[c], level) if len(g2) else None})
    return pd.DataFrame(rows)


def js(a):
    """Values rounded to 6 significant digits (page size), non-finite as None."""
    a = np.asarray(a, float)
    ok = np.isfinite(a) & (a != 0)
    with np.errstate(all="ignore"):
        e = 5 - np.floor(np.log10(np.abs(np.where(ok, a, 1))))
        # divide or multiply by an exact power of ten, so the result is the double nearest the 6-digit decimal
        r = np.where(e >= 0, np.round(a * 10.0 ** np.maximum(e, 0)) / 10.0 ** np.maximum(e, 0),
                     np.round(a / 10.0 ** np.maximum(-e, 0)) * 10.0 ** np.maximum(-e, 0))
    out = np.where(ok, r, a).astype(object)
    out[~np.isfinite(a)] = None
    return out.tolist()


def axis(title, log=False):
    return {"title": {"text": title}, "type": "log" if log else "linear", "showgrid": True, "zeroline": False,
            "exponentformat": "e"}


def scan_plots(m: pd.DataFrame, scan: str, by: list[str], levels: dict, pdf: bool = True):
    """One interactive figure per metric; with pdf, the same figure in matplotlib for the PDF."""
    plots, pdfs, logx = [], {}, bool((m[scan] > 0).all())
    for c in [c for c in METRICS if m[c].notna().any()]:
        curves = [(group_label(g.iloc[0], by), g) for _, g in groups(m, by)
                  for g in [g.dropna(subset=[c]).sort_values(scan)] if len(g)]
        data = [{"type": "scatter", "mode": "lines+markers", "name": label, "x": js(g[scan]), "y": js(g[c]),
                 "text": list(g.exp_id), "hovertemplate": "%{text}<br>%{x:.4g}, %{y:.4g}"} for label, g in curves]
        layout = {"xaxis": axis(f"{scan} [{UNITS.get(scan, '-')}]", logx), "yaxis": axis(METRICS[c]),
                  "margin": {"t": 60}, "legend": LEGEND}
        if c in levels:
            layout["shapes"] = [{"type": "line", "xref": "paper", "x0": 0, "x1": 1, "y0": levels[c], "y1": levels[c],
                                 "line": {"dash": "dash", "width": 1, "color": "black"}}]
        plots.append((f"scan_{c}", METRICS[c], {"data": data, "layout": layout}, f"scan_{c}"))
        if pdf:
            fig, ax = plt.subplots(figsize=(6, 4))
            for label, g in curves:
                ax.plot(g[scan], g[c], "o-", label=label)
            if c in levels:
                ax.axhline(levels[c], color="k", lw=0.8, ls="--")
            ax.set(xlabel=f"{scan} [{UNITS.get(scan, '-')}]", ylabel=METRICS[c], xscale="log" if logx else "linear")
            ax.grid(alpha=0.3)
            ax.legend(fontsize=8)
            fig.tight_layout()
            pdfs[f"scan_{c}"] = fig
    return plots, pdfs


def waterfall_plots(m: pd.DataFrame, falls: dict, scan: str, pdf: bool = True):
    """Per (group, plane): log10 |head-tail spectrum| on the calibrated axis vs scan value, mode-0 track on top."""
    plots, pdfs = [], {}
    for (j, label, pl), (grid, Z, g) in falls.items():
        cols = [f"{v:.3g}" for v in g[scan]]
        track = m.loc[g.index, f"dQ{pl}_Qs"]
        lo, hi = np.nanpercentile(Z, [40, 99.5])
        data = [{"type": "heatmap", "x": cols, "y": js(grid), "z": [js(row) for row in Z], "zmin": lo, "zmax": hi,
                 "colorscale": "Jet", "colorbar": {"title": {"text": "log10 |FFT|"}},
                 "hovertemplate": f"{scan} %{{x}}<br>ΔQ/Qs %{{y:.3f}}<br>%{{z:.2f}}<extra></extra>"},
                {"type": "scatter", "mode": "lines+markers", "x": cols, "y": js(track), "name": "mode 0",
                 "line": {"color": "white"}}]
        title = f"TMCI waterfall {pl} · {label}"
        plots.append((f"waterfall_{pl}_{j}", title, {"data": data, "layout": {
            "xaxis": {"title": {"text": scan}, "type": "category"}, "yaxis": axis(f"(f - f_β,{pl}) / Qs"),
            "margin": {"t": 30}, "showlegend": False}}, f"waterfall_{pl}_{j}"))
        if pdf:
            fig, ax = plt.subplots(figsize=(6, 4))
            im = ax.imshow(Z, origin="lower", aspect="auto", cmap="jet", vmin=lo, vmax=hi,
                           extent=[0, len(cols), grid[0], grid[-1]])
            ax.plot(np.arange(len(cols)) + 0.5, track, "w-o", ms=4)
            for k in (0, -1, -2):
                ax.axhline(k, color="w", lw=0.6, ls=":")
            ax.set(xticks=np.arange(len(cols)) + 0.5, xlabel=scan, ylabel=f"$(f - f_{{\\beta,{pl}}})/Q_s$", title=title)
            ax.set_xticklabels(cols, rotation=45, fontsize=8)
            fig.colorbar(im, ax=ax, label="log10 |FFT|")
            fig.tight_layout()
            pdfs[f"waterfall_{pl}_{j}"] = fig
    return plots, pdfs


def series_plots(m: pd.DataFrame, run_data: dict, scan: str, by: list[str], pdf: bool = True):
    """Per series (decimated in the summary), one interactive figure per group; with pdf, one matplotlib figure with all groups."""
    plots, pdfs = [], {}
    for key, label in SERIES.items():
        gs = groups(m, by)
        log = key.startswith("mean")
        if pdf:
            fig, axes = plt.subplots(1, len(gs), figsize=(5 * len(gs), 3.6), squeeze=False)
        for j, (_, g) in enumerate(gs):
            g = g.sort_values(scan)
            cmap = plt.get_cmap("viridis", max(len(g), 2))
            title = group_label(g.iloc[0], by)
            data = []
            for k, r in enumerate(g.itertuples()):
                if key not in run_data[r.exp_id]["series"]:
                    continue
                t, y = run_data[r.exp_id]["series"][key]
                data.append({"type": "scatter", "mode": "lines", "name": f"{getattr(r, scan):.3g}", "x": js(t), "y": js(y),
                             "line": {"width": 1, "color": matplotlib.colors.to_hex(cmap(k))},
                             "hovertemplate": f"{r.exp_id}<br>turn %{{x}}, %{{y:.4g}}"})
                if pdf:
                    axes.flat[j].plot(t, y, color=cmap(k), lw=1, label=f"{getattr(r, scan):.3g}")
            plots.append((f"{key}_{j}", f"{label} · {title}", {"data": data, "layout": {
                "xaxis": axis("turn"), "yaxis": axis(label, log), "margin": {"t": 30},
                "legend": {**LEGEND, "title": {"text": scan}}}}, key))
            if pdf:
                ax = axes.flat[j]
                ax.set(title=title, xlabel="turn", ylabel=label, yscale="log" if log else "linear")
                ax.grid(alpha=0.3)
                ax.legend(fontsize=7, title=scan, title_fontsize=7)
        if pdf:
            fig.tight_layout()
            pdfs[key] = fig
    return plots, pdfs


CYCLE_PANELS = {"energy + voltage": ("energy", "voltage"), "phi_s": ("phi_s",), "field": ("field",)}


def turn_plot(sel: pd.DataFrame, data: dict, key: str, vary: str | None, mode: str = "lines",
              cycle_panel: str | None = "energy + voltage") -> tuple[dict | None, list[str]]:
    """One series against turn for the runs of sel: lines coloured by `vary`, a heatmap (x turn, y vary, colour
    the series) or a stack of panels. Ramp runs add the time of the turns on a top axis, their cycle
    (CYCLE_PANELS: a second quantity on a right axis) in a bottom panel and its regions shaded on every panel.
    Returns (plotly spec, notes)."""
    notes = []
    rows = [r for _, r in sel.iterrows() if data.get(r.exp_id) and key in data[r.exp_id]["series"]]
    if not rows:
        return None, [f"no run of the selection has {key} in its summary"]
    if vary and vary in sel:
        rows.sort(key=lambda r: (str(type(r[vary])), r[vary]) if pd.notna(r[vary]) else ("~", 0))
    cycles = {r.exp_id: cycle.for_run(r) for r in rows}
    shas = {c["sha256"] for c in cycles.values() if c}
    cyc = next((c for c in cycles.values() if c), None)
    if len(shas) > 1:
        notes.append(f"{len(shas)} different cycle files in the selection: the panel shows the first")
    log = key.startswith("mean")
    label = TURN_SERIES.get(key, key)

    def xy(r):
        return data[r.exp_id]["series"][key]

    def name(r):
        if not vary:
            return r.exp_id[-28:]
        v = r[vary]
        return f"{v:.4g}" if isinstance(v, (float, np.floating)) else str(v)

    if mode == "stack" and len(rows) > MAX_STACK:
        notes.append(f"stack limited to {MAX_STACK} of {len(rows)} runs")
        rows = rows[:MAX_STACK]
    colors = [matplotlib.colors.to_hex(plt.get_cmap("viridis")(k / max(len(rows) - 1, 1))) for k in range(len(rows))]
    panels = []   # (traces, y title, log)
    if mode == "heatmap":
        grid = max((xy(r)[0] for r in rows), key=len)
        z = []
        for r in rows:
            x, y = xy(r)
            v = np.interp(grid, x, np.log10(np.where(y > 0, y, np.nan)) if log else y, left=np.nan, right=np.nan)
            z.append(js(v))
        names = [name(r) for r in rows]
        if len(set(names)) < len(names):   # replicas: same value of vary
            names = [f"{n} #{names[:k].count(n)}" for k, n in enumerate(names)]
        panels.append(([{"type": "heatmap", "x": js(grid), "y": names, "z": z, "colorscale": "Viridis",
                         "colorbar": {"title": {"text": f"log10 {label}" if log else label}},
                         "hovertemplate": f"{vary or 'run'} %{{y}}<br>%{{x}}<br>%{{z:.4g}}<extra></extra>"}],
                       vary or "run", False))
    elif mode == "stack":
        for r, c in zip(rows, colors):
            x, y = xy(r)
            panels.append(([{"type": "scatter", "mode": "lines", "x": js(x), "y": js(y), "name": name(r),
                             "line": {"width": 1, "color": c}, "hovertemplate": f"{r.exp_id}<br>%{{x}}, %{{y:.4g}}"}],
                           name(r), log))
    else:
        traces = []
        for r, c in zip(rows, colors):
            x, y = xy(r)
            traces.append({"type": "scatter", "mode": "lines", "x": js(x), "y": js(y), "name": name(r),
                           "line": {"width": 1, "color": c}, "hovertemplate": f"{r.exp_id}<br>%{{x}}, %{{y:.4g}}"})
        panels.append((traces, label, log))
    quantities = [q for q in CYCLE_PANELS.get(cycle_panel, ()) if cyc and cycle.QUANTITIES[q][0] in cyc]
    if cyc and cycle_panel in CYCLE_PANELS and len(quantities) < len(CYCLE_PANELS[cycle_panel]):
        notes.append(f"cycle file {cyc['sha256'][:8]} has no {', '.join(set(CYCLE_PANELS[cycle_panel]) - set(quantities))}")
    cycle_traces = []
    for q, color in zip(quantities, ("#555", "#c0392b")):
        k, clabel, scale = cycle.QUANTITIES[q]
        n = len(cyc[k])
        step = max(1, n // 4000)
        cycle_traces.append({"type": "scatter", "mode": "lines", "x": js(np.arange(n)[::step]),
                             "y": js(cyc[k][::step] * scale), "name": f"{clabel} (cycle {cyc['sha256'][:8]})",
                             "line": {"width": 1.5, "color": color}, "_label": clabel})
    if cycle_traces:
        panels.append((cycle_traces, cycle_traces[0]["_label"], False))
    elif cycle_panel in CYCLE_PANELS and not cyc:
        notes.append("no ramp run in the selection: no cycle panel")

    # stacked panels sharing one x axis; the cycle panel gets a quarter of the height of a data panel
    weights = [1.0] * len(panels)
    if cycle_traces:
        weights[-1] = 0.35 if len(panels) > 1 else 1.0
    gap, total = 0.03, sum(weights)
    # legend under the plot: the top edge carries the time axis and the region labels
    top, layout, data_out = 1.0, {"margin": {"t": 60, "b": 60},
                                  "legend": {"orientation": "h", "x": 0, "y": -0.12, "yanchor": "top",
                                             "title": {"text": vary or ""}},
                                  "showlegend": mode == "lines"}, []
    for i, (traces, ytitle, lg) in enumerate(panels, 1):
        h = (1 - gap * (len(panels) - 1)) * weights[i - 1] / total
        ax = "" if i == 1 else str(i)
        layout[f"yaxis{ax}"] = {**axis(ytitle, lg), "domain": [max(0.0, top - h), top]}
        for j, t in enumerate(traces):
            t = {k: v for k, v in t.items() if k != "_label"}
            right = traces is cycle_traces and j == 1   # second cycle quantity on a right axis of the same panel
            yname = f"y{len(panels) + 1}" if right else f"y{ax}"
            if right:
                layout[f"yaxis{len(panels) + 1}"] = {**axis(traces[1]["_label"]), "overlaying": f"y{ax}", "side": "right",
                                                     "title": {"text": traces[1]["_label"], "font": {"color": "#c0392b"}}}
            data_out.append({**t, "xaxis": "x", "yaxis": yname})
            if t["type"] == "heatmap":
                t_cb = data_out[-1]["colorbar"]
                t_cb.update({"len": h, "y": top - h / 2, "yanchor": "middle"})
        top -= h + gap
    layout["xaxis"] = {**axis("turn"), "anchor": f"y{len(panels) if len(panels) > 1 else ''}"}
    if cyc:
        # time of the turns on a top axis, from the cycle file (turn n at time_ramp_s[n])
        t_s = cyc["time_ramp_s"]
        ticks = [v for v in matplotlib.ticker.MaxNLocator(8).tick_values(0, t_s[-1]) if 0 <= v <= t_s[-1]]
        layout["xaxis2"] = {"overlaying": "x", "matches": "x", "side": "top", "anchor": "y", "title": {"text": "time [s]"},
                            "tickmode": "array", "tickvals": js(np.interp(ticks, t_s, np.arange(len(t_s)))),
                            "ticktext": [f"{v:.4g}" for v in ticks], "showgrid": False}
        data_out.append({"type": "scatter", "x": [0, len(t_s) - 1], "y": [None, None], "xaxis": "x2", "yaxis": "y",
                         "showlegend": False, "hoverinfo": "skip"})
        shade = ["rgba(0,0,0,0)", "rgba(31,95,139,0.07)"]
        bounds = cycle.regions(cyc)
        tx = float
        layout["shapes"] = [{"type": "rect", "xref": "x", "yref": "paper", "x0": tx(a), "x1": tx(b), "y0": 0, "y1": 1,
                             "fillcolor": shade[k % 2], "line": {"width": 0}, "layer": "below"}
                            for k, (_, a, b) in enumerate(bounds)]
        layout["annotations"] = [{"x": (tx(a) + tx(b)) / 2, "y": 1.0, "xref": "x", "yref": "paper", "yanchor": "top",
                                  "text": nm, "showarrow": False, "font": {"size": 10, "color": "#555"}}
                                 for nm, a, b in bounds]
    if key.startswith("emit_n") and any(data[r.exp_id].get("emit_n_method", "").startswith("stored, not corrected") for r in rows):
        notes.append("some ramp runs have no cycle: their εn is as stored (γ of injection)")
    return {"data": data_out, "layout": layout}, notes


def analyse(roots: Path | list[Path], where: list[str], scan: str, by: list[str], levels: dict):
    """Selection, summaries, metrics and thresholds of a view, over one or several stores.

    Returns (sel, data, metrics table, waterfalls, thresholds, grouping); the grouping gains "replica"
    when several runs share a group and a scan value.
    """
    roots = [roots] if isinstance(roots, Path) else roots
    index = pd.concat([pd.read_parquet(r / "summaries" / "runs.parquet").assign(store=r.name) for r in roots],
                      ignore_index=True)
    sel = pd.concat([index.query(q) for q in where]).drop_duplicates("exp_id")
    sel, refs = references(sel)
    if sel.duplicated([*by, scan]).any():
        sel, by = replicas(sel, scan, by), [*by, "replica"]
    store = dict(zip(index.exp_id, index.store))
    files = {e: next(r for r in roots if r.name == store[e]) / "summaries" / "runs" / f"{e}.h5"
             for e in [*sel.exp_id, *refs.exp_id]}
    data = {e: read_summary(p) if p.exists() else None for e, p in files.items()}
    m, falls = metrics(sel, data, scan, by, refs)
    th = thresholds(m[m.turns_done > 0], levels, scan, by)
    return sel, data, m, falls, th, by


def options(study: str | None, where, scan, by) -> tuple[list[str], str, list[str], dict]:
    """(where, scan, by, thresholds) of a study, overridden by the values given."""
    st = load_study(study) if study else {}
    return (where or st.get("select") or ["source=='experiments'"], scan or st.get("scan", "np_override"),
            by if by is not None else st.get("by", []), st.get("thresholds", {}))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--study", help="studies/<name>.yaml; the other options override its values")
    ap.add_argument("--name", help="view name (output folder); default the study name")
    ap.add_argument("--where", action="append", help="pandas query on the run index; repeat for a union")
    ap.add_argument("--scan", help="x-axis parameter (default np_override)")
    ap.add_argument("--by", nargs="*", help="one curve per combination of these parameters")
    ap.add_argument("--store", help="folder holding summaries/ (default: the parent of $XSH_RESULTS on a site)")
    a = ap.parse_args(argv)
    name = a.name or (load_study(a.study).get("name") if a.study else None)
    if not name:
        ap.error("give --study or --name")
    try:
        safe_name(name)
    except ValueError as e:
        ap.error(str(e))
    where, scan, by, levels = options(a.study, a.where, a.scan, a.by)

    if not a.store and "XSH_RESULTS" not in os.environ:
        ap.error("give --store (the folder holding summaries/) or run on a site")
    root = Path(a.store) if a.store else Path(os.environ["XSH_RESULTS"]).parent
    runs_file = root / "summaries" / "runs.parquet"
    sel, data, m, falls, th, by = analyse(root, where, scan, by, levels)
    done = m[m.turns_done > 0]
    print(f"{len(sel)} runs selected, {sum(d is not None for d in data.values())} with a summary")

    out = root / "views" / name
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.pdf"):  # the figure set changes with the metrics: no PDF left from a previous build
        old.unlink()
    keep = ["exp_id", "status", scan, *by, "code_version", "env_hash", "site", "turns_done", "n_turns",
            "runtime_s", *METRICS, "path"]
    table = m[[c for c in dict.fromkeys(keep) if c in m.columns]].sort_values([*by, scan])
    meta = {"view": name, "study": a.study, "where": json.dumps(where), "scan": scan, "by": json.dumps(by),
            "thresholds": json.dumps(levels), "built_at": datetime.now(timezone.utc).isoformat(),
            "units": json.dumps(UNITS)}
    table.to_parquet(out / "runs.parquet")
    th.to_parquet(out / "thresholds.parquet")
    stats = threshold_stats(th, scan, [b for b in by if b != "replica"]) if "replica" in by and len(th) else None
    if stats is not None:
        stats.to_parquet(out / "threshold_stats.parquet")
    pd.Series(meta).to_json(out / "view.json")

    sp, spdf = scan_plots(done, scan, by, levels)
    wp, wpdf = waterfall_plots(m, falls, scan)
    rp, rpdf = series_plots(done, data, scan, by)
    for k, fig in {**spdf, **wpdf, **rpdf}.items():
        fig.savefig(out / f"{k}.pdf")
        plt.close(fig)
    blocks = [f'<figure><figcaption>{html.escape(title)} <a href="{pdf}.pdf">PDF</a></figcaption>'
              f'<div id="{k}" class="plot"></div></figure>' for k, title, _, pdf in sp + wp + rp]
    specs = {k: spec for k, _, spec, _ in sp + wp + rp}

    def rows_html(df):
        head = "".join(f"<th>{html.escape(c)}</th>" for c in df.columns)
        cell = lambda v: f"{v:.6g}" if isinstance(v, float) else str(v)
        rows = "".join("<tr>" + "".join(f"<td>{html.escape(cell(v))}</td>" for v in r) + "</tr>"
                       for r in df.itertuples(index=False))
        return f"<table><tr>{head}</tr>{rows}</table>"

    health = sel.groupby(["status"], dropna=False).size().to_dict()
    (out / "index.html").write_text(f"""<!doctype html><meta charset="utf-8"><title>{html.escape(name)}</title>
<script src="{PLOTLY}"></script>
<style>body{{font:14px system-ui;margin:16px;max-width:1500px}}table{{border-collapse:collapse;font-size:12px}}
td,th{{border:1px solid #ccc;padding:2px 6px;text-align:right}}th{{background:#eee}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(460px,1fr));gap:12px}}
figure{{margin:0;border:1px solid #ddd;padding:6px}}figcaption{{font-weight:600;font-size:13px}}.plot{{height:380px}}</style>
<h1>{html.escape(name)}</h1>
<p>Selection <code>{html.escape(' | '.join(where))}</code>, scan <code>{scan}</code>, curves by <code>{html.escape(', '.join(by) or '-')}</code>.
Built {meta['built_at'][:19]} UTC from {runs_file}. Runs by status: {html.escape(json.dumps(health))}.
Drag to zoom, double-click to reset, click a legend entry to hide a curve. PDF: vector figure for papers.</p>
<h2>thresholds</h2>{rows_html(stats) + '<p>per replica:</p>' if stats is not None else ''}{rows_html(th) if len(th) else '<p>none set in the study</p>'}
<h2>figures</h2><div class="grid">{''.join(blocks)}</div>
<h2>runs</h2>{rows_html(table.drop(columns=["path"]))}
<script>const FIGS = {json.dumps(specs)};
for (const [id, f] of Object.entries(FIGS)) Plotly.newPlot(id, f.data, f.layout, {{responsive: true, displaylogo: false, modeBarButtonsToRemove: ["sendChartToCloud", "select2d", "lasso2d"]}});</script>""")
    print(f"wrote {out}/index.html")
    print(th.to_string(index=False) if len(th) else "no thresholds")
    if stats is not None:
        print(stats.to_string(index=False))


if __name__ == "__main__":
    main()
