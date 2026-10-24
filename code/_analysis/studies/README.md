# Studies

One file per study, `<name>.yaml`, read by `views.py --study <name>` and by `v22_rf_campaign.py` (thresholds).

```yaml
name: v22_tmci_scan                  # view folder: <results root>/../views/<name>/
select:                              # union of the entries
  - "scenario=='tmci' and n_turns==15000 and status=='completed'"   # pandas query on run_index.parquet
  - study: other_study               # the selection of another study
scan: np_override                    # x axis: any run index column
by: [rf_freq_override_hz]            # one curve per combination
thresholds:                          # analysis only, tracking never stops on them
  growth_rate: 2.0e-4                # metric column: level; N_th = first upward crossing per group
```

Metric columns: `growth_rate`, `dQx_Qs`, `dQy_Qs`, `emit_x_ratio`, `emit_y_ratio`, `sigma_e_ratio`, `sigma_z_ratio` (definitions in `views.py`).

A parametric study over several separate studies: a new file whose `select` lists them with `study:`, and the parameter that tells them apart as `scan` or in `by`.
