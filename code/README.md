# V21 — Updated inputs + multi-scenario studies

## Physics focus

V21 unifies three study types under a single codebase, all using updated machine inputs (lattice v26.1, full wake potential, refreshed parameter table):

| Scenario | Key physics | Origin | New in v21 |
|----------|-------------|--------|------------|
| `ramp`   | Energy increase 20 → 45.6 GeV, RF ramp, SR, IBS | lattice | New inputs |
| `tmci`   | TMCI threshold vs. Np, transverse moments | map | New inputs |
| `interplay` | IBS + wake + SR + space charge, fixed energy | lattice | **Space charge (new)** |

## Key changes from V20

| Item | V20 | V21 |
|------|-----|-----|
| Lattice | v24.1 FODO | **v26.1 inner-side** |
| Wake file | `heb_wake_round_cu_30.0mm.csv` (partial) | **`heb_wake_total.csv`** (all components) |
| Parameter table | Local snapshot | **Fetched from upstream** (versioned) |
| Space charge | Not implemented | **Frozen BiGaussian** (lattice origin) |
| Scenarios | TMCI only | **ramp / tmci / interplay** |
| Simulation class | `utilities61.py` | `utilities62.py` |
| Input provenance | None | `_inputs/provenance.json` (URL + commit hash + SHA256) |

## Folder structure

```
code/
├── _classes/
│   ├── utilities62.py          main simulation class
│   └── experiment_manager.py   experiment lifecycle
├── _inputs/
│   ├── Booster_parameter_table.xlsx   (fetched from fcc-ee-heb)
│   ├── heb_ring_z_v26.1_fodo.json    (fetched from fcc-ee-heb, V26.1_inner_side)
│   ├── heb_wake_total.csv            (fetched from fcc_ee_booster_pywit_model)
│   ├── upstream.yaml                 upstream source manifest
│   └── provenance.json               auto-written by fetch_inputs.py on each update
├── _analysis/
│   ├── analysis_tmci.ipynb           TMCI FFT waterfall (from v20)
│   ├── analysis_ramp.ipynb           energy ramp + emittance evolution
│   └── analysis_interplay.ipynb      IBS/SC/SR interplay
├── _experiments/               exp_id_{SLURM_JOB_ID} tracking files
├── fetch_inputs.py             download & version-lock upstream inputs
├── run_simulation.py           CLI entry point (--scenario ramp|tmci|interplay)
├── submit_single.sh            SLURM production job
├── submit_test.sh              SLURM 20-min test job
├── test_v21.py                 test suite
└── README.md                   this file
```

## Input provenance

Inputs are tracked in `_inputs/upstream.yaml` and version-locked by upstream commit hash.
Run `python fetch_inputs.py` to pull the latest files. Each fetch rewrites `_inputs/provenance.json`:

```json
{
  "lattice": {
    "source": "https://gitlab.cern.ch/acc-models/fcc/fcc-ee-heb",
    "branch": "V26.1_inner_side",
    "commit": "abc123...",
    "file": "heb_ring_z_v26.1_fodo.json",
    "sha256": "...",
    "fetched_at": "2026-06-01T..."
  },
  ...
}
```

## Scenarios

### ramp
Energy ramp 20 → 45.6 GeV over ~12 000 turns. Requires full lattice (`--origin lattice`).
SR and IBS active. Space charge optional.

```bash
sbatch --export=ALL,SCENARIO=ramp,WAKE=1,IBS=1,SC=0 submit_single.sh
```

### tmci
TMCI threshold scan: intensity loop at fixed energy. Uses one-turn map (`--origin map`).
Transverse cross-moments saved to `moments/` group.

```bash
for NP in 1e10 2e10 5e10 1e11 2e11; do
    sbatch --export=ALL,SCENARIO=tmci,INTENSITY=$NP,WAKE=1,IBS=1 submit_single.sh
done
```

### interplay
Fixed energy, all effects active (IBS + wake + SR + space charge). Requires full lattice.
Single long run, no intensity loop.

```bash
sbatch --export=ALL,SCENARIO=interplay,WAKE=1,IBS=1,SC=1 submit_single.sh
```

## Space charge (new)

Frozen BiGaussian space charge implemented via `xfields`. Requires `origin='lattice'`
(incompatible with one-turn map). The lattice must be built before frozen SC installation.

Reference implementation: see git history on branches < v17 or the pyhdt_heb repo.

## HDF5 output structure

```
output_combined.h5
├── inputs/        simulation parameters (scenario, Np, wake, ibs, sc, ...)
├── bunch/         emit_nx/y/s, sigma_x/y/z/e, mean_x/y/z/px/py  (n_turns,)
├── tunes/         qx, qy per-particle samples
├── moments/       mom_x, mom_y  (n_turns, 11) — tmci scenario only
└── metadata/      exp_id, status, git hash, input provenance
```

## Targets / Todo

### Inputs
- [ ] Inspect `heb_wake_total.csv` — verify column format matches current reader
- [ ] Inspect `heb_wake_total.csv` metadata for provenance / version info
- [ ] Fetch and validate `heb_ring_z_v26.1_fodo.json`
- [ ] Refresh `Booster_parameter_table.xlsx` from upstream

### Implementation
- [ ] Write `fetch_inputs.py` (Option A manifest + provenance)
- [ ] Port `utilities62.py` from `utilities61.py`, add frozen space charge
- [ ] Add `--scenario` flag to `run_simulation.py`
- [ ] Update `submit_single.sh` for multi-scenario dispatch
- [ ] Write `test_v21.py`

### Studies
- [ ] Ramp scenario: reproduce v18 results with new lattice/inputs
- [ ] TMCI scenario: repeat v20 scans with new wake
- [ ] Interplay scenario: IBS + wake + SR baseline (SC=0), then SC=1
- [ ] Compare TMCI threshold old vs. new wake
