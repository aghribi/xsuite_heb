"""
app.py: HEB results workbench (Panel), on the summaries pulled to results_views/<site>/.

    tools/xsh app [--port P]          # serves on localhost and opens the browser

Tabs:
  Explorer   selection (study, sites, scenario, status, effects, Q', free query), any x axis, curves by any
             parameters; provenance of the selection; thresholds; metric and series plots (views.py figures)
  2D scans   TMCI waterfall per group and plane; map of a metric over the x axis and a second parameter
  Runs       table of the selection; detail and overlay of up to four selected runs
  Sites      live state of every site (ssh, as `xsh sites`)
  Export     HTML view (views.py) and paper figures (vector PDF) with a provenance block
Metrics, thresholds and figures come from views.py and metrics.py: same numbers as `xsh scan` and the HTML views.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import panel as pn
from bokeh.models.widgets.tables import ScientificFormatter

import views
import xsh

pn.extension("plotly", "tabulator", sizing_mode="stretch_width")

EFFECTS = list(xsh.EFFECTS)   # boolean run options shown as switches
INPUTS = xsh.INPUTS   # version selectors: input_<role>_version
PROVENANCE = ["store", "code_version", "env_hash", "input_method", *(f"input_{r}_version" for r in INPUTS),
              *(f"input_{r}_sha256" for r in INPUTS)]
NOT_PARAMS = {"exp_id", "path", "pbs_path", "config_json", "created_at", "completed_at", "modified_at", "slurm_job_id",
              "summary_status", "size_bytes", "n_files", "provenance_file", "seed", "turns", "total_turns",
              "completed_turns", "runtime_s", "n_jobs", "code_commit", "code_branch", *views.METRICS, *xsh.RESOURCES}


def load_index() -> pd.DataFrame:
    st = xsh.stores()
    return pd.concat([pd.read_parquet(r / "summaries" / "runs.parquet").assign(store=s) for s, r in st.items()],
                     ignore_index=True)


def parameters(df: pd.DataFrame) -> list[str]:
    """Run parameters (config.json keys and index columns) that vary in df."""
    keys = set().union(*(json.loads(c) for c in df.config_json.dropna())) if "config_json" in df else set()
    versions = [f"input_{r}_version" for r in INPUTS]
    cols = [c for c in df.columns if c not in NOT_PARAMS and not c.startswith(("env_", "input_"))
            and (c in keys or c in ("np_override", "rf_freq_override_hz", "sigmaz_override_m", "store", "site"))
            or c in versions]
    return [c for c in cols if df[c].astype(str).nunique(dropna=False) > 1]


def issues_warning(sel: pd.DataFrame) -> str:
    """Warning line: runs of the selection with KNOWN_ISSUES.md entries (column known_issues), counted per entry."""
    if "known_issues" not in sel:
        return ""
    tags = sel.known_issues.dropna().loc[lambda v: v != ""].str.split("; ").explode().str.split(":").str[0]
    if not len(tags):
        return ""
    counts = ", ".join(f"issue {k}: {n} runs" for k, n in tags.value_counts().sort_index().items())
    return f"\n\n**⚠ Known issues** (KNOWN_ISSUES.md, column `known_issues` in Runs): {counts}"


def provenance(sel: pd.DataFrame) -> str:
    """Markdown chips: values of the provenance columns in the selection, and how many runs lack them."""
    out = []
    for c in PROVENANCE:
        if c not in sel:
            continue
        v = sel[c].dropna().astype(str).map(lambda s: s[:8] if len(s) >= 40 else s).value_counts()
        missing = int(sel[c].isna().sum())
        txt = ", ".join(f"{k} ({n})" for k, n in v.items()) or "-"
        out.append(f"**{c}** {txt}" + (f" · not recorded: {missing}" if missing else ""))
    seeded = int(sel["seed"].notna().sum()) if "seed" in sel else 0
    out.append(f"**seed** recorded for {seeded} of {len(sel)} runs")
    return "  \n".join(out)


def tabulator(df: pd.DataFrame, **kw) -> pn.widgets.Tabulator:
    """Read-only table, floats in scientific notation (4 significant digits), no index column."""
    fmt = {c: ScientificFormatter(precision=4, power_limit_high=4, power_limit_low=-3)
           for c in df.columns if df[c].dtype.kind == "f"}
    return pn.widgets.Tabulator(df, formatters=fmt, show_index=False, disabled=True, **kw)


def plotly(spec: dict, height: int = 360) -> pn.pane.Plotly:
    return pn.pane.Plotly({"data": spec["data"], "layout": {**spec["layout"], "height": height}},
                          config={"displaylogo": False}, height=height)


UNSET = "(unset)"   # runs before v21 have no scenario key


class Workbench:
    def __init__(self):
        self.index = load_index()
        idx = self.index
        studies = ["(none)"] + sorted(p.stem for p in views.STUDIES.glob("*.yaml"))
        self.w_study = pn.widgets.Select(name="Study", options=studies)
        self.w_sites = pn.widgets.MultiChoice(name="Sites", options=sorted(idx.store.unique()), value=sorted(idx.store.unique()))
        self.w_scen = pn.widgets.MultiChoice(name="Scenario (empty: all)", options=[*sorted(idx.scenario.dropna().unique()), UNSET])
        self.w_status = pn.widgets.MultiChoice(name="Status", options=sorted(idx.status.dropna().unique()), value=["completed"])
        self.w_eff = {e: pn.widgets.RadioButtonGroup(name=e, options=["any", "on", "off"], value="any", button_type="light")
                      for e in EFFECTS if e in idx}
        chroma = sorted(idx.chromaticity.dropna().unique()) if "chromaticity" in idx else []
        self.w_chroma = pn.widgets.MultiChoice(name="Q' (chromaticity flag)", options=[str(c) for c in chroma])
        self.w_inputs = {r: pn.widgets.MultiChoice(name=f"{r} version", options=sorted(idx[f"input_{r}_version"].dropna().unique()))
                         for r in INPUTS if f"input_{r}_version" in idx}
        self.w_query = pn.widgets.TextInput(name="Query (pandas, on summaries/runs.parquet)",
                                            placeholder="n_turns==15000 and rf_freq_override_hz==8e8")
        self.w_x = pn.widgets.Select(name="x axis", options=["np_override"], value="np_override")
        self.w_by = pn.widgets.MultiChoice(name="Curves by", options=[], value=[])
        self.w_apply = pn.widgets.Button(name="Update", button_type="primary")
        self.w_apply.on_click(lambda _: self.update())
        self.w_study.param.watch(lambda e: self.load_study(e.new), "value")

        self.msg = pn.pane.Markdown("")
        self.prov = pn.pane.Markdown("", styles={"font-size": "12px"})
        self.th = pn.Column()
        self.scan_grid = pn.GridBox(ncols=2)
        self.series = pn.Card(pn.GridBox(ncols=2), title="Series (decimated)", collapsed=True)
        self.series.param.watch(lambda e: self.draw_series(), "collapsed")
        self.drawn = {}   # figure -> state and options it was drawn for; series and turns are drawn when shown
        self.tabs = None
        self.falls = pn.GridBox(ncols=2)
        self.w_p2 = pn.widgets.Select(name="Second parameter", options=[])
        self.w_metric = pn.widgets.Select(name="Metric", options=list(views.METRICS))
        self.w_p2.param.watch(lambda e: self.draw_map(), "value")
        self.w_metric.param.watch(lambda e: self.draw_map(), "value")
        self.map = pn.Column()
        self.w_t_key = pn.widgets.Select(name="Series", options={v: k for k, v in views.TURN_SERIES.items()}, value="emit_nx")
        self.w_t_vary = pn.widgets.Select(name="Vary (colour, heatmap rows, panels)", options=["(none)"])
        self.w_t_mode = pn.widgets.RadioButtonGroup(name="Display", options=list(views.TURN_MODES), value="lines")
        self.w_t_cycle = pn.widgets.Select(name="Cycle panel", options=["none", *views.CYCLE_PANELS], value="energy + voltage")
        for w in (self.w_t_key, self.w_t_vary, self.w_t_mode, self.w_t_cycle):
            w.param.watch(lambda e: self.draw_turns(), "value")
        self.turns = pn.Column()
        self.runs = pn.widgets.Tabulator(pd.DataFrame(), selectable="checkbox", pagination="local", page_size=25, show_index=False,
                                         disabled=True, height=500)
        self.runs.param.watch(lambda e: self.detail(), "selection")
        self.run_detail = pn.Column()
        self.footprint = pn.pane.Markdown()
        self.w_sites_btn = pn.widgets.Button(name="Refresh sites (ssh, about 20 s)")
        self.w_sites_btn.on_click(lambda _: self.refresh_sites())
        self.sites = pn.Column(pn.pane.Markdown("Press refresh: one ssh per site."))
        self.w_name = pn.widgets.TextInput(name="Export name", placeholder="v22_tmci_scan_by_freq")
        self.w_html = pn.widgets.Button(name="Write HTML view")
        self.w_pdf = pn.widgets.Button(name="Write paper figures (PDF with provenance)")
        self.w_html.on_click(lambda _: self.export_html())
        self.w_pdf.on_click(lambda _: self.export_pdf())
        self.export_msg = pn.pane.Markdown("")
        self.state = None
        self.update()

    # --- selection ---------------------------------------------------------------------------------------------
    def where(self) -> list[str]:
        st = views.load_study(self.w_study.value) if self.w_study.value != "(none)" else {}
        parts = [f"store in {self.w_sites.value!r}"]
        if self.w_scen.value:
            named = [v for v in self.w_scen.value if v != UNSET]
            terms = [f"scenario in {named!r}"] if named else []
            if UNSET in self.w_scen.value:
                terms.append("scenario.isna()")
            parts.append("(" + " or ".join(terms) + ")")
        if self.w_status.value:
            parts.append(f"status in {self.w_status.value!r}")
        for e, w in self.w_eff.items():
            if w.value != "any":
                parts.append(f"{e} == {w.value == 'on'}")
        if self.w_chroma.value:
            parts.append(f"chromaticity in {[float(c) for c in self.w_chroma.value]!r}")
        for r, w in self.w_inputs.items():
            if w.value:
                parts.append(f"input_{r}_version in {w.value!r}")
        if self.w_query.value.strip():
            parts.append(f"({self.w_query.value.strip()})")
        base = " and ".join(parts)
        return [f"({q}) and {base}" for q in st["select"]] if st.get("select") else [base]

    def load_study(self, name: str):
        if name == "(none)":
            return
        st = views.load_study(name)
        self.w_scen.value, self.w_status.value, self.w_query.value = [], [], ""
        for w in self.w_inputs.values():
            w.value = []
        for w in self.w_eff.values():
            w.value = "any"
        self.w_x.value = st.get("scan", "np_override")
        self.w_by.value = list(st.get("by", []))
        self.update()

    def update(self):
        where = self.where()
        levels = views.load_study(self.w_study.value).get("thresholds", {}) if self.w_study.value != "(none)" else {}
        roots = [xsh.stores()[s] for s in self.w_sites.value]
        try:
            sel, data, m, falls, th, by = views.analyse(roots, where, self.w_x.value, list(self.w_by.value), levels)
        except Exception as e:   # a bad query or column: show it, keep the previous state
            self.msg.object = f"**Selection error:** `{e}`"
            return
        params = parameters(self.index.query(" or ".join(f"({q})" for q in where)) if len(sel) else self.index)
        self.w_x.options = sorted(set(params) | {self.w_x.value})
        self.w_by.options = sorted(set(params) | set(self.w_by.value))
        done = m[m.turns_done > 0]
        self.state = dict(sel=sel, data=data, m=m, done=done, falls=falls, th=th, by=by, levels=levels, where=where,
                          roots=roots)
        self.msg.object = (f"**{len(sel)} runs** selected, {len(done)} with a summary · x `{self.w_x.value}` · "
                           f"curves by `{', '.join(by) or '-'}` · selection `{' | '.join(where)}`" + issues_warning(sel))
        self.prov.object = provenance(sel)
        stats = (views.threshold_stats(th, self.w_x.value, [b for b in by if b != "replica"])
                 if "replica" in by and len(th) else None)
        self.th.objects = ([pn.pane.Markdown("**Thresholds over replicas**"), tabulator(stats)]
                           if stats is not None else []) + (
            [pn.pane.Markdown("**Thresholds**"), tabulator(th, height=260)] if len(th) else
            [pn.pane.Markdown("No thresholds: choose a study to set the levels.")])
        if len(done):
            sp, _ = views.scan_plots(done, self.w_x.value, by, levels, pdf=False)
            self.scan_grid.objects = [pn.Column(f"**{t}**", plotly(s)) for _, t, s, _ in sp]
            wp, _ = views.waterfall_plots(m, falls, self.w_x.value, pdf=False)
            self.falls.objects = [pn.Column(f"**{t}**", plotly(s, 420)) for _, t, s, _ in wp] or [
                pn.pane.Markdown("No waterfall: the runs of a group need head-tail moments.")]
        else:
            self.scan_grid.objects, self.series.objects, self.falls.objects = [], [], []
        self.w_p2.options = [p for p in params if p != self.w_x.value]
        self.draw_map()
        self.w_t_vary.options = ["(none)", *params]
        self.w_t_vary.value = self.w_x.value if self.w_x.value in params else "(none)"
        self.draw_series()
        self.draw_turns()
        cols = [c for c in ["store", "exp_id", "known_issues", "status", "turns_done", self.w_x.value, *by, "seed",
                            "code_version", *views.METRICS] if c in m]
        runs = m[list(dict.fromkeys(cols))].sort_values([*by, self.w_x.value]).reset_index(drop=True)
        self.runs.formatters = tabulator(runs).formatters
        self.runs.value = runs
        self.footprint.object = xsh.footprint(sel)
        self.run_detail.objects = []

    # --- 2D map ------------------------------------------------------------------------------------------------
    def draw_map(self):
        s = self.state
        p2, c, x = self.w_p2.value, self.w_metric.value, self.w_x.value
        if not s or not p2 or p2 not in s["done"] or c not in s["done"] or s["done"][c].isna().all():
            self.map.objects = [pn.pane.Markdown("Choose a second parameter that varies in the selection and a metric with values.")]
            return
        piv = s["done"].pivot_table(index=p2, columns=x, values=c, aggfunc="mean")
        cnt = s["done"].pivot_table(index=p2, columns=x, values=c, aggfunc="count")
        spec = {"data": [{"type": "heatmap", "x": [f"{v:.3g}" for v in piv.columns], "y": [str(v) for v in piv.index],
                          "z": [views.js(r) for r in piv.values], "colorscale": "Viridis",
                          "text": cnt.values.tolist(), "colorbar": {"title": {"text": views.METRICS[c]}},
                          "hovertemplate": f"{x} %{{x}}<br>{p2} %{{y}}<br>%{{z:.4g}} (mean of %{{text}} runs)<extra></extra>"}],
                "layout": {"xaxis": {"title": {"text": x}, "type": "category"}, "yaxis": {"title": {"text": p2}, "type": "category"},
                           "margin": {"t": 30}}}
        self.map.objects = [pn.pane.Markdown(f"**{views.METRICS[c]}** over {x} and {p2}, mean over runs per cell"), plotly(spec, 420)]

    def draw_series(self):
        s = self.state
        if self.series.collapsed or not s or self.drawn.get("series") == id(s):
            return
        self.drawn["series"] = id(s)
        rp, _ = views.series_plots(s["done"], s["data"], self.w_x.value, s["by"], pdf=False) if len(s["done"]) else ([], {})
        self.series.objects = [pn.GridBox(*[pn.Column(f"**{t}**", plotly(f, 300)) for _, t, f, _ in rp], ncols=2)]

    # --- turns -----------------------------------------------------------------------------------------------
    def draw_turns(self):
        s = self.state
        if not s:
            self.turns.objects = []
            return
        key = (id(s), self.w_t_key.value, self.w_t_vary.value, self.w_t_mode.value, self.w_t_cycle.value)
        if self.tabs is None or self.tabs.active != self.turns_tab or self.drawn.get("turns") == key:
            return
        self.drawn["turns"] = key
        vary = None if self.w_t_vary.value == "(none)" else self.w_t_vary.value
        spec, notes = views.turn_plot(s["sel"], s["data"], self.w_t_key.value, vary, self.w_t_mode.value,
                                      self.w_t_cycle.value)
        n = len(s["sel"]) if self.w_t_mode.value != "stack" else min(len(s["sel"]), views.MAX_STACK)
        height = 520 if self.w_t_mode.value != "stack" else 140 * n + 160
        self.turns.objects = ([pn.pane.Markdown(" · ".join(notes))] if notes else []) + ([plotly(spec, height)] if spec else [])

    # --- runs --------------------------------------------------------------------------------------------------
    def detail(self):
        s, rows = self.state, self.runs.selection[:4]
        if not s or not rows:
            self.run_detail.objects = []
            return
        ids = list(self.runs.value.exp_id.iloc[rows])
        sel = s["sel"].set_index("exp_id").loc[ids]
        fields = [c for c in ["store", "site", "status", "known_issues", "turns", "n_turns", "runtime_s", "created_at", "seed",
                              "code_version", "code_commit", "env_hash", "env_xtrack", "input_method", *xsh.INPUT_COLS,
                              *xsh.RESOURCES] if c in sel]
        card = sel[fields].T.astype(str)
        cfg = [json.loads(c) if isinstance(c, str) else {} for c in sel.config_json]
        keys = sorted(set().union(*cfg))
        differ = pd.DataFrame({e: [c.get(k) for k in keys] for e, c in zip(ids, cfg)}, index=keys).astype(str)
        differ = differ[differ.nunique(axis=1) > 1] if len(ids) > 1 else differ
        figs = []
        for key, label in views.SERIES.items():
            data = []
            for e in ids:
                d = s["data"].get(e)
                if d and key in d["series"]:
                    t, y = d["series"][key]
                    data.append({"type": "scatter", "mode": "lines", "name": e[-22:], "x": views.js(t),
                                 "y": views.js(y), "line": {"width": 1}})
            if data:
                figs.append(pn.Column(f"**{label}**", plotly({"data": data, "layout": {
                    "xaxis": views.axis("turn"), "yaxis": views.axis(label, key.startswith("mean")), "legend": views.LEGEND,
                    "margin": {"t": 40}}}, 300)))
        self.run_detail.objects = [
            pn.pane.Markdown("**Provenance and health**"), tabulator(card.rename_axis("field").reset_index()),
            pn.pane.Markdown("**Parameters that differ**" if len(ids) > 1 else "**Parameters**"),
            tabulator(differ.rename_axis("parameter").reset_index(), height=260), pn.GridBox(*figs, ncols=2)]

    # --- sites -------------------------------------------------------------------------------------------------
    def refresh_sites(self):
        self.sites.objects = [pn.pane.Markdown("Probing the sites...")]
        df, branch, image = xsh.sites_table()
        self.sites.objects = [pn.pane.Markdown(f"Branch `{branch}` · image `{image}` · "
                                               f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC"),
                              tabulator(df),
                              pn.pane.Markdown("running/pending/held: live from the scheduler; done/failed 24 h: "
                                               "from the pulled summaries")]

    # --- export ------------------------------------------------------------------------------------------------
    def export_html(self):
        s, name = self.state, self.w_name.value.strip()
        if len(s["roots"]) != 1:
            self.export_msg.object = "Select one site: an HTML view lives in one store."
            return
        try:
            views.safe_name(name)
        except ValueError as e:
            self.export_msg.object = str(e)
            return
        args = ["--store", str(s["roots"][0]), "--name", name, "--scan", self.w_x.value, "--by", *self.w_by.value]
        for q in s["where"]:
            args += ["--where", q]
        if self.w_study.value != "(none)":
            args += ["--study", self.w_study.value]
        views.main(args)
        self.export_msg.object = f"Written: `{s['roots'][0] / 'views' / name / 'index.html'}`"

    def export_pdf(self):
        s, name = self.state, self.w_name.value.strip()
        if not len(s["done"]):
            self.export_msg.object = "The selection has no summarised run."
            return
        try:
            out = xsh.STORE / "figures" / views.safe_name(name)
        except ValueError as e:
            self.export_msg.object = str(e)
            return
        out.mkdir(parents=True, exist_ok=True)
        block = provenance_block(s)
        _, pdfs = views.scan_plots(s["done"], self.w_x.value, s["by"], s["levels"])
        _, wpdfs = views.waterfall_plots(s["m"], s["falls"], self.w_x.value)
        for k, fig in {**pdfs, **wpdfs}.items():
            fig.subplots_adjust(bottom=0.32)
            fig.text(0.01, 0.01, block, fontsize=5, family="monospace", va="bottom")
            fig.savefig(out / f"{k}.pdf")
            plt.close(fig)
        (out / "provenance.txt").write_text(block + "\n")
        self.export_msg.object = f"Written: {len(pdfs) + len(wpdfs)} PDF in `{out}` (provenance in each figure and in provenance.txt)"

    # --- layout ------------------------------------------------------------------------------------------------
    def view(self):
        side = pn.Column(self.w_study, self.w_sites, self.w_scen, self.w_status,
                         pn.pane.Markdown("**Effects**"), *[pn.Row(pn.pane.Markdown(e, width=90), w) for e, w in self.w_eff.items()],
                         self.w_chroma, pn.pane.Markdown("**Inputs**"), *self.w_inputs.values(), self.w_query, self.w_x, self.w_by, self.w_apply)
        tabs = pn.Tabs(
            ("Explorer", pn.Column(self.msg, pn.Card(self.prov, title="Provenance of the selection"), self.th,
                                   self.scan_grid, self.series)),
            ("Turns", pn.Column(pn.Row(self.w_t_key, self.w_t_vary, self.w_t_cycle), pn.Row(self.w_t_mode),
                                self.turns)),
            ("2D scans", pn.Column(pn.pane.Markdown("### TMCI waterfalls"), self.falls,
                                   pn.pane.Markdown("### Parameter map"), pn.Row(self.w_p2, self.w_metric), self.map)),
            ("Runs", pn.Column(pn.pane.Markdown("Tick up to four runs for the detail and overlay."), self.footprint, self.runs, self.run_detail)),
            ("Sites", pn.Column(self.w_sites_btn, self.sites)),
            ("Export", pn.Column(self.w_name, pn.Row(self.w_html, self.w_pdf), self.export_msg)),
            dynamic=True)
        self.tabs, self.turns_tab = tabs, next(i for i, o in enumerate(tabs.objects) if self.turns in o.objects)
        tabs.param.watch(lambda e: self.draw_turns(), "active")
        built = ", ".join(f"{s} {xsh.age(xsh.built_at(r))}" for s, r in xsh.stores().items())
        return pn.template.FastListTemplate(title="HEB results workbench", sidebar=[side], main=[tabs],
                                            header=[pn.pane.Markdown(f"summaries age: {built}", styles={"color": "white"})])


def provenance_block(s: dict) -> str:
    sel = s["sel"]
    lines = [f"selection: {' | '.join(s['where'])}", f"runs: {len(sel)}; grouping: {', '.join(s['by']) or '-'}"]
    for c in PROVENANCE:
        if c in sel:
            v = sorted(sel[c].dropna().astype(str).map(lambda x: x[:12] if len(x) >= 40 else x).unique())
            lines.append(f"{c}: {', '.join(v) or '-'}" + (f" (not recorded: {int(sel[c].isna().sum())})" if sel[c].isna().any() else ""))
    lines.append(xsh.footprint(sel))
    lines.append(f"summaries: " + ", ".join(f"{r.name} built {xsh.built_at(r):%Y-%m-%d %H:%M} UTC" for r in s["roots"]))
    lines.append(f"figure written {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC by code/_analysis/app.py")
    return "\n".join(lines)


def serve(port: int = 0):
    """Local only: the app runs ssh (Sites) and writes files (Export) as the user."""
    import socket
    if not port:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
    pn.serve(lambda: Workbench().view(), address="127.0.0.1", port=port,
             websocket_origin=[f"localhost:{port}", f"127.0.0.1:{port}"], show=True, title="HEB results workbench")
