# Studies

One file per study, `<name>.yaml`, read by `views.py --study <name>`.

```yaml
name: v22_tmci_scan                  # view folder: <store>/views/<name>/ (store: parent of $XSH_RESULTS on a site, results_views/<site>/ on the laptop)
select:                              # union of the entries
  - "scenario=='tmci' and n_turns==15000 and status=='completed'"   # pandas query on summaries/runs.parquet (run index columns)
  - study: other_study               # the selection of another study
scan: np_override                    # x axis: any run index column
by: [rf_freq_override_hz]            # one curve per combination
thresholds:                          # analysis only, tracking never stops on them
  growth_rate_y: 2.0e-4              # metric column: level; N_th = first scan value where the metric reaches it, per group
```

Runs at the same group and scan value (several seeds) become replicas 0, 1, ... (ordered by seed): each replica has its curve and threshold, and `threshold_stats` gives mean and std over replicas. `seed == seed` selects seeded runs (v22.17+), `seed != seed` the unseeded ones.

Metric columns: `dQx_Qs`, `dQy_Qs`, `growth_rate_x`, `growth_rate_y`, `amp_x`, `amp_y`, `emit_x_ratio`, `emit_y_ratio`, `sigma_e_ratio`, `sigma_z_ratio` (definitions in `metrics.py`).

A parametric study over several separate studies: a new file whose `select` lists them with `study:`, and the parameter that tells them apart as `scan` or in `by`.
